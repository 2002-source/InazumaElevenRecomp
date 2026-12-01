// ============================================================================
//  Lanzador de Inazuma Eleven (port) - nucleo sin SDL
//  Dibuja las pantallas en un bufer ARGB de kAncho x kAlto y gestiona los menus:
//  Jugar / Mods / Opciones / Salir. La parte SDL (lanzador.cpp) solo sube el
//  bufer a una textura, pasa los eventos y lanza el juego.
// ============================================================================
#pragma once
#include <algorithm>
#include <array>
#include <sstream>
#include <cstdlib>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <functional>
#include <map>
#include <string>
#include <vector>

namespace lanz {
namespace fs = std::filesystem;

constexpr int kAncho = 400, kAlto = 225;   // 16:9, se escala sin suavizado

// ---------------------------------------------------------------- utilidades --
inline bool leer(const fs::path& p, std::vector<uint8_t>& v) {
    std::ifstream f(p, std::ios::binary);
    if (!f) return false;
    v.assign(std::istreambuf_iterator<char>(f), {});
    return true;
}
inline std::string recortar(std::string s) {
    while (!s.empty() && (s.back() == '\r' || s.back() == '\n' || s.back() == ' ' || s.back() == '\t')) s.pop_back();
    size_t i = 0;
    while (i < s.size() && (s[i] == ' ' || s[i] == '\t')) ++i;
    return s.substr(i);
}
// archivo clave=valor
inline std::map<std::string, std::string> leer_cfg(const fs::path& p) {
    std::map<std::string, std::string> m;
    std::ifstream f(p);
    for (std::string l; std::getline(f, l);) {
        l = recortar(l);
        if (l.empty() || l[0] == '#' || l[0] == ';' || l[0] == '[') continue;
        const size_t e = l.find('=');
        if (e != std::string::npos) m[recortar(l.substr(0, e))] = recortar(l.substr(e + 1));
    }
    return m;
}
inline void guardar_cfg(const fs::path& p, const std::vector<std::pair<std::string, std::string>>& kv,
                        const char* cabecera) {
    std::ofstream f(p);
    if (cabecera) f << cabecera << "\n";
    for (const auto& e : kv) f << e.first << "=" << e.second << "\n";
}

// IE1-NTR L8: section-aware INI update; preserve saves, mods, controls and unknown keys.
using IniValuesL8 = std::map<std::string,std::string>;
inline std::string lower_l8(std::string s) { for(auto& c:s) if(c>='A'&&c<='Z') c=char(c+32); return s; }
inline std::string ini_key_l8(std::string line,std::string& section) {
    line=recortar(line);
    if(line.empty()||line[0]=='#'||line[0]==';')return {};
    if(line[0]=='['&&line.back()==']'){section=lower_l8(recortar(line.substr(1,line.size()-2)));return {};}
    auto pos=line.find('=');if(pos==std::string::npos)return {};
    return section+"."+lower_l8(recortar(line.substr(0,pos)));
}
inline IniValuesL8 read_ini_l8(const fs::path& p) {
    IniValuesL8 m;std::ifstream f(p);std::string line,section;
    while(std::getline(f,line)) {
        if(line.rfind("\xef\xbb\xbf",0)==0)line.erase(0,3);
        auto key=ini_key_l8(line,section);if(!key.empty())m[key]=recortar(line.substr(line.find('=')+1));
    }return m;
}
inline bool write_ini_l8(const fs::path& p,const IniValuesL8& values) {
    std::ifstream f(p,std::ios::binary);if(!f)return false;
    std::string line,section,out;auto pending=values;
    while(std::getline(f,line)) {
        if(line.rfind("\xef\xbb\xbf",0)==0){out+="\xef\xbb\xbf";line.erase(0,3);}
        auto key=ini_key_l8(line,section);auto it=values.find(key);
        if(it!=values.end()) {out+=key.substr(key.find('.')+1)+" = "+it->second+"\n";pending.erase(key);}
        else {out+=line;out+='\n';}
    }if(f.bad())return false;f.close();
    std::string last;
    for(const auto& kv:pending){auto pos=kv.first.find('.');auto sec=kv.first.substr(0,pos);
        if(sec!=last){out+="\n["+sec+"]\n";last=sec;}out+=kv.first.substr(pos+1)+" = "+kv.second+"\n";}
    auto tmp=p;tmp+=".l8.tmp";std::error_code ec;
    if(fs::exists(tmp,ec)||ec)return false;
    {std::ofstream o(tmp,std::ios::binary);if(!o)return false;o.write(out.data(),std::streamsize(out.size()));o.close();if(!o){fs::remove(tmp,ec);return false;}}
    fs::rename(tmp,p,ec);if(ec){fs::remove(tmp,ec);return false;}return true;
}
inline const std::array<const char*,12> kNtrKeysL8={"a","b","select","start","right","left","up","down","r","l","x","y"};
inline const std::array<const char*,12> kNtrDefaultsL8={"X","Z","Right Shift, Backspace","Return","Right","Left","Up","Down","W","Q","S","A"};
// IE1-NTR L9: native SDL binding names from runtime/src/config.cpp.
inline const std::array<const char*,12> kPadDefaultsL9={"east","south","back","start","dpright, leftx+","dpleft, leftx-","dpup, lefty-","dpdown, lefty+","rightshoulder","leftshoulder","north","west"};
inline const std::array<const char*,14> kHotKeysL9={"fast_forward","fast_forward_toggle","turbo","turbo_toggle","screenshot","debug_dump","fullscreen","save_state","load_state","state_slot_prev","state_slot_next","menu","rewind","pause"};
inline const std::array<const char*,14> kHotDefaultsL9={"Tab","F2","C","F3","F12","F8","F11","F5","F9","F6","F7","Escape","R","P"};
inline const std::array<const char*,14> kHotPadDefaultsL9={"righttrigger","","lefttrigger","","","","","","","","","guide","",""};
inline const std::array<const char*,4> kFiltersL8={"nearest","linear","sharp","lcd"};

// ------------------------------------------------------------- archivos ROM --
struct Rom {
    std::vector<uint8_t> d;          // cabecera, FNT y FAT (no hace falta la ROM entera)
    fs::path ruta_rom;               // para leer del disco los archivos que caen fuera de d
    // Carga solo la parte de la ROM con los indices de archivos
    bool abrir(const fs::path& p) {
        ruta_rom = p; rangos_.clear();
        std::ifstream f(p, std::ios::binary);
        if (!f) return false;
        d.resize(0x200);
        f.read(reinterpret_cast<char*>(d.data()), 0x200);
        if (f.gcount() != 0x200) return false;
        const uint64_t fin = std::max<uint64_t>(uint64_t(u32(0x40)) + u32(0x44), uint64_t(u32(0x48)) + u32(0x4C));
        if (fin > 64ull * 1024 * 1024) return false;
        d.resize(size_t(fin));
        f.seekg(0);
        f.read(reinterpret_cast<char*>(d.data()), std::streamsize(fin));
        return true;
    }
    // IE1-NTR L17: tambien desde el paquete importado (NTRPAK de roms_l6.py),
    // para leer el arte del lanzador de la ROM del usuario en vez de archivos sueltos.
    struct Rango { uint64_t ini, largo, pos; };
    std::vector<Rango> rangos_;      // vacio: ruta_rom es un .nds
    char codigo[5] = {};
    bool leer_bytes(uint64_t ini, uint64_t largo, std::vector<uint8_t>& out) const {
        out.assign(size_t(largo), 0xFF);
        std::ifstream f(ruta_rom, std::ios::binary);
        if (!f) return false;
        if (rangos_.empty()) {
            f.seekg(std::streamoff(ini));
            f.read(reinterpret_cast<char*>(out.data()), std::streamsize(largo));
            return f.gcount() == std::streamsize(largo);
        }
        const uint64_t fin = ini + largo;
        for (const auto& r : rangos_) {
            const uint64_t a = std::max(ini, r.ini), b = std::min(fin, r.ini + r.largo);
            if (a >= b) continue;
            f.clear(); f.seekg(std::streamoff(r.pos + (a - r.ini)));
            f.read(reinterpret_cast<char*>(out.data() + (a - ini)), std::streamsize(b - a));
            if (f.gcount() != std::streamsize(b - a)) return false;
        }
        return true;
    }
    bool abrir_pak(const fs::path& p) {
        ruta_rom = p; rangos_.clear(); d.clear();
        std::ifstream f(p, std::ios::binary);
        uint8_t cab[56];
        if (!f || !f.read(reinterpret_cast<char*>(cab), sizeof cab)) return false;
        auto le = [&](int o, int n) { uint64_t v = 0; for (int i = n - 1; i >= 0; --i) v = v << 8 | cab[o + i]; return v; };
        if (std::memcmp(cab, "NTRPAK\0\0", 8) || le(8, 4) != 1 || std::memcmp(cab + 12, "YEEP", 4)) return false;
        const uint64_t tam = le(40, 8), n = le(48, 4);
        if (tam < 0x4000 || tam > 512ull * 1024 * 1024 || n == 0 || n > 100000) return false;
        std::vector<uint8_t> t(size_t(n) * 24);
        if (!f.read(reinterpret_cast<char*>(t.data()), std::streamsize(t.size()))) return false;
        for (size_t i = 0; i < n; ++i) {
            uint64_t v[3];
            for (int k = 0; k < 3; ++k) { v[k] = 0; for (int b = 7; b >= 0; --b) v[k] = v[k] << 8 | t[i * 24 + k * 8 + b]; }
            if (v[0] + v[1] > tam) return false;
            rangos_.push_back({v[0], v[1], v[2]});
        }
        std::sort(rangos_.begin(), rangos_.end(), [](const Rango& a, const Rango& b) { return a.ini < b.ini; });
        if (!leer_bytes(0, 0x200, d)) return false;
        const uint64_t fin = std::max<uint64_t>(uint64_t(u32(0x40)) + u32(0x44), uint64_t(u32(0x48)) + u32(0x4C));
        if (fin > 64ull * 1024 * 1024 || !leer_bytes(0, fin, d)) { d.clear(); return false; }
        std::memcpy(codigo, d.data() + 12, 4);
        return std::memcmp(codigo, "YEEP", 4) == 0;
    }
    bool ok() const { return d.size() >= 0x200; }
    uint32_t u32(size_t o) const { return o + 4 <= d.size() ? uint32_t(d[o] | d[o + 1] << 8 | d[o + 2] << 16 | uint32_t(d[o + 3]) << 24) : 0; }
    uint32_t u16(size_t o) const { return o + 2 <= d.size() ? uint32_t(d[o] | d[o + 1] << 8) : 0; }
    // Devuelve el contenido de un archivo de la ROM por su ruta ("/data_iz/font/FONT12T.NFTR")
    bool archivo(const std::string& ruta, std::vector<uint8_t>& out) const {
        if (d.size() < 0x200) return false;
        const uint32_t fnt = u32(0x40), fat = u32(0x48);
        uint32_t dir = 0xF000;
        size_t pos = 1;
        while (true) {
            const size_t barra = ruta.find('/', pos);
            const std::string parte = ruta.substr(pos, barra == std::string::npos ? std::string::npos : barra - pos);
            const bool ultimo = barra == std::string::npos;
            const size_t ent = fnt + size_t(dir & 0xFFF) * 8;
            size_t p = fnt + u32(ent);
            uint32_t fid = u16(ent + 4);
            bool hallado = false;
            while (p < d.size()) {
                const uint8_t n = d[p++];
                if (!n) break;
                const std::string nom(reinterpret_cast<const char*>(&d[p]), n & 0x7F);
                p += n & 0x7F;
                if (n & 0x80) {
                    const uint32_t sid = u16(p); p += 2;
                    if (!ultimo && nom == parte) { dir = sid; hallado = true; break; }
                } else {
                    if (ultimo && nom == parte) {
                        const uint32_t s = u32(fat + size_t(fid) * 8), e = u32(fat + size_t(fid) * 8 + 4);
                        if (e < s) return false;
                        if (e <= d.size()) { out.assign(d.begin() + s, d.begin() + e); return true; }
                        if (!rangos_.empty()) return leer_bytes(s, e - s, out);
                        std::ifstream f(ruta_rom, std::ios::binary);
                        if (!f) return false;
                        out.resize(e - s);
                        f.seekg(s);
                        f.read(reinterpret_cast<char*>(out.data()), std::streamsize(out.size()));
                        return f.gcount() == std::streamsize(out.size());
                    }
                    ++fid;
                }
            }
            if (!hallado) return false;
            pos = barra + 1;
        }
    }
};

// --------------------- arte original del titulo (Nintendo DS) ----------------
// STSIni.SPF_: LZ10 -> SPF con directorio, offsets en bloques de 32 bytes
// relativos a la segunda cabecera -> PAC (paleta, mapa, tiles).
struct ArteTituloIE1 {
    std::vector<uint32_t> fondo, logo;
    std::vector<uint32_t> fondo_src;   // L17: 256x192 limpio, para exportar
    static uint32_t u32(const std::vector<uint8_t>& a, size_t i) {
        return uint32_t(a[i]) | uint32_t(a[i+1])<<8 | uint32_t(a[i+2])<<16 | uint32_t(a[i+3])<<24;
    }
    static unsigned u16(const std::vector<uint8_t>& a, size_t i) {
        return unsigned(a[i]) | unsigned(a[i+1])<<8;
    }
    static bool lz10(const std::vector<uint8_t>& in, std::vector<uint8_t>& out) {
        out.clear();
        if (in.size()<4 || in[0]!=0x10) return false;
        const size_t n = u32(in,0)>>8;
        if (!n || n>4*1024*1024) return false;
        out.reserve(n);
        size_t p=4;
        while (out.size()<n) {
            if (p>=in.size()) return false;
            const unsigned flags=in[p++];
            for (unsigned bit=128; bit && out.size()<n; bit>>=1) {
                if (!(flags&bit)) {
                    if (p>=in.size()) return false;
                    out.push_back(in[p++]);
                } else {
                    if (p+2>in.size()) return false;
                    const unsigned v=(unsigned(in[p])<<8)|in[p+1];p+=2;
                    const size_t dist=(v&4095)+1, count=(v>>12)+3;
                    if (dist>out.size() || count>n-out.size()) return false;
                    for (size_t k=0;k<count;++k) out.push_back(out[out.size()-dist]);
                }
            }
        }
        return true;
    }
    static bool pieza(const std::vector<uint8_t>& a, const char* nombre, std::vector<uint8_t>& out) {
        if (a.size()<32 || std::memcmp(a.data(),"SFP\0",4)!=0) return false;
        const size_t base=u32(a,16);
        if (base<32 || base>a.size()-32 || std::memcmp(a.data()+base,"SFP\0",4)!=0) return false;
        size_t limite=base;
        for (size_t o=32;o+16<=limite;o+=16) {
            const size_t no=u32(a,o), sz=u32(a,o+4);
            const uint64_t start=uint64_t(base)+uint64_t(u32(a,o+8))*32;
            if (no<o+16 || no>=base) break;
            limite=std::min(limite,no);
            const size_t n=std::strlen(nombre);
            if (n<base-no && !std::memcmp(a.data()+no,nombre,n) && a[no+n]==0) {
                if (start>a.size() || sz>a.size()-size_t(start)) return false;
                out.assign(a.begin()+size_t(start),a.begin()+size_t(start)+sz);
                return true;
            }
        }
        return false;
    }
    static bool dibujar_pac(const std::vector<uint8_t>& a,int w,int h,int bpp,std::vector<uint32_t>& out) {
        if (a.size()<28 || u32(a,0)!=3) return false;
        size_t off[3],len[3];
        for (int i=0;i<3;++i) {
            off[i]=u32(a,4+i*8);len[i]=u32(a,8+i*8);
            if (off[i]>a.size() || len[i]>a.size()-off[i]) return false;
        }
        if (w<=0 || h<=0 || w%8 || h%8 || (bpp!=4 && bpp!=8) || len[0]%2 || len[1]!=size_t(w/8)*size_t(h/8)*2) return false;
        const size_t ts=bpp==4?32:64;
        out.assign(size_t(w)*h,0);
        for(int ty=0;ty<h/8;++ty) for(int tx=0;tx<w/8;++tx) {
            const unsigned e=u16(a,off[1]+2*(ty*(w/8)+tx));
            const size_t tile=size_t(e&1023)*ts;
            if (tile+ts>len[2]) return false;
            for(int y=0;y<8;++y) for(int x=0;x<8;++x) {
                const int sx=(e&1024)?7-x:x, sy=(e&2048)?7-y:y;
                unsigned ix=a[off[2]+tile+sy*(bpp==4?4:8)+(bpp==4?sx/2:sx)];
                if(bpp==4) ix=(ix>>((sx&1)*4))&15;
                if(!ix) continue;
                if(bpp==4) ix+=16*(e>>12);
                if(size_t(ix)*2+2>len[0]) return false;
                const unsigned c=u16(a,off[0]+ix*2);
                out[(ty*8+y)*w+tx*8+x]=0xff000000u | ((c&31)*255/31)<<16 | ((c>>5&31)*255/31)<<8 | ((c>>10&31)*255/31);
            }
        }
        return true;
    }
    // BMP de desarrollo: 32 bits BGRA, BI_RGB, filas invertidas o top-down.
    static bool bmp(const fs::path& ruta,int w,int h,std::vector<uint32_t>& out) {
        std::ifstream f(ruta,std::ios::binary);
        if (!f) return false;
        f.seekg(0,std::ios::end); const auto n=f.tellg();
        if(n<54 || n>std::streamoff(1024*1024)) return false;
        f.seekg(0); std::vector<uint8_t> a(static_cast<size_t>(n));
        if(!f.read(reinterpret_cast<char*>(a.data()),n)) return false;
        const size_t off=u32(a,10), dib=u32(a,14);
        const uint32_t alto=u32(a,22);
        if(a[0]!='B'||a[1]!='M'||dib<40||dib>a.size()-14||off<14+dib||off>a.size()||u32(a,18)!=unsigned(w)||
           (alto!=unsigned(h)&&alto!=uint32_t(-h))||u16(a,26)!=1||u16(a,28)!=32||u32(a,30)!=0||size_t(w)*h*4>a.size()-off) return false;
        out.resize(size_t(w)*h);
        for(int y=0;y<h;++y) for(int x=0;x<w;++x) out[y*w+x]=u32(a,off+size_t((alto==unsigned(h)?h-1-y:y)*w+x)*4);
        return true;
    }
    bool preparar_fondo(const std::vector<uint32_t>& bg) {
        if(bg.size()!=256*192) return false;
        fondo.resize(kAncho*kAlto);
        const int srcH=kAlto*256/kAncho, y0=(192-srcH)/2;
        for(int y=0;y<kAlto;++y) for(int x=0;x<kAncho;++x)
            fondo[y*kAncho+x]=bg[(y0+y*srcH/kAlto)*256+x*256/kAncho]|0xff000000u;
        return true;
    }
    // L17: BMP de 32 bits que lee bmp() (para el menu de pausa del juego).
    static bool escribir_bmp(const fs::path& ruta,int w,int h,const std::vector<uint32_t>& px) {
        if(w<=0||h<=0||px.size()!=size_t(w)*size_t(h)) return false;
        std::vector<uint8_t> a(54+size_t(w)*h*4,0);
        auto p32=[&](size_t o,uint32_t v){for(int i=0;i<4;++i)a[o+i]=uint8_t(v>>(8*i));};
        a[0]='B';a[1]='M';p32(2,uint32_t(a.size()));p32(10,54);p32(14,40);p32(18,uint32_t(w));p32(22,uint32_t(h));
        a[26]=1;a[28]=32;p32(34,uint32_t(size_t(w)*h*4));
        for(int y=0;y<h;++y)for(int x=0;x<w;++x)p32(54+(size_t(h-1-y)*w+x)*4,px[size_t(y)*w+x]);
        std::error_code ec;fs::create_directories(ruta.parent_path(),ec);
        const fs::path tmp=ruta.string()+".tmp";
        {std::ofstream f(tmp,std::ios::binary);if(!f)return false;f.write(reinterpret_cast<const char*>(a.data()),std::streamsize(a.size()));if(!f)return false;}
        fs::rename(tmp,ruta,ec);if(ec){fs::remove(tmp,ec);return false;}return true;
    }
    bool cargar_local(const fs::path& dir) {
        fondo.clear(); logo.clear(); std::vector<uint32_t> bg,lg;
        if(!bmp(dir/"fondo.bmp",256,192,bg)||!bmp(dir/"logo.bmp",256,128,lg)) return false;
        if(!std::any_of(lg.begin(),lg.end(),[](uint32_t c){return (c>>24)!=0;})) return false;
        logo=std::move(lg); return preparar_fondo(bg);
    }
    // Receta de posiciones de parches, sin pixeles originales incluidos en el codigo.
    // Solo para el mismo fondo y disposicion comprobados; otra variante falla sin alterar el menu.
    static bool separar(const std::vector<uint32_t>& bg,const std::vector<uint32_t>& balon,
                        const std::vector<uint32_t>& letras,std::vector<uint32_t>& limpio,std::vector<uint32_t>& lg) {
        if(bg.size()!=256*192||balon.size()!=96*96||letras.size()!=256*96) return false;
        std::vector<uint8_t> rayo(bg.size()), hueco(bg.size()); size_t nr=0,nh=0;
        for(size_t i=0;i<bg.size();++i) {rayo[i]=((bg[i]>>16)&255)>=65;nr+=rayo[i];}
        if(nr!=4927) return false;
        for(int y=0;y<192;++y) for(int x=0;x<256;++x) {
            if(rayo[y*256+x]) {if(x<1||x>254||y<1||y>190) return false;
                for(int dy=-1;dy<=1;++dy) for(int dx=-1;dx<=1;++dx) hueco[(y+dy)*256+x+dx]=1;}
        }
        for(uint8_t v:hueco) nh+=v;
        if(nh!=5600) return false;
        const auto original_hueco=hueco;
        static constexpr int parches[][4]={
            {212,56,221,53},
            {207,65,216,111},
            {54,122,46,116},
            {61,117,63,104},
            {194,25,189,18},
            {203,32,192,17},
            {193,50,203,45},
            {32,144,36,151},
            {202,24,211,37},
            {200,68,202,44},
            {46,128,40,121},
            {50,137,41,121},
            {40,142,44,149},
            {36,135,45,149},
            {43,135,38,123},
            {179,78,191,105},
            {69,111,71,99},
            {96,116,83,90},
            {61,125,76,135},
            {54,130,42,120},
            {139,45,135,32},
            {192,40,174,20},
            {142,95,143,104},
            {131,100,129,110},
            {61,132,75,135},
            {81,123,84,131},
            {146,38,113,33},
            {120,74,124,60},
            {113,79,116,66},
            {159,87,158,97},
            {205,54,219,50},
            {158,31,156,21},
            {165,30,164,22},
            {68,129,75,135},
            {172,81,189,102},
            {181,27,174,21},
            {172,29,164,22},
            {87,98,86,88},
            {196,32,186,18},
            {88,119,114,117},
            {76,106,76,95},
            {152,90,151,100},
            {200,61,207,77},
            {124,103,121,114},
            {190,73,193,106},
            {141,59,114,56},
            {94,93,99,71},
            {127,69,131,55},
            {134,64,110,62},
            {105,112,118,115},
            {116,107,120,114},
            {101,88,100,78},
            {68,120,77,134},
            {108,86,111,70},
            {146,45,141,30},
            {144,52,146,21},
            {76,115,73,97},
            {83,105,82,91},
            {83,112,83,90},
            {193,57,216,49},
            {193,64,193,84},
            {153,38,137,11},
            {153,45,150,25},
            {90,109,82,91},
            {189,32,180,20},
            {186,62,184,88},
            {182,71,188,99},
            {165,80,170,96},
            {98,109,86,88},
            {94,100,89,86},
            {101,95,104,75},
            {106,105,120,114},
            {134,71,114,61},
            {141,66,117,64},
            {127,76,109,65},
            {120,81,126,59},
            {182,34,168,22},
            {185,41,168,22},
            {186,48,162,23},
            {186,55,206,46},
            {175,36,162,23},
            {135,93,131,109},
            {145,88,147,102},
            {108,97,120,114},
            {117,100,120,114},
            {158,80,158,97},
            {128,93,123,113},
            {160,38,144,11},
            {160,45,155,24},
            {168,37,163,23},
            {120,93,120,114},
            {128,86,108,72},
            {172,74,183,90},
            {134,78,115,67},
            {138,86,140,105},
            {141,73,122,61},
            {151,81,151,100},
            {179,62,183,85},
            {148,74,131,55},
            {151,52,153,21},
            {148,59,132,52},
            {148,66,130,56},
            {165,73,170,92},
            {158,73,158,97},
            {178,43,162,23},
            {170,44,163,23},
            {179,50,152,18},
            {167,51,162,23},
            {172,67,177,89},
            {172,60,166,93},
            {158,52,160,21},
            {155,59,140,14},
            {155,66,157,97},
            {163,66,162,95},
            {165,58,189,100}
        };
        limpio=bg;
        for(const auto& p:parches) for(int y=0;y<13;++y) for(int x=0;x<13;++x) {
            const int d=(p[1]+y)*256+p[0]+x,s=(p[3]+y)*256+p[2]+x;
            if(hueco[d]) {if(original_hueco[s]) return false; limpio[d]=bg[s];hueco[d]=0;}
        }
        if(std::any_of(hueco.begin(),hueco.end(),[](uint8_t v){return v!=0;})) return false;
        std::vector<uint32_t> completo(256*192,0);
        for(size_t i=0;i<bg.size();++i) if(rayo[i]) completo[i]=bg[i];
        for(int y=0;y<96;++y) for(int x=0;x<96;++x) if(balon[y*96+x]>>24) completo[(y+48)*256+x+80]=balon[y*96+x];
        for(int y=0;y<96;++y) for(int x=0;x<256;++x) if(letras[y*256+x]>>24) completo[(y+48)*256+x]=letras[y*256+x];
        lg.assign(completo.begin()+24*256,completo.begin()+152*256);return true;
    }
    bool cargar(const Rom& rom) {
        fondo.clear(); logo.clear();
        for (const char* ruta : {"/data_iz/pic2d/title/en/STSIni.SPF_", "/data_iz/pic2d/title/sp/STSIni.SPF_", "/data_iz/pic2d/title/STSIni.SPF_", "/data_iz/pic2d/title/fr/STSIni.SPF_", "/data_iz/pic2d/title/ge/STSIni.SPF_", "/data_iz/pic2d/title/de/STSIni.SPF_", "/data_iz/pic2d/title/it/STSIni.SPF_"}) {
            std::vector<uint8_t> raw,a,p;
            std::vector<uint32_t> bg,balon,letras,limpio,lg;
            if (!rom.archivo(ruta,raw) || !lz10(raw,a)) continue;
            if (!pieza(a,"ST_UP01.PAC",p) || !dibujar_pac(p,256,192,8,bg)) continue;
            if (!pieza(a,"ST_UP02.PAC",p) || !dibujar_pac(p,96,96,8,balon)) continue;
            if (!pieza(a,"ST_UP03.PAC",p) || !dibujar_pac(p,256,96,4,letras)) continue;
            if(!separar(bg,balon,letras,limpio,lg)) continue;
            logo=std::move(lg);fondo_src=limpio;return preparar_fondo(limpio);
        }
        return false;
    }
    bool ok() const { return fondo.size()==size_t(kAncho*kAlto) && logo.size()==256*128; }
    void pintar(uint32_t* dst,bool principal,bool pintar_logo=true) const {
        std::copy(fondo.begin(),fondo.end(),dst);
        if(!pintar_logo) return;
        const int w=principal?160:108, h=w*128/256, x0=(kAncho-w)/2,y0=1;
        for(int y=0;y<h;++y) for(int x=0;x<w;++x) {
            const uint32_t c=logo[(y*128/h)*256+x*256/w]; const unsigned a=c>>24;
            if(a==255) dst[(y0+y)*kAncho+x0+x]=c;
            else if(a) {auto& d=dst[(y0+y)*kAncho+x0+x];uint32_t rgb=0;
                for(unsigned sh:{0u,8u,16u}) rgb|=(((c>>sh&255)*a+(d>>sh&255)*(255-a)+127)/255)<<sh;
                d=0xff000000u|rgb;}
        }
    }
};

// ------------------------------------------------------- fuente del juego --
struct Fuente {
    std::vector<uint8_t> v;
    int cw = 0, ch = 0, bpg = 0, bpp = 1, gl = 0, wfirst = 0, wlast = -1, wd = 0;
    std::map<int, int> mapa;
    int u16(size_t o) const { return v[o] | v[o + 1] << 8; }
    uint32_t u32(size_t o) const { return v[o] | v[o + 1] << 8 | v[o + 2] << 16 | uint32_t(v[o + 3]) << 24; }
    bool ok() const { return cw > 0; }
    void cargar(std::vector<uint8_t> datos) {
        v = std::move(datos); cw = 0; mapa.clear();
        if (v.size() < 0x20 || std::memcmp(v.data(), "RTFN", 4)) return;
        for (size_t o = 0x10; o + 8 <= v.size();) {
            const uint32_t sz = u32(o + 4);
            if (!std::memcmp(&v[o], "PLGC", 4)) { cw = v[o + 8]; ch = v[o + 9]; bpg = u16(o + 10); bpp = v[o + 14]; gl = int(o + 16); }
            else if (!std::memcmp(&v[o], "HDWC", 4)) { wfirst = u16(o + 8); wlast = u16(o + 10); wd = int(o + 16); }
            else if (!std::memcmp(&v[o], "PAMC", 4)) {
                const int a = u16(o + 8), b = u16(o + 10), t = u16(o + 12);
                const size_t p = o + 20;
                if (t == 0) { const int base = u16(p); for (int k = a; k <= b; ++k) mapa[k] = base + k - a; }
                else if (t == 1) { for (int k = a; k <= b; ++k) { const int g = u16(p + 2 * size_t(k - a)); if (g != 0xFFFF) mapa[k] = g; } }
                else { const int n = u16(p); for (int i = 0; i < n; ++i) mapa[u16(p + 2 + 4 * size_t(i))] = u16(p + 4 + 4 * size_t(i)); }
            }
            if (!sz) break;
            o += sz;
        }
        if (bpp < 1 || bpp > 2) cw = 0;
    }
    void ancho(int g, int& iz, int& av) const {
        if (g >= wfirst && g <= wlast) { const size_t o = size_t(wd) + 3 * size_t(g - wfirst); iz = int8_t(v[o]); av = v[o + 2]; }
        else { iz = 0; av = cw; }
    }
    int pixel(int g, int x, int y) const {
        const size_t bit = size_t(y * cw + x) * size_t(bpp), o = size_t(gl) + size_t(g) * size_t(bpg) + bit / 8;
        return o < v.size() ? (v[o] >> (8 - bpp - int(bit % 8))) & ((1 << bpp) - 1) : 0;
    }
};

// Texto propio (UTF-8) -> codificacion del juego (tabla 0xA1-0xDF de sus fuentes): las letras
// con tilde de los cinco idiomas (es, fr, de, it). La ss alemana no esta en la fuente: "ss".
inline std::string juego(const std::string& utf8) {
    static const struct { const char* u; char g; } k[] = {
        {"\xC3\x99", '\xA1'}, {"\xC3\x9A", '\xA2'}, {"\xC3\x9B", '\xA3'}, {"\xC3\x9C", '\xA4'}, {"\xC2\xBF", '\xA5'}, {"\xC3\x8D", '\xA6'},
        {"\xC3\x8F", '\xA7'}, {"\xC3\x91", '\xA9'}, {"\xC3\x92", '\xAA'}, {"\xC3\x93", '\xAB'}, {"\xC3\x94", '\xAC'}, {"\xC3\x95", '\xAD'},
        {"\xC3\x96", '\xAE'}, {"\xC3\x98", '\xAF'}, {"\xC3\xA0", '\xB1'}, {"\xC3\xA1", '\xB2'}, {"\xC3\xA2", '\xB3'}, {"\xC3\xA3", '\xB4'},
        {"\xC3\xA4", '\xB5'}, {"\xC5\x93", '\xB6'}, {"\xC3\xA6", '\xB7'}, {"\xC3\xA7", '\xB8'}, {"\xC3\xA8", '\xB9'}, {"\xC3\xA9", '\xBA'},
        {"\xC3\xAA", '\xBB'}, {"\xC3\xAB", '\xBC'}, {"\xC3\xAC", '\xBD'}, {"\xC3\xAD", '\xBE'}, {"\xC3\xAE", '\xBF'}, {"\xC3\xAF", '\xC0'},
        {"\xC3\xB1", '\xC2'}, {"\xC3\xB2", '\xC3'}, {"\xC3\xB3", '\xC4'}, {"\xC3\xB4", '\xC5'}, {"\xC3\xB5", '\xC6'}, {"\xC3\xB6", '\xC7'},
        {"\xC3\xB9", '\xC9'}, {"\xC3\xBA", '\xCA'}, {"\xC3\xBB", '\xCB'}, {"\xC3\xBC", '\xCC'}, {"\xC3\xBD", '\xCD'}, {"\xE2\x82\xAC", '\xCE'},
        {"\xC3\xBF", '\xCF'}, {"\xC3\x80", '\xD0'}, {"\xC3\x81", '\xD1'}, {"\xC3\x82", '\xD2'}, {"\xC3\x83", '\xD3'}, {"\xC3\x84", '\xD4'},
        {"\xC5\x92", '\xD5'}, {"\xC3\x86", '\xD6'}, {"\xC3\x87", '\xD7'}, {"\xC3\x88", '\xD8'}, {"\xC3\x89", '\xD9'}, {"\xC3\x8A", '\xDA'},
        {"\xC3\x8B", '\xDB'}, {"\xC3\x8C", '\xDC'}, {"\xC3\x8E", '\xDD'}, {"\xC5\xB8", '\xDE'}, {"\xC2\xA1", '\xDF'}};
    std::string r;
    for (size_t i = 0; i < utf8.size();) {
        if (!utf8.compare(i, 2, "\xC3\x9F")) { r += "ss"; i += 2; continue; }
        bool hecho = false;
        for (const auto& e : k) {
            const size_t n = std::strlen(e.u);
            if (!utf8.compare(i, n, e.u)) { r += e.g; i += n; hecho = true; break; }
        }
        if (hecho) continue;
        if ((unsigned char)utf8[i] >= 0x80) { ++i; continue; }
        r += utf8[i++];
    }
    return r;
}

// ----------------------------------------------------------------- textos --
struct Textos {
    std::string jugar, mods, opciones, salir, volver, modo, rendimiento, normal, vsync, si, no,
        controles, pulsa_tecla, sin_mods, cambios_al_jugar, guardado, por_defecto, idioma,
        voces, pantalla, ventana, completa, tamano, disposicion, vertical, horizontal, escalado, llenar, entero,
        ayuda_info, sin_info, cerrar_info, activar, desactivar, activo_si, activo_no,
        jugar_red, rol, anfitrion, invitado, ip_rival, sin_ip, puerto, conectar, ayuda_red, escribe_ip, falta_ip;
    std::vector<std::string> botones_ds;
};
inline Textos textos_para(const std::string& lang) {
    Textos t;
    if (lang == "es") {
        t = {"Jugar", "Mods", "Opciones", "Salir", "Volver", "Modo", "Rendimiento", "Normal", "VSync", "Sí", "No",
             "Controles", "Pulsa una tecla... (Esc: cancelar)", "No hay mods en la carpeta mods",
             "Los cambios se aplican al jugar", "Guardado", "Restablecer controles", "Idioma",
             "Voces", "Pantalla", "Ventana", "Completa", "Tamaño", "Disposición", "Vertical", "Horizontal",
             "Escalado", "Llenar", "Entero",
             "Intro o clic: información del mod", "Este mod no tiene descripción.", "Pulsa cualquier tecla para cerrar",
             "Activar", "Desactivar", "Estado: activado", "Estado: desactivado",
             "Jugar en red", "Jugador", "1 (anfitrión)", "2 (invitado)", "IP del otro PC", "sin poner",
             "Puerto", "Conectar y jugar", "Misma red o Radmin VPN / ZeroTier. Cortafuegos: Permitir",
             "Escribe la IP y pulsa Intro", "Falta la IP del otro PC"};
        t.botones_ds = {"A", "B", "Select", "Start", "Derecha", "Izquierda", "Arriba", "Abajo", "R", "L", "X", "Y"};
    } else if (lang == "fr") {
        t = {"Jouer", "Mods", "Options", "Quitter", "Retour", "Mode", "Performances", "Normal", "VSync", "Oui", "Non",
             "Commandes", "Appuie sur une touche... (Échap : annuler)", "Aucun mod dans le dossier mods",
             "Les changements s'appliquent en jouant", "Enregistré", "Réinitialiser les commandes", "Langue",
             "Voix", "Écran", "Fenêtre", "Plein écran", "Taille", "Disposition", "Vertical", "Horizontal",
             "Mise à l'échelle", "Remplir", "Entier",
             "Entrée ou clic : infos du mod", "Ce mod n'a pas de description.", "Appuie sur une touche pour fermer",
             "Activer", "Désactiver", "État : activé", "État : désactivé",
             "Jouer en réseau", "Joueur", "1 (hôte)", "2 (invité)", "IP de l'autre PC", "non définie",
             "Port", "Se connecter et jouer", "Même réseau ou Radmin VPN / ZeroTier. Pare-feu : Autoriser",
             "Écris l'IP et appuie sur Entrée", "Il manque l'IP de l'autre PC"};
        t.botones_ds = {"A", "B", "Select", "Start", "Droite", "Gauche", "Haut", "Bas", "R", "L", "X", "Y"};
    } else if (lang == "de" || lang == "ge") {
        t = {"Spielen", "Mods", "Optionen", "Beenden", "Zurück", "Modus", "Leistung", "Normal", "VSync", "An", "Aus",
             "Steuerung", "Drücke eine Taste... (Esc: abbrechen)", "Keine Mods im Ordner mods",
             "Änderungen gelten beim Spielen", "Gespeichert", "Steuerung zurücksetzen", "Sprache",
             "Stimmen", "Bildschirm", "Fenster", "Vollbild", "Größe", "Anordnung", "Vertikal", "Horizontal",
             "Skalierung", "Füllen", "Ganzzahlig",
             "Enter oder Klick: Mod-Infos", "Dieser Mod hat keine Beschreibung.", "Beliebige Taste zum Schließen",
             "Aktivieren", "Deaktivieren", "Status: aktiv", "Status: inaktiv",
             "Im Netzwerk spielen", "Spieler", "1 (Host)", "2 (Gast)", "IP des anderen PCs", "nicht gesetzt",
             "Port", "Verbinden und spielen", "Gleiches Netz oder Radmin VPN / ZeroTier. Firewall: Zulassen",
             "IP eingeben und Enter drücken", "Die IP des anderen PCs fehlt"};
        t.botones_ds = {"A", "B", "Select", "Start", "Rechts", "Links", "Oben", "Unten", "R", "L", "X", "Y"};
    } else if (lang == "it") {
        t = {"Gioca", "Mod", "Opzioni", "Esci", "Indietro", "Modalità", "Prestazioni", "Normale", "VSync", "Sì", "No",
             "Comandi", "Premi un tasto... (Esc: annulla)", "Nessuna mod nella cartella mods",
             "Le modifiche si applicano giocando", "Salvato", "Ripristina i comandi", "Lingua",
             "Voci", "Schermo", "Finestra", "Schermo intero", "Dimensione", "Disposizione", "Verticale", "Orizzontale",
             "Scala", "Riempi", "Intera",
             "Invio o clic: info sulla mod", "Questa mod non ha una descrizione.", "Premi un tasto per chiudere",
             "Attiva", "Disattiva", "Stato: attiva", "Stato: disattivata",
             "Gioca in rete", "Giocatore", "1 (host)", "2 (ospite)", "IP dell'altro PC", "non impostato",
             "Porta", "Connetti e gioca", "Stessa rete o Radmin VPN / ZeroTier. Firewall: Consenti",
             "Scrivi l'IP e premi Invio", "Manca l'IP dell'altro PC"};
        t.botones_ds = {"A", "B", "Select", "Start", "Destra", "Sinistra", "Su", "Giù", "R", "L", "X", "Y"};
    } else {
        t = {"Play", "Mods", "Options", "Quit", "Back", "Mode", "Performance", "Normal", "VSync", "On", "Off",
             "Controls", "Press a key... (Esc: cancel)", "No mods in the mods folder",
             "Changes apply when you play", "Saved", "Reset controls", "Language",
             "Voices", "Screen", "Window", "Fullscreen", "Size", "Layout", "Vertical", "Horizontal",
             "Scaling", "Fill", "Integer",
             "Enter or click: mod information", "This mod has no description.", "Press any key to close",
             "Turn on", "Turn off", "Status: on", "Status: off",
             "Play over network", "Player", "1 (host)", "2 (guest)", "Other PC's IP", "not set",
             "Port", "Connect and play", "Same network or Radmin VPN / ZeroTier. Firewall: Allow",
             "Type the IP and press Enter", "The other PC's IP is missing"};
        t.botones_ds = {"A", "B", "Select", "Start", "Right", "Left", "Up", "Down", "R", "L", "X", "Y"};
    }
    return t;
}
inline std::string nombre_idioma(const std::string& c, const std::string& ui) {
    // en, es, fr, de, it (nombre de cada idioma en el idioma del lanzador)
    static const std::map<std::string, std::array<const char*, 5>> k = {
        {"en", {"English", "Inglés", "Anglais", "Englisch", "Inglese"}},
        {"es", {"Spanish", "Español", "Espagnol", "Spanisch", "Spagnolo"}},
        {"fr", {"French", "Francés", "Français", "Französisch", "Francese"}},
        {"de", {"German", "Alemán", "Allemand", "Deutsch", "Tedesco"}},
        {"it", {"Italian", "Italiano", "Italien", "Italienisch", "Italiano"}},
        {"jp", {"Japanese", "Japonés", "Japonais", "Japanisch", "Giapponese"}}};
    auto norm = [](const std::string& x) { return x == "sp" ? std::string("es") : x == "ge" ? std::string("de") : x == "ja" ? std::string("jp") : x; };
    const auto it = k.find(norm(c));
    if (it == k.end()) return c;
    const std::string u = norm(ui);
    const int n = u == "es" ? 1 : u == "fr" ? 2 : u == "de" ? 3 : u == "it" ? 4 : 0;
    return it->second[size_t(n)];
}
// claves de controles.cfg (las lee el runner) y teclas por defecto (nombres SDL)
inline const std::vector<std::string>& claves_ds() {
    static const std::vector<std::string> k = {"A", "B", "SELECT", "START", "DERECHA", "IZQUIERDA", "ARRIBA", "ABAJO", "R", "L", "X", "Y"};
    return k;
}
inline const std::vector<std::string>& teclas_defecto() {
    static const std::vector<std::string> k = {"Z", "X", "Backspace", "Return", "Right", "Left", "Up", "Down", "W", "Q", "S", "A"};
    return k;
}

// ------------------------------------------------------------------- UI --
enum class Accion { Nada, Jugar, JugarRed, ImportarSav, ImportarRom, Salir };
enum class Tecla { Arriba, Abajo, Izquierda, Derecha, Aceptar, Atras, Info };

struct Mod { std::string carpeta, nombre, info; bool activo = false; bool compatible_l10 = false; std::vector<uint32_t> imagen; };


// IE1-NTR L2: read-only European save summary. Format cross-checked against
// SwareJonge/Inazuma-Eleven-Toolbox, Formats/SaveFile.cs and Forms/Save-Editor.cs.
// No IE3 encrypted layout. The first record is preferred (Toolbox reads it).
struct FichaIE1 {
    bool ok=false; int copia=-1; uint32_t tiempo=0; unsigned episodio=0,nivel=0,miembros=0;
    std::string nombre,equipo; std::array<uint16_t,4> jugadores{};
};
inline uint32_t ficha_u32(const uint8_t* p){return uint32_t(p[0])|uint32_t(p[1])<<8|uint32_t(p[2])<<16|uint32_t(p[3])<<24;}
inline uint32_t ficha_crc(const uint8_t* p,size_t n){uint32_t c=~0u;for(size_t i=0;i<n;++i){c^=p[i];for(int k=0;k<8;++k)c=(c>>1)^(0xedb88320u&uint32_t(0-(c&1)));}return ~c;}
inline std::string ficha_nombre(const uint8_t* p){
    // The NFTR uses the same single-byte accent codes as the EU save.
    std::string s;for(int i=0;i<16 && p[i] && p[i]!=0xff;++i){unsigned c=p[i];
        if(c>=0x20&&c<=0x7e)s+=char(c);
        else if(c>=0xa1&&c<=0xdf)s+=char(c);
        else if((c>=0x81&&c<=0x9f)||c>=0xe0){if(i+1<16){unsigned d=p[++i];if(c==0x82&&d>=0x4f&&d<=0x58)s+=char('0'+d-0x4f);else if(c==0x82&&d>=0x60&&d<=0x79)s+=char('A'+d-0x60);else if(c==0x82&&d>=0x81&&d<=0x9a)s+=char('a'+d-0x81);else s+='?';}}
    }return s;
}
inline FichaIE1 leer_ficha_ie1(const std::vector<uint8_t>& v){
    FichaIE1 r;if(v.size()!=65536)return r;
    for(int h=0;h<2;++h){const uint8_t* b=v.data()+h*0x8000;
        if(std::memcmp(b+4,"INAZUMA_11_EU",13)||std::memcmp(b+0x14,"YEE",3))continue;
        if(ficha_u32(b)!=ficha_crc(b+4,0x3c)||!b[0x24]||ficha_u32(b+0x48)!=0x19150a04u)continue;
        if(ficha_u32(b+0x40)!=ficha_crc(b+0x44,0x7c)||ficha_u32(b+0x44)!=ficha_crc(b+0xc0,0x7d44))continue;
        if(b[0x57]>100)continue;
        r.ok=true;r.copia=h;r.tiempo=ficha_u32(b+0x50);r.episodio=b[0x54];r.nivel=b[0x55];r.miembros=b[0x57];r.nombre=ficha_nombre(b+0x5c);r.equipo=ficha_nombre(b+0x74);
        for(int i=0;i<4;++i)r.jugadores[i]=uint16_t(b[0x98+2*i]|unsigned(b[0x99+2*i])<<8);
        return r;
    }return r;
}

class Lanzador {
public:
    uint32_t px[kAncho * kAlto] = {};
    // configuracion (rutas resueltas por la parte SDL)
    fs::path datos, mods_dir, partida;
    bool partida_existe=false, partida_tamano=false;
    FichaIE1 ficha;
    void actualizar_partida() {
        std::error_code ec;
        partida_existe=fs::is_regular_file(partida,ec);
        partida_tamano=partida_existe && fs::file_size(partida,ec)==65536 && !ec;
        ficha={};std::vector<uint8_t> v;if(partida_tamano&&leer(partida,v))ficha=leer_ficha_ie1(v);
    }
    std::string idioma = "en";
    std::string modo = "performance";
    bool vsync = false;
    // juego en red (Wi-Fi local entre PC): 0 = jugador 1 (anfitrion), 1 = jugador 2
    int red_rol = 0, red_puerto = 7030;
    std::string red_ip;
    bool editando_ip = false;
    std::vector<std::string> teclas;               // una por boton DS
    std::vector<std::string> pad_l9, hot_l9, hot_pad_l9;
    bool capturando = false;                       // esperando una tecla para remapear
    fs::path idiomas_dir;                          // paquetes de idioma (subcarpetas)
    std::vector<std::string> idiomas_disp;         // "en" + paquetes instalados
    std::string voces = "en";
    bool base_rom_l6=false, jp_rom_l6=false;
    int rom_sel_l6=0;
    bool rom_ie2_l13=false;
    std::string rom_return_l13;
    std::map<std::string,std::string> ie2_roms_l13;
    bool ie2_ready_l13(const std::string& l) const {auto b=ie2_roms_l13.find("en"),i=ie2_roms_l13.find(l);return base_rom_l6&&b!=ie2_roms_l13.end()&&b->second=="1"&&i!=ie2_roms_l13.end()&&i->second=="1";}
    bool mod_rom_button_l13() const {return mod_sel_>=0&&mod_sel_<int(mods_.size())&&(mods_[size_t(mod_sel_)].carpeta=="mecanicas_ie2"||mods_[size_t(mod_sel_)].carpeta=="voces_jp");}
    bool rom_base_l13() const {return rom_ie2_l13?ie2_ready_l13("en"):base_rom_l6;}
    fs::path arte_l6;
    Rom rom_l17;   // L17: ROM importada; el arte del lanzador se lee de aqui
    void refrescar_roms_l6() {
        auto st=leer_cfg(datos/"roms_l6.cfg");
        base_rom_l6=st["base"]=="1";jp_rom_l6=base_rom_l6&&st["jp"]=="1";ie2_roms_l13=leer_cfg(datos/"roms_mod_l13.cfg");
        idiomas_disp={"en"};for(const char* c:{"es","fr","de","it"})if(base_rom_l6&&st[c]=="1")idiomas_disp.push_back(c);
        for(auto* c:{&idioma,&voces})if(std::find(idiomas_disp.begin(),idiomas_disp.end(),*c)==idiomas_disp.end())*c="en";
        t_=textos_para(idioma); cargar_mods(); cargar_slot(rom_l17,arte_l6);
    }
    // pantalla (ie1_menu.cfg, el mismo archivo que el menu Esc del juego)
    int pant_completa = 0, tamano = 2, layout_l8b = 0, fill_l8c=0, fill_width=100, fill_height=100, screen_gap=0, hybrid_small_width=33, ranura = 1;
    // IE1-NTR L8: the actual config consumed by ie1_eur.exe.
    fs::path ntr_config;
    int res3d=2, filtro=0, mostrar_fps=1, volumen=100, velocidad=4, rebobinar=1, segundos=30;
    bool opciones_ok_l8=true;
    void leer_opciones_l8(){
        auto m=read_ini_l8(ntr_config);
        auto str=[&](const char* k,const char* d){auto it=m.find(k);return it==m.end()?std::string(d):it->second;};
        auto num=[&](const char* k,int d,int lo,int hi){try{int v=std::stoi(str(k,std::to_string(d).c_str()));return v>=lo&&v<=hi?v:d;}catch(...){return d;}};
        auto yes=[&](const char* k,bool d){auto v=lower_l8(str(k,d?"true":"false"));return v=="true"||v=="1"||v=="yes"||v=="sim";};
        pant_completa=yes("video.fullscreen",false);tamano=num("video.window_scale",2,1,6);
        layout_l8b=num("video.layout_mode",-1,-1,2);if(layout_l8b<0)layout_l8b=yes("video.wide_layout",false)?1:0;fill_l8c=num("video.fill_mode",-1,-1,3);if(fill_l8c<0)fill_l8c=yes("video.integer_scale",false)?1:0;
        fill_width=num("video.fill_width",100,25,100);fill_height=num("video.fill_height",100,25,100);screen_gap=num("video.screen_gap",0,0,10);hybrid_small_width=num("video.hybrid_small_width",33,25,50);
        res3d=num("video.resolution_3d",2,1,4);mostrar_fps=yes("video.show_fps",true);
        filtro=0;for(int i=0;i<4;++i)if(str("video.filter","nearest")==kFiltersL8[i])filtro=i;
        volumen=num("audio.volume",100,0,100);velocidad=num("game.fast_forward_speed",4,2,10);
        rebobinar=yes("game.rewind",true);segundos=num("game.rewind_seconds",30,5,120);
        teclas.clear();for(size_t i=0;i<kNtrKeysL8.size();++i)teclas.push_back(str((std::string("keyboard.")+kNtrKeysL8[i]).c_str(),kNtrDefaultsL8[i]));
        pad_l9.clear();hot_l9.clear();hot_pad_l9.clear();
        for(size_t i=0;i<kNtrKeysL8.size();++i)pad_l9.push_back(str((std::string("gamepad.")+kNtrKeysL8[i]).c_str(),kPadDefaultsL9[i]));
        for(size_t i=0;i<kHotKeysL9.size();++i){hot_l9.push_back(str((std::string("keyboard.")+kHotKeysL9[i]).c_str(),kHotDefaultsL9[i]));hot_pad_l9.push_back(str((std::string("gamepad.")+kHotKeysL9[i]).c_str(),kHotPadDefaultsL9[i]));}
        opciones_ok_l8=true;
    }
    bool guardar_opciones_l8(){
        auto b=[](bool v){return v?"true":"false";};
        IniValuesL8 m={{"video.fullscreen",b(pant_completa)}, {"video.window_scale",std::to_string(tamano)},
            {"video.layout_mode",std::to_string(layout_l8b)}, {"video.wide_layout",b(layout_l8b==1)}, {"video.integer_scale",b(fill_l8c==1)}, {"video.fill_mode",std::to_string(fill_l8c)}, {"video.fill_width",std::to_string(fill_width)}, {"video.fill_height",std::to_string(fill_height)}, {"video.screen_gap",std::to_string(screen_gap)}, {"video.hybrid_small_width",std::to_string(hybrid_small_width)}, {"video.resolution_3d",std::to_string(res3d)},
            {"video.filter",kFiltersL8[std::clamp(filtro,0,3)]}, {"video.show_fps",b(mostrar_fps)}, {"audio.volume",std::to_string(volumen)},
            {"game.fast_forward_speed",std::to_string(velocidad)}, {"game.rewind",b(rebobinar)}, {"game.rewind_seconds",std::to_string(segundos)}};
        for(size_t i=0;i<kNtrKeysL8.size();++i)m[std::string("keyboard.")+kNtrKeysL8[i]]=teclas[i];
        return opciones_ok_l8=write_ini_l8(ntr_config,m);
    }

    void iniciar(const Rom& rom, const fs::path& arte_local={}, bool desde_rom=false) {
        rom_l17=rom;
        if(desde_rom) arte_titulo_.cargar(rom); else arte_titulo_.cargar_local(arte_local);
        cargar_botones_ds(rom,arte_local,desde_rom);
        cargar_opciones_ds(rom,arte_local,desde_rom);
        cargar_album_ds(rom,arte_local,desde_rom);
        arte_l6=arte_local;
        actualizar_partida();
        std::vector<uint8_t> f;
        if (desde_rom ? rom.archivo("/data_iz/font/FONT12T.NFTR", f) : leer(arte_local/"FONT12T.NFTR",f)) fuente_.cargar(std::move(f));
        const auto idi = leer_cfg(datos / "idiomas_l6.cfg");
        if (idi.count("textos")) idioma = idi.at("textos");
        if (idi.count("voces")) voces = idi.at("voces");
        refrescar_roms_l6();
        leer_opciones_l8();
        cargar_mods();
    }
    Accion tecla(Tecla k) {
        if(escribiendo()) {if(k==Tecla::Aceptar||k==Tecla::Atras){editando_ip=false;guardar();}return Accion::Nada;}
        if (capturando) { if (k == Tecla::Atras) capturando = false; return Accion::Nada; }
        if (!info_.empty()) { info_.clear(); return Accion::Nada; }       // cerrar la informacion
        if (k == Tecla::Info) {                       // Tab o I: ficha del mod (igual que Intro)
            if (pantalla_ == P::Mods && sel_ < int(mods_.size())) return aceptar();
            return Accion::Nada;
        }
        const int n = int(opciones_actuales().size());
        if (pantalla_ == P::ModInfo && !mod_confirm_ && (k == Tecla::Arriba || k == Tecla::Abajo)) {   // leer el texto largo
            info_scroll_ = std::clamp(info_scroll_ + (k == Tecla::Abajo ? 1 : -1), 0, info_max_);
            return Accion::Nada;
        }
        switch (k) {
            case Tecla::Arriba: sel_ = (sel_ + n - 1) % n; break;
            case Tecla::Abajo: sel_ = (sel_ + 1) % n; break;
            case Tecla::Info: break;
            case Tecla::Izquierda: case Tecla::Derecha:
                if (pantalla_ == P::ModInfo) sel_ = (sel_ + (k==Tecla::Derecha?1:n-1)) % n;
                else if(pantalla_==P::Mods) pagina_mod(k==Tecla::Derecha?1:-1);
                else if(pantalla_==P::Controles&&ctrl_kind_l9==2&&sel_==0)hot_device_l9=1-hot_device_l9;
                else cambiar(k == Tecla::Derecha ? 1 : -1);
                break;
            case Tecla::Aceptar: return aceptar();
            case Tecla::Atras:
                if (pantalla_ != P::Principal) { volver(); } else return Accion::Salir;
                break;
        }
        if(pantalla_==P::Controles && ctrl_kind_l9>=0 && sel_<n-1) ctrl_pag_=sel_/5;
        if(pantalla_==P::Mods)seguir_mod();
        return Accion::Nada;
    }
    Accion clic(int x, int y) {
        if(escribiendo()) {editando_ip=false;guardar();return Accion::Nada;}
        if (capturando) return Accion::Nada;
        if (!info_.empty()) { info_.clear(); return Accion::Nada; }
        if(pantalla_==P::Mods){
            if(y>=179&&y<203&&x>=8&&x<46){pagina_mod(-1);return Accion::Nada;}
            if(y>=179&&y<203&&x>=98&&x<136){pagina_mod(1);return Accion::Nada;}
            if(x>=142&&x<398&&y>=15&&y<174&& !mods_.empty()){sel_=std::clamp(mod_sel_,0,int(mods_.size())-1);return aceptar();}
        }
        if(pantalla_==P::Controles && ctrl_kind_l9>=0 && y>=184 && y<203 && x>=208 && x<309) {
            ctrl_pag_=std::clamp(ctrl_pag_+(x<258?-1:1),0,ctrl_max_l9());sel_=ctrl_pag_*5;return Accion::Nada;
        }
        const auto ops = opciones_actuales();
        for (int i = 0; i < int(ops.size()); ++i) {
            const auto r = caja(i, int(ops.size()));
            if (x >= r[0] && x < r[0] + r[2] && y >= r[1] && y < r[1] + r[3]) { sel_ = i; return aceptar(); }
        }
        return Accion::Nada;
    }
    // clic derecho: en la lista de mods abre su informacion; en lo demas, "volver"
    Accion clic_derecho(int x, int y) {
        if (capturando) {capturando=false;return Accion::Nada;}
        if (!info_.empty()) { info_.clear(); return Accion::Nada; }
        if (pantalla_ == P::Mods) {
            const auto ops = opciones_actuales();
            for (int i = 0; i < int(ops.size()) && i < int(mods_.size()); ++i) {
                const auto r = caja(i, int(ops.size()));
                if (x >= r[0] && x < r[0] + r[2] && y >= r[1] && y < r[1] + r[3]) { sel_ = i; return aceptar(); }
            }
        }
        return tecla(Tecla::Atras);
    }
    void rueda(int pasos) {             // rueda del raton: en la ficha, desplaza el texto
        if (pantalla_ == P::ModInfo&&!mod_confirm_) info_scroll_ = std::clamp(info_scroll_ - pasos, 0, info_max_);
        if(pantalla_==P::Mods&&pasos)pagina_mod(pasos>0?-1:1);
        if (pantalla_ == P::Controles && ctrl_kind_l9>=0 && !capturando && pasos) { ctrl_pag_=std::clamp(ctrl_pag_-(pasos>0?1:-1),0,ctrl_max_l9());sel_=ctrl_pag_*5; }
    }
    void raton(int x, int y) {          // resaltar al pasar por encima
        if (capturando || escribiendo() || !info_.empty()) return;
        const auto ops = opciones_actuales();
        for (int i = 0; i < int(ops.size()); ++i) {
            const auto r = caja(i, int(ops.size()));
            if (x >= r[0] && x < r[0] + r[2] && y >= r[1] && y < r[1] + r[3]) {sel_ = i;if(pantalla_==P::Mods)seguir_mod();}
        }
    }
    // IE1-NTR L9: capture only the selected input device. Empty explicitly unbinds.
    bool captura_mando_l9() const {return ctrl_kind_l9==1 || (ctrl_kind_l9==2&&hot_device_l9==1);}
    bool capturar(const std::string& nombre, bool mando=false, bool borrar=false) {
        if(!capturando || (!borrar && mando!=captura_mando_l9()))return false;
        if(!borrar && (nombre.empty()||nombre.find_first_of("\r\n,=")!=std::string::npos))return false;
        const int i=cap_idx_-ctrl_offset_l9();auto& v=ctrl_values_l9();
        if(i<0||i>=int(v.size())){capturando=false;return false;}
        auto old=v;v[size_t(i)]=borrar?"":nombre;
        capturando=false;
        if(!guardar_controles_l9()){v=std::move(old);return false;}return true;
    }
    // Logo L3: conserva los 256x128 texeles originales hasta la presentacion SDL.
    // L17: el menu de pausa del juego lee arte_local; se genera de la ROM del usuario
    // (solo lo que falte). El paquete del port no lleva nada del juego.
    int exportar_arte_l17(const fs::path& dir) {
        int n=0;std::error_code ec;
        auto falta=[&](const char* nom){return !fs::is_regular_file(dir/nom,ec);};
        auto bmp=[&](const char* nom,int w,int h,const std::vector<uint32_t>& v){if(falta(nom)&&ArteTituloIE1::escribir_bmp(dir/nom,w,h,v))++n;};
        auto copia=[&](const char* nom,const char* ruta){std::vector<uint8_t> b;if(!falta(nom)||!rom_l17.archivo(ruta,b))return;
            fs::create_directories(dir,ec);const fs::path tmp=(dir/nom).string()+".tmp";
            {std::ofstream f(tmp,std::ios::binary);f.write(reinterpret_cast<const char*>(b.data()),std::streamsize(b.size()));if(!f)return;}
            fs::rename(tmp,dir/nom,ec);if(!ec)++n;else fs::remove(tmp,ec);};
        if(arte_titulo_.fondo_src.size()==256*192&&arte_titulo_.logo.size()==256*128){bmp("fondo.bmp",256,192,arte_titulo_.fondo_src);bmp("logo.bmp",256,128,arte_titulo_.logo);}
        if(botones_ds_ok()){bmp("boton_ds.bmp",128,40,boton_ds_);bmp("cursor_ds.bmp",128,40,cursor_ds_);}
        if(opt_izq_.size()==256*192)bmp("op_izq.bmp",256,192,opt_izq_);
        if(opt_der_.size()==256*192)bmp("op_der.bmp",256,192,opt_der_);
        if(opt_panel_.size()==224*72)bmp("op_panel.bmp",224,72,opt_panel_);
        if(opt_bot_.size()==192*64)bmp("op_bot.bmp",192,64,opt_bot_);
        if(opt_back_.size()==48*48)bmp("op_back.bmp",48,48,opt_back_);
        if(album_bg_.size()==256*192)bmp("album_bg.bmp",256,192,album_bg_);
        if(album_card_.size()==256*192)bmp("album_card.bmp",256,192,album_card_);
        if(album_header_.size()==216*24)bmp("album_header.bmp",216,24,album_header_);
        copia("FONT12T.NFTR","/data_iz/font/FONT12T.NFTR");
        copia("FONT12_ficha.NFTR","/data_iz/font/FONT12.NFTR");
        copia("ih.pkh","/data_iz/pic3d/ih.pkh");
        copia("ih.pkb","/data_iz/pic3d/ih.pkb");
        copia("MMSlot.SPF_","/data_iz/pic2d/menu/en/MMSlot.SPF_");
        return n;
    }
    const uint32_t* logo_original() const { return arte_titulo_.ok() ? arte_titulo_.logo.data() : nullptr; }
    bool logo_separado_visible() const { return arte_titulo_.ok() && info_.empty() && !opciones_verdes() && !mods_album() && pantalla_!=P::Partida; }
    std::array<int,4> caja_logo() const {
        const int w=pantalla_==P::Principal?160:108;
        return {(kAncho-w)/2,1,w,w/2};
    }
    // IE1-NTR L15: identical launcher screens reused inside paused host.
    bool in_game_l15=false;
    bool pause_font_l15()const{return fuente_.ok();}
    void pause_open_l15(int category){
        in_game_l15=true;sel_=0;ctrl_pag_=0;desplaz_=0;ctrl_kind_l9=-1;mod_confirm_=false;info_.clear();aviso_=0;capturando=false;
        if(category==-1){pantalla_=P::Mods;cargar_mods();}
        else if(category>=10){pantalla_=P::Controles;op_cat_=2;ctrl_kind_l9=category-10;}
        else{pantalla_=P::Ajustes;op_cat_=category;}
    }
    bool pause_finished_l15()const{return pantalla_==P::Principal||pantalla_==P::Opciones||(pantalla_==P::Controles&&ctrl_kind_l9<0);}
    void pause_notice_l15(const std::string& msg){aviso_=180;aviso_texto_=msg;}
    void pause_rect_l15(int x,int y,int w,int h,uint32_t c){rect(x,y,w,h,c);}
    void pause_text_l15(int x,int y,const std::string& text,uint32_t color){const bool use=fuente_ficha_l4_.ok();if(use)std::swap(fuente_,fuente_ficha_l4_);texto(x,y,juego(text),color,color,1,0xff141414u);if(use)std::swap(fuente_,fuente_ficha_l4_);}
    int pause_width_l15(const std::string& text)const{const auto& f=fuente_ficha_l4_.ok()?fuente_ficha_l4_:fuente_;int w=0;for(unsigned char c:juego(text)){auto it=f.mapa.find(c);if(it==f.mapa.end()){w+=4;continue;}int iz,av;f.ancho(it->second,iz,av);w+=av;}return w;}
    void dibujar(bool logo_externo=false);
    void guardar() {
        guardar_cfg(datos / "idiomas_l6.cfg", {{"textos", idioma}, {"voces", voces}}, nullptr);
        if(!guardar_opciones_l8()) {aviso_=180;aviso_texto_=loc({"No se guardaron las opciones","Could not save settings","Échec de l'enregistrement","Speichern fehlgeschlagen","Salvataggio fallito"});return;}
        aviso_ = 90; aviso_texto_.clear();
    }
    std::string titulo_ventana() const { return "Inazuma Eleven"; }

private:
    enum class P { Principal, Mods, Opciones, Ajustes, Controles, ModInfo, Red, Partida } pantalla_ = P::Principal;
    int op_cat_ = 0, ctrl_pag_ = 0;
    int ctrl_kind_l9=-1,hot_device_l9=0;
    int ctrl_offset_l9() const{return ctrl_kind_l9==2?1:0;}
    int ctrl_count_l9() const{return ctrl_kind_l9==2?14:12;}
    int ctrl_reset_l9() const{return ctrl_count_l9()+ctrl_offset_l9();}
    int ctrl_max_l9() const{return ctrl_reset_l9()/5;}
    bool ctrl_binding_l9(int i) const{return ctrl_kind_l9>=0 && i>=ctrl_offset_l9()&&i<ctrl_reset_l9();}
    std::vector<std::string>& ctrl_values_l9(){return ctrl_kind_l9==0?teclas:ctrl_kind_l9==1?pad_l9:hot_device_l9?hot_pad_l9:hot_l9;}
    const std::vector<std::string>& ctrl_values_l9() const{return ctrl_kind_l9==0?teclas:ctrl_kind_l9==1?pad_l9:hot_device_l9?hot_pad_l9:hot_l9;}
    std::string ctrl_device_l9() const{return captura_mando_l9()?loc({"Mando","Gamepad","Manette","Controller","Controller"}):loc({"Teclado","Keyboard","Clavier","Tastatur","Tastiera"});}
    std::string ctrl_value_l9(int i) const {const auto& v=ctrl_values_l9()[size_t(i-ctrl_offset_l9())];return v.empty()?loc({"Sin asignar","Unbound","Non assigné","Unbelegt","Non assegnato"}):v;}
    bool guardar_controles_l9(){
        IniValuesL8 m;auto& v=ctrl_values_l9();const std::string sec=captura_mando_l9()?"gamepad.":"keyboard.";
        for(size_t i=0;i<v.size();++i)m[sec+(ctrl_kind_l9==2?kHotKeysL9[i]:kNtrKeysL8[i])]=v[i];
        opciones_ok_l8=write_ini_l8(ntr_config,m);aviso_=120;
        aviso_texto_=opciones_ok_l8?"":loc({"No se guardaron los controles","Could not save controls","Échec enregistrement","Speichern fehlgeschlagen","Salvataggio fallito"});return opciones_ok_l8;
    }
    std::string ctrl_categoria_l9(int i) const {if(i==0)return loc({"Controles normales","Keyboard controls","Clavier","Tastatur","Tastiera"});if(i==1)return loc({"Controles de mando","Gamepad controls","Manette","Controller","Controller"});return loc({"Atajos (Hotkeys)","Hotkeys","Raccourcis","Hotkeys","Scorciatoie"});}
    std::vector<std::string> ctrl_hot_labels_l9() const {return {
        loc({"Avance rápido","Fast forward","Avance rapide","Vorspulen","Avanzamento"}),
        loc({"Alternar avance","Toggle speed","Bascule vitesse","Tempo umsch.","Cambia velocità"}),
        loc({"A automático","Auto A","A auto","Auto A","A auto"}),
        loc({"Alternar auto A","Toggle auto A","Bascule auto A","Auto A umsch.","Cambia auto A"}),
        loc({"Captura","Screenshot","Capture","Screenshot","Schermata"}),
        loc({"Diagnóstico","Debug dump","Diagnostic","Diagnose","Diagnostica"}),
        loc({"Pantalla completa","Fullscreen","Plein écran","Vollbild","Schermo intero"}),
        loc({"Guardar estado","Save state","Sauver état","Stand speichern","Salva stato"}),
        loc({"Cargar estado","Load state","Charger état","Stand laden","Carica stato"}),
        loc({"Ranura anterior","Previous slot","Slot précédent","Voriger Slot","Slot precedente"}),
        loc({"Ranura siguiente","Next slot","Slot suivant","Nächster Slot","Slot successivo"}),
        loc({"Menú flotante","Pause menu","Menu pause","Pausenmenü","Menu pausa"}),
        loc({"Rebobinar","Rewind","Retour","Rücklauf","Riavvolgi"}),
        loc({"Pausa sin menú","Pause only","Pause seule","Nur Pause","Solo pausa"})};}
    std::string ctrl_prompt_l9() const {return captura_mando_l9()?loc({"Pulsa botón o mueve stick. Supr: borrar. Esc: cancelar.","Press button or move stick. Del: clear. Esc: cancel.","Bouton ou stick. Suppr: effacer. Esc: annuler.","Taste oder Stick. Entf: löschen. Esc: zurück.","Pulsante o stick. Canc: elimina. Esc: annulla."}):loc({"Pulsa una tecla. Supr: borrar. Esc: cancelar.","Press key. Del: clear. Esc: cancel.","Touche. Suppr: effacer. Esc: annuler.","Taste. Entf: löschen. Esc: zurück.","Tasto. Canc: elimina. Esc: annulla."});}
    int sel_ = 0, cap_idx_ = -1, aviso_ = 0, desplaz_ = 0, mod_sel_ = 0;
    std::string aviso_texto_;          // aviso del pie (vacio = "Guardado")
    int info_scroll_ = 0, info_max_ = 0;   // desplazamiento del texto de la ficha (lineas)
    ArteTituloIE1 arte_titulo_;
    std::vector<uint32_t> slot_bg_,slot_boton_,slot_atras_,slot_cursor_,slot_cursor_b_,slot_rayo_,slot_numeros_,slot_cargar_l4_;
    Fuente fuente_ficha_l4_;
    std::vector<uint8_t> retratos_h_,retratos_b_;
    std::map<uint16_t,std::vector<uint32_t>> retratos_cache_;
    // IE1-NTR: recursos originales del MMSlot.SPF_, sin inventar datos del save.
    void cargar_slot(const Rom& rom,const fs::path& dir) {
        std::vector<uint8_t> raw,spf,pac;
        if(!leer(dir/"slot_l6"/idioma/"MMSlot.SPF_",raw) && !leer(dir/"slot_l6"/"en"/"MMSlot.SPF_",raw) && !leer(dir/"MMSlot.SPF_",raw) && !rom.archivo("/data_iz/pic2d/menu/en/MMSlot.SPF_",raw))
            rom.archivo("/data_iz/pic2d/menu/MMSlot.SPF_",raw);
        if(!ArteTituloIE1::lz10(raw,spf))return;
        auto cargar=[&](const char* nombre,int w,int h,std::vector<uint32_t>& v){
            if(!ArteTituloIE1::pieza(spf,nombre,pac) || !ArteTituloIE1::dibujar_pac(pac,w,h,4,v))v.clear();
        };
        cargar("SFDN_BG00.PAC",256,192,slot_bg_);
        cargar("SFDN_B02.PAC",224,32,slot_boton_);
        cargar("SFDN_B00.PAC",48,48,slot_atras_);
        cargar("SFDN_C00.PAC",224,128,slot_cursor_);
        cargar("SFDN_C01.PAC",224,32,slot_cursor_b_);
        cargar("SFDN_I00.PAC",24,32,slot_rayo_);
        cargar("SFDN_N00.PAC",8,160,slot_numeros_);
        if(!leer(dir/"ih.pkh",retratos_h_)||!leer(dir/"ih.pkb",retratos_b_)){rom.archivo("/data_iz/pic3d/ih.pkh",retratos_h_);rom.archivo("/data_iz/pic3d/ih.pkb",retratos_b_);}
        std::vector<uint8_t> l4;
        if(leer(dir/"cargar_partida_l4.argb",l4)&&l4.size()==224*32*4){slot_cargar_l4_.resize(224*32);for(size_t i=0;i<slot_cargar_l4_.size();++i)slot_cargar_l4_[i]=ficha_u32(l4.data()+4*i);}
        if(leer(dir/"FONT12_ficha.NFTR",l4)||rom.archivo("/data_iz/font/FONT12.NFTR",l4))fuente_ficha_l4_.cargar(std::move(l4));
    }
    // Decode actual unit icons (PackNum / LZ10 / 4bpp PAC). Missing keys stay empty.
    const std::vector<uint32_t>& retrato_ie1(uint16_t key) {
        auto it=retratos_cache_.find(key);if(it!=retratos_cache_.end())return it->second;
        return retratos_cache_.emplace(key,decodificar_retrato_ie1(key)).first->second;
    }
    std::vector<uint32_t> decodificar_retrato_ie1(uint16_t key) {
        const auto& h=retratos_h_; const auto& b=retratos_b_;
        if(!key||h.size()<0x30||std::memcmp(h.data(),"PackNum",7))return {};
        const auto count=ArteTituloIE1::u16(h,0x16);const auto stride=ArteTituloIE1::u32(h,0x1c);
        for(unsigned i=0;i<count&&0x38ull+8ull*i<=h.size();++i){size_t pos=0x30+8*i;
            if(ArteTituloIE1::u32(h,pos)!=key)continue;
            uint64_t off=uint64_t(i)*stride;unsigned n=ArteTituloIE1::u32(h,pos+4);
            if(off>b.size()||n>b.size()-off||n>stride)return {};
            std::vector<uint8_t> in(b.begin()+off,b.begin()+off+n),a;
            if(!ArteTituloIE1::lz10(in,a)||a.size()<28||ArteTituloIE1::u32(a,0)!=3)return {};
            unsigned tex=ArteTituloIE1::u32(a,4),len=ArteTituloIE1::u32(a,8),pal=ArteTituloIE1::u32(a,12),plen=ArteTituloIE1::u32(a,16),par=ArteTituloIE1::u32(a,20);
            if(uint64_t(tex)+len>a.size()||uint64_t(pal)+plen>a.size()||plen<32||uint64_t(par)+4>a.size()||a[par+2]!=2||a[par+3]!=2||len<512)return {};
            std::vector<uint32_t> src(32*32),out(16*16);int l=32,r=-1,t=32,bt=-1;
            for(int sy=0;sy<32;++sy)for(int sx=0;sx<32;++sx){unsigned c=(a[tex+(sy*32+sx)/2]>>(4*(sx&1)))&15;
                if(c){unsigned v=ArteTituloIE1::u16(a,pal+c*2);src[sy*32+sx]=0xff000000u|((v&31)*255/31)<<16|((v>>5&31)*255/31)<<8|((v>>10&31)*255/31);l=std::min(l,sx);r=std::max(r,sx);t=std::min(t,sy);bt=std::max(bt,sy);}}
            if(r<l||bt<t)return {};
            // IE1-NTR L5: native pixels, common centered 20x20 viewport.
            // The actual heads occupy 13-17 x 16 pixels inside 32x32 tiles.
            out.assign(20*20,0);
            for(int y=0;y<20;++y)for(int x=0;x<20;++x)out[y*20+x]=src[(y+6)*32+x+6];return out;
        }return {};
    }
    // Derive a thicker native-pixel label from the original NFTR glyphs.
    // Atlas labels (MODS, OPCIONES, SALIR) remain untouched.
    // L17: rotulo de boton sin escalar: glifos de FONT12T de la ROM a su tamano, trazo de 2 px
    // (valores 1 y 2 de la fuente) y sombra gris abajo a la derecha, como los botones del DS.
    bool rotulo_nativo_l17(int x,int y,int w,int h,const std::string& t,uint32_t sombra=0xff626262u) {
        if(!fuente_.ok()||w<=0||h<=0)return false;
        int cx=0,l=100000,r=-100000,tp=100000,b=-100000;
        auto tinta=[&](int v){return v==1||v==2;};
        for(unsigned char c:t){auto it=fuente_.mapa.find(c);if(it==fuente_.mapa.end()){cx+=4;continue;}int iz,av;fuente_.ancho(it->second,iz,av);
            for(int j=0;j<fuente_.ch;++j)for(int i=0;i<fuente_.cw;++i)if(tinta(fuente_.pixel(it->second,i,j))){l=std::min(l,cx+iz+i);r=std::max(r,cx+iz+i);tp=std::min(tp,j);b=std::max(b,j);}
            cx+=av+1;}
        if(r<l||r-l+2>w||b-tp+2>h)return false;
        const int ox=x+(w-(r-l+2))/2-l,oy=y+(h-(b-tp+2))/2-tp;
        for(int pasada=0;pasada<2;++pasada){cx=0;
            for(unsigned char c:t){auto it=fuente_.mapa.find(c);if(it==fuente_.mapa.end()){cx+=4;continue;}int iz,av;fuente_.ancho(it->second,iz,av);
                for(int j=0;j<fuente_.ch;++j)for(int i=0;i<fuente_.cw;++i)if(tinta(fuente_.pixel(it->second,i,j))){
                    if(pasada==0)pix(ox+cx+iz+i+1,oy+j+1,sombra);else pix(ox+cx+iz+i,oy+j,0xffffffffu);}
                cx+=av+1;}}
        return true;
    }
    void rotulo_grueso(int x,int y,int w,int h,const std::string& t,uint32_t sombra=0xff626262u,int alto=11) {
        if(!fuente_.ok()||w<=0||h<=0)return;
        auto b=tinta_op(t);int tw=b[2]-b[0]+1+int(t.size())-1,th=b[3]-b[1]+1;if(tw<=0||th<=0||tw>400)return;
        std::vector<uint8_t> mask(size_t(tw)*th);int cx=0;
        for(unsigned char c:t){auto it=fuente_.mapa.find(c);if(it==fuente_.mapa.end()){cx+=5;continue;}int iz,av;fuente_.ancho(it->second,iz,av);
            for(int j=0;j<fuente_.ch;++j)for(int i=0;i<fuente_.cw;++i){int xx=cx+iz+i-b[0],yy=j-b[1];int v=fuente_.pixel(it->second,i,j);if(v!=0&&v!=2&&xx>=0&&xx<tw&&yy>=0&&yy<th)mask[yy*tw+xx]=1;}
            cx+=av+1;}
        int oh=std::min(h-2,alto),ow=std::min(w-2,(tw*oh+th/2)/th+1);if(oh<1||ow<2)return;
        int ox=x+(w-ow)/2,oy=y+(h-oh)/2;
        auto fg=[&](int i,int j){if(i<0||i>=ow-1||j<0||j>=oh)return false;return mask[(j*th/oh)*tw+i*tw/(ow-1)]!=0;};
        for(int j=0;j<oh;++j)for(int i=0;i<ow;++i)if(fg(i,j)||fg(i-1,j))pix(ox+i+1,oy+j+1,sombra);
        for(int j=0;j<oh;++j)for(int i=0;i<ow;++i)if(fg(i,j)||fg(i-1,j))pix(ox+i,oy+j,0xffffffffu);
    }
    void dibujar_partida() {
        constexpr int x=72,y=16;
        rect(0,0,kAncho,kAlto,0xff101b44);
        auto pegar=[&](const std::vector<uint32_t>& v,int w,int h,int ox,int oy,int sy=0){
            if(v.size()<size_t(w)*(h+sy))return;
            for(int j=0;j<h;++j)for(int i=0;i<w;++i){uint32_t c=v[(j+sy)*w+i];if(c>>24)pix(ox+i,oy+j,c);}
        };
        if(slot_bg_.size()==256*192)pegar(slot_bg_,256,192,x,y);
        else {rect(x,y,256,192,0xff304da9);rect(x+18,y+12,220,120,0xffb93800);}
        auto texto_c=[&](int cx,int yy,int w,const std::string& s){
            // IE1-NTR L4: native 1-bit cartridge font for save summary only, no artificial shadows.
            const bool swap_font=fuente_ficha_l4_.ok();if(swap_font)std::swap(fuente_,fuente_ficha_l4_);
            linea_op(x+cx-w/2,y+yy,w,13,s,0xffffffffu,0,true,0xff582100u);
            if(swap_font)std::swap(fuente_,fuente_ficha_l4_);
        };
        auto num=[&](int cx,int yy,int w,const std::string& s){
            if(slot_numeros_.size()!=8*160 || int(s.size())*9>w){linea_op(x+cx-w/2,y+yy,w,15,s,0xffffffffu,0,true,0xff8d4100u);return;}
            int ox=x+cx-int(s.size()*9)/2;
            for(unsigned char c:s){if(c>='0'&&c<='9')pegar(slot_numeros_,8,16,ox,y+yy,(c-'0')*16);ox+=9;}
        };
        if(ficha.ok){
            texto_c(128,19,174,ficha.nombre.empty()?loc({"Continuar","Continue","Continuer","Fortsetzen","Continua"}):ficha.nombre);
            // The EU rank enum is not yet mapped to localized names; do not invent one.
            num(104,31,32,std::to_string(ficha.nivel));num(200,31,32,std::to_string(ficha.miembros));
            unsigned mins=ficha.tiempo/3600;num(144,47,35,std::to_string(mins/60));num(192,47,30,std::to_string(mins%60));
            texto_c(46,74,45,"Ep. "+std::to_string(ficha.episodio));
            pegar(slot_rayo_,24,16,x+72,y+72);
            for(int i=0;i<4;++i)pegar(retrato_ie1(ficha.jugadores[i]),20,20,x+110+28*i,y+68);
            texto_c(181,99,88,ficha.equipo.empty()?"--":ficha.equipo);
            texto_c(104,114,30,"--"); // L5: wireless duel wins/title; offsets and no-duel display not verified
        }else{
            texto_c(128,14,174,partida_existe?(partida_tamano?loc({"Partida sin verificar","Unverified save","Partie non vérifiée","Spielstand ungeprüft","Salvataggio non verificato"}):loc({"SAV incompatible","Incompatible save","Sauvegarde incompatible","Inkompatibler Spielstand","Salvataggio incompatibile"})):loc({"Sin partida","No save","Sans partie","Kein Spielstand","Nessun salvataggio"}));
            texto_c(162,68,117,partida_existe?"SAV":loc({"Nueva partida","New game","Nouvelle partie","Neues Spiel","Nuova partita"}));
        }
        if(slot_boton_.size()==224*32){
            pegar(slot_boton_,224,32,x+16,y+138);
            rect(x+16+89,y+138+9,51,14,slot_boton_[16*224+40]);
        }else rect(x+16,y+138,224,28,0xff264576);
        if(idioma=="es"&&slot_cargar_l4_.size()==224*32)pegar(slot_cargar_l4_,224,32,x+16,y+138);
        else {if(slot_boton_.size()==224*32)rect(x+48,y+146,184,17,slot_boton_[16*224+40]);linea_op(x+48,y+142,184,22,juego(loc({"Cargar partida","Load save","Charger partie","Spielstand laden","Carica partita"})),0xffffffffu,0,true,0xff202020u);}
        if(slot_atras_.size()==48*48)pegar(slot_atras_,48,24,x+200,y+168);
        else texto_c(220,174,44,loc({"B Salir","B Back","B Retour","B Zurück","B Esci"}));
        if(sel_==0)pegar(slot_cursor_,224,128,x+16,y+8);
        else if(sel_==1)pegar(slot_cursor_b_,224,32,x+16,y+138);
        else {const auto r=caja(sel_,3);rect(r[0],r[1],r[2],1,0xffffe79bU);rect(r[0],r[1]+r[3]-1,r[2],1,0xffffe79bU);}
    }
    // L4: sprites del menu principal DS; independientes del resto de pantallas.
    std::vector<uint32_t> boton_ds_, cursor_ds_, rotulos_principal_, rotulos_l3_, rotulos_en_l6_;
    bool rotulo_l3(int i,int x,int y,int w,int h,uint32_t sombra=0xff626262u) {
        const auto& atlas_l6=idioma=="en"?rotulos_en_l6_:rotulos_l3_;
        if(atlas_l6.size()!=160*42||i<0||i>2)return false;
        int l=160,r=-1,t=14,b=-1;
        for(int j=0;j<14;++j)for(int k=0;k<160;++k)if(atlas_l6[(i*14+j)*160+k]>>24){l=std::min(l,k);r=std::max(r,k);t=std::min(t,j);b=std::max(b,j);}
        if(r<l||b<t||r-l+1>w||b-t+1>h)return false;
        int ox=x+(w-(r-l+1))/2-l,oy=y+(h-(b-t+1))/2-t;
        for(int j=t;j<=b;++j)for(int k=l;k<=r;++k){auto c=atlas_l6[(i*14+j)*160+k];if(c>>24)pix(ox+k,oy+j,(c&0xff)>150?c:sombra);}
        return true;
    }
    int grupo_rotulos() const {
        if(idioma=="es" || idioma=="sp") return 0;
        if(idioma=="fr") return 2;
        if(idioma=="de" || idioma=="ge") return 3;
        if(idioma=="it") return 4;
        return 1;
    }
    bool rotulos_ok() const { return rotulos_principal_.size()==200*350; }
    std::array<int,4> limites_rotulo(int i) const {
        std::array<int,4> b={200,14,-1,-1};
        if(!rotulos_ok() || i<0 || i>=5) return b;
        const int row=(grupo_rotulos()*5+i)*14;
        for(int y=0;y<14;++y) for(int x=0;x<200;++x) {
            if(!(rotulos_principal_[(row+y)*200+x]>>24)) continue;
            b[0]=std::min(b[0],x);b[1]=std::min(b[1],y);b[2]=std::max(b[2],x);b[3]=std::max(b[3],y);
        }
        return b;
    }
    // L8: measure the actual drawn frame and arrow, not the nominal button box.
    uint32_t pixel_boton_ds(int x,int y,int w,bool seleccionado) const {
        const int sy=y<4?y:y<22?y+3:y+6;
        const int extra=w-128;
        const int sx=x<32?x:x<32+extra?31:x-extra;
        const uint32_t c=boton_ds_[sy*128+sx];
        const uint32_t cursor=cursor_ds_[sy*128+sx];
        return seleccionado && (cursor>>24)?cursor:c;
    }
    // Half-open rectangle [left,right) x [top,bottom). The longest uninterrupted
    // dark fill excludes both the square/arrow and the outer frame. Intersection
    // of both states keeps the label stationary when the cursor moves.
    std::array<int,4> zona_rotulo_ds(int w) const {
        const auto libre=[&](int x,int y) {
            return pixel_boton_ds(x,y,w,false)==0xff313131u &&
                   pixel_boton_ds(x,y,w,true)==0xff313131u;
        };
        const int mid=13;
        int left=0,right=0;
        for(int x=0;x<w;) {
            if(!libre(x,mid)){++x;continue;}
            const int a=x;while(x<w && libre(x,mid))++x;
            if(x-a>right-left){left=a;right=x;}
        }
        if(right-left<w/2) return {28,4,w-6,22}; // defensive fallback
        const auto fila_libre=[&](int y) {
            for(int x=left;x<right;++x) if(!libre(x,y))return false;
            return true;
        };
        int top=mid,bottom=mid+1;
        while(top>0 && fila_libre(top-1))--top;
        while(bottom<26 && fila_libre(bottom))++bottom;
        return {left,top,right,bottom};
    }
    int ancho_principal_ds() const {
        // Reserve icon and frame margins; widen equally for long languages.
        int w=152;
        if(rotulos_ok()) for(int i=0;i<5;++i) {
            auto b=limites_rotulo(i);w=std::max(w,b[2]-b[0]+1+2*28);
        }
        return (w+1)&~1;
    }
    bool pintar_rotulo_principal(const std::array<int,4>& r,int i) {
        auto b=limites_rotulo(i);if(b[2]<b[0] || b[3]<b[1])return false;
        const int w=b[2]-b[0]+1,h=b[3]-b[1]+1;
        const auto z=zona_rotulo_ds(r[2]);
        if(w>z[2]-z[0] || h>z[3]-z[1]) return false;
        const int ox=r[0]+z[0]+(z[2]-z[0]-w)/2-b[0];
        const int oy=r[1]+z[1]+(z[3]-z[1]-h)/2-b[1];
        const int row=(grupo_rotulos()*5+i)*14;
        for(int y=b[1];y<=b[3];++y)for(int x=b[0];x<=b[2];++x){
            const auto c=rotulos_principal_[(row+y)*200+x];if(c>>24)pix(ox+x,oy+y,c);
        }
        return true;
    }
    bool botones_ds_ok() const { return boton_ds_.size()==128*40 && cursor_ds_.size()==128*40; }
    void cargar_botones_ds(const Rom& rom,const fs::path& dir,bool desde_rom) {
        boton_ds_.clear(); cursor_ds_.clear(); rotulos_principal_.clear();rotulos_l3_.clear();
        std::vector<uint8_t> l3;if(leer(dir/"rotulos_l3.argb",l3)&&l3.size()==160*42*4){rotulos_l3_.resize(160*42);for(size_t i=0;i<rotulos_l3_.size();++i)rotulos_l3_[i]=ficha_u32(l3.data()+4*i);}
        std::vector<uint8_t> en6;if(leer(dir/"rotulos_en_l6.argb",en6)&&en6.size()==160*42*4){rotulos_en_l6_.resize(160*42);for(size_t i=0;i<rotulos_en_l6_.size();++i)rotulos_en_l6_[i]=ficha_u32(en6.data()+4*i);}
        ArteTituloIE1::bmp(dir/"rotulos_principal_ds.bmp",200,350,rotulos_principal_);   // L17: rotulos propios, tambien con arte de la ROM
        if(!desde_rom) {
            ArteTituloIE1::bmp(dir/"boton_ds.bmp",128,40,boton_ds_);
            ArteTituloIE1::bmp(dir/"cursor_ds.bmp",128,40,cursor_ds_);
        } else {
            for(const char* idioma : {"en","sp","fr","ge","de","it",""}) {
                std::string ruta="/data_iz/pic2d/title/";
                if(*idioma) ruta+=std::string(idioma)+"/";
                std::vector<uint8_t> raw,a,p;
                if(!rom.archivo(ruta+"MTSIni.SPF_",raw)||!ArteTituloIE1::lz10(raw,a)) continue;
                if(!ArteTituloIE1::pieza(a,"STDN_I00.PAC",p)||!ArteTituloIE1::dibujar_pac(p,128,40,4,boton_ds_)) continue;
                if(!ArteTituloIE1::pieza(a,"STDN_C00.PAC",p)) {boton_ds_.clear();continue;}
                if(!ArteTituloIE1::dibujar_pac(p,128,40,4,cursor_ds_)) {
                    std::vector<uint32_t> atlas;
                    if(!ArteTituloIE1::dibujar_pac(p,144,72,4,atlas)) {boton_ds_.clear();continue;}
                    cursor_ds_.assign(128*40,0);
                    for(int y=0;y<32;++y) std::copy_n(atlas.begin()+y*144+16,128,cursor_ds_.begin()+y*128);
                }
                break;
            }
        }
        if(!botones_ds_ok()) {boton_ds_.clear();cursor_ds_.clear();return;}
        // El texto de la ROM viene incrustado. Copiar el gris interior de cada fila.
        for(int y=12;y<=21;++y) for(int x=25;x<=123;++x) boton_ds_[y*128+x]=boton_ds_[y*128+25];
        // L17: los rotulos de otros idiomas (tildes, letras con cola) salen de las filas 12..21.
        for(int y=5;y<=25;++y){if(boton_ds_[y*128+25]!=0xff313131u)continue;for(int x=25;x<=123;++x)boton_ds_[y*128+x]=0xff313131u;}
    }
    void dibujar_boton_ds(const std::array<int,4>& r,bool seleccionado,const std::string& etiqueta,int i) {
        // Mantener esquinas e icono 1:1, retirar solo las bandas vacias 4..6 y 25..27.
        for(int y=0;y<26;++y) for(int x=0;x<r[2];++x) {
            const uint32_t c=pixel_boton_ds(x,y,r[2],seleccionado);
            if(c>>24) pix(r[0]+x,r[1]+y,c);
        }
        if(i>1 && pintar_rotulo_principal(r,i)) return;
        if(i<2 && (idioma=="es"||idioma=="en")){auto z=zona_rotulo_ds(r[2]);if(rotulo_l3(i,r[0]+z[0],r[1]+z[1],z[2]-z[0],z[3]-z[1]))return;}
        std::string t=etiqueta;
        for(char& c:t) {
            if(c>='a'&&c<='z') c=char(c-'a'+'A');
            else if(static_cast<unsigned char>(c)==0xBA) c=char(0xD9); // e acute -> E acute
        }
        const auto z=zona_rotulo_ds(r[2]);
        // L17: sin los rotulos propios, rotulo grueso derivado de la fuente de la ROM (mismo estilo).
        if(!rotulos_ok()&&rotulo_nativo_l17(r[0]+z[0],r[1]+z[1],z[2]-z[0],z[3]-z[1],t))return;
        linea_op(r[0]+z[0],r[1]+z[1],z[2]-z[0],z[3]-z[1],t,0xffffffffu,0,true,0xff626262u);
    }
    // L9: Communication art, independent of the principal menu.
    std::vector<uint32_t> opt_izq_,opt_der_,opt_panel_,opt_bot_,opt_back_;
    bool opciones_verdes() const {return pantalla_==P::Opciones||pantalla_==P::Ajustes||pantalla_==P::Controles||pantalla_==P::Red;}
    int lang_opt() const {return grupo_rotulos();}
    std::string loc(const std::array<const char*,5>& v) const {return v[size_t(lang_opt())];}
    std::string nombre_categoria(int i) const {
        if(i==0)return loc({"Gráficos","Graphics","Graphismes","Grafik","Grafica"});
        if(i==1)return loc({"Juego y audio","Game and audio","Jeu et audio","Spiel und Audio","Gioco e audio"});
        if(i==2)return t_.controles;
        if(i==4)return loc({"Llenado","Screen fill","Remplissage","Bildfüllung","Riempimento"});
        return t_.idioma;
    }
    int ajuste_actual() const {
        if(pantalla_!=P::Ajustes)return -1;
        if(op_cat_==0 && sel_<6)return sel_+2;
        if(op_cat_==1 && sel_<5)return sel_+8;
        if(op_cat_==3 && sel_<2)return sel_;
        if(op_cat_==4 && sel_<4)return sel_+13;
        return -1;
    }
    std::string valor_ajuste(int i) const {
        switch(i){
            case 0:return nombre_idioma(idioma,idioma);
            case 1:return nombre_idioma(voces,idioma);
            case 2:return pant_completa?t_.completa:t_.ventana;
            case 3:return std::to_string(tamano)+"x ("+std::to_string(tamano*(layout_l8b==2?384:layout_l8b==1?512:256))+"x"+std::to_string(tamano*(layout_l8b==2?216:layout_l8b==1?192:384))+")";
            case 4:return layout_l8b==2?loc({"Tres pantallas","Three screens","Trois écrans","Drei Bildschirme","Tre schermi"}):layout_l8b==1?t_.horizontal:t_.vertical;
            case 5:switch(fill_l8c){case 1:return t_.entero;case 2:return loc({"Completo","Full","Complet","Voll","Completo"});case 3:return loc({"Personalizado","Custom","Personnalisé","Benutzerdefiniert","Personalizzato"});default:return loc({"Proporcional","Proportional","Proportionnel","Proportional","Proporzionale"});}
            case 6:return std::to_string(res3d)+"x ("+std::to_string(256*res3d)+"x"+std::to_string(192*res3d)+")";
            case 7:switch(filtro){case 1:return loc({"Suave","Smooth","Lisse","Weich","Morbido"});case 2:return loc({"Nítido suave","Sharp smooth","Net lissé","Scharf weich","Nitido morbido"});case 3:return "LCD";default:return loc({"Nítido","Nearest","Net","Scharf","Nitido"});}
            case 8:return mostrar_fps?t_.si:t_.no;
            case 9:return std::to_string(volumen)+"%";
            case 10:return std::to_string(velocidad)+"x";
            case 11:return rebobinar?t_.si:t_.no;
            case 12:return std::to_string(segundos)+" s";
            case 13:return std::to_string(fill_width)+"%";case 14:return std::to_string(fill_height)+"%";case 15:return std::to_string(screen_gap)+"%";case 16:return std::to_string(hybrid_small_width)+"%";
            default:return "";
        }
    }
    std::string ayuda_categoria(int i) const {
        switch(i){
        case 0:return loc({"Ajusta el tamaño de ventana y la disposición de las pantallas.","Adjust window size and screen layout.","Règle la taille de la fenêtre et la disposition des écrans.","Passe Fenstergröße und Bildschirmanordnung an.","Regola la finestra e la disposizione degli schermi."});
        case 1:return loc({"FPS, volumen, avance rápido y rebobinado.","FPS, volume, fast forward and rewind.","FPS, volume, avance rapide et retour.","FPS, Lautstärke, Vorspulen und Rücklauf.","FPS, volume, avanzamento e riavvolgimento."});
        case 2:return loc({"Asigna las teclas de los botones de Nintendo DS.","Assign the Nintendo DS button keys.","Configure les touches des boutons Nintendo DS.","Belege die Tasten der Nintendo DS.","Assegna i tasti dei pulsanti Nintendo DS."});
        case 4:return loc({"Ajustes del llenado personalizado y separación.","Custom fill and screen spacing.","Remplissage personnalisé.","Benutzerdefinierte Füllung.","Riempimento personalizzato."});
        default:return loc({"Elige el idioma de los textos y de las voces.","Choose the text and voice languages.","Choisis la langue des textes et des voix.","Wähle die Text- und Sprachsprache.","Scegli la lingua dei testi e delle voci."});
        }
    }
    std::string ayuda_ajuste(int i) const {
        switch(i){
        case 0:return loc({"Cambia los textos del juego y del lanzador.","Change game and launcher text.","Change les textes du jeu et du lanceur.","Ändert Spiel- und Launchertexte.","Cambia i testi del gioco e del launcher."});
        case 1:return loc({"Selecciona el paquete de voces instalado.","Choose an installed voice pack.","Choisis un pack de voix installé.","Wähle ein installiertes Sprachpaket.","Scegli un pacchetto di voci installato."});
        case 2:return loc({"Alterna entre ventana y pantalla completa.","Switch between windowed and fullscreen.","Alterne entre fenêtre et plein écran.","Wechsle zwischen Fenster und Vollbild.","Passa da finestra a schermo intero."});
        case 3:return loc({"Tamaño de salida de la ventana. No cambia la resolución 3D interna.","Window output size. Does not change internal 3D resolution.","Taille de sortie. Ne change pas la résolution 3D interne.","Fenstergröße, nicht die interne 3D-Auflösung.","Dimensione della finestra, non della risoluzione 3D interna."});
        case 4:return loc({"Vertical, horizontal o tres pantallas (IE3).","Vertical, horizontal or three screens (IE3).","Vertical, horizontal ou trois écrans (IE3).","Vertikal, horizontal oder drei Bildschirme (IE3).","Verticale, orizzontale o tre schermi (IE3)."});
        case 5:return loc({"Completo llena la ventana; personalizado ajusta ancho y alto en Llenado.","Full fills the window; Custom uses width and height in Screen fill.","Complet remplit la fenêtre.","Voll füllt das Fenster.","Completo riempie la finestra."});
        case 13:case 14:return loc({"Solo en modo Personalizado.","Only in Custom mode.","Mode personnalisé uniquement.","Nur benutzerdefiniert.","Solo in modalità personalizzata."});
        case 15:return loc({"Espacio entre pantallas.","Space between screens.","Espace entre écrans.","Abstand zwischen Bildschirmen.","Spazio tra schermi."});
        case 16:return loc({"Ancho de las pantallas pequeñas en el modo de tres pantallas.","Small screens width in three-screen mode.","Largeur des petits écrans.","Breite der kleinen Bildschirme.","Larghezza degli schermi piccoli."});
        case 6:return loc({"Resolución interna del 3D. Hasta 4x.","Internal 3D resolution. Up to 4x.","Résolution 3D interne. Jusqu'à 4x.","Interne 3D-Auflösung. Bis 4x.","Risoluzione 3D interna. Fino a 4x."});
        case 7:return loc({"Filtro de escalado de ambas pantallas.","Scaling filter for both screens.","Filtre des deux écrans.","Filter für beide Bildschirme.","Filtro per entrambi gli schermi."});
        case 8:return loc({"Muestra los FPS en la ventana o en pantalla completa.","Show FPS in windowed or fullscreen play.","FPS en fenêtre ou plein écran.","FPS im Fenster oder Vollbild.","Mostra FPS in finestra o a schermo intero."});
        case 9:return loc({"Volumen del juego.","Game volume.","Volume du jeu.","Spiellautstärke.","Volume del gioco."});
        case 10:return loc({"Velocidad al activar avance rápido.","Speed while fast forward is active.","Vitesse en avance rapide.","Geschwindigkeit beim Vorspulen.","Velocità di avanzamento."});
        case 11:return loc({"Permite retroceder durante el juego.","Allow rewinding during play.","Autorise le retour en arrière.","Rücklauf im Spiel erlauben.","Consente di riavvolgere."});
        case 12:return loc({"Duración máxima del rebobinado.","Maximum rewind duration.","Durée maximale du retour.","Maximale Rücklaufdauer.","Durata massima di riavvolgimento."});
        default:return "";
        }
    }
    void cargar_opciones_ds(const Rom& rom,const fs::path& dir,bool desde_rom) {
        opt_izq_.clear();opt_der_.clear();opt_panel_.clear();opt_bot_.clear();opt_back_.clear();
        if(!desde_rom) {
            ArteTituloIE1::bmp(dir/"op_izq.bmp",256,192,opt_izq_);
            ArteTituloIE1::bmp(dir/"op_der.bmp",256,192,opt_der_);
            ArteTituloIE1::bmp(dir/"op_panel.bmp",224,72,opt_panel_);
            ArteTituloIE1::bmp(dir/"op_bot.bmp",192,64,opt_bot_);
            ArteTituloIE1::bmp(dir/"op_back.bmp",48,48,opt_back_);
        } else {
            for(const char* lang:{"en","sp","fr","ge","de","it",""}) {
                const std::string ruta=std::string("/data_iz/pic2d/")+(*lang?std::string(lang)+"/":"");
                std::vector<uint8_t> a,b,raw,p;
                if(!rom.archivo(ruta+"STSWic.SPF_",raw)||!ArteTituloIE1::lz10(raw,a))continue;
                if(!rom.archivo(ruta+"MTSWiM.SPF_",raw)||!ArteTituloIE1::lz10(raw,b))continue;
                auto get=[&](const std::vector<uint8_t>& src,const char* n,int w,int h,std::vector<uint32_t>& v){return ArteTituloIE1::pieza(src,n,p)&&ArteTituloIE1::dibujar_pac(p,w,h,4,v);};
                std::vector<uint32_t> all;
                if(get(a,"WMUP_BG00.PAC",256,192,opt_izq_)&&get(b,"WMDN_BG00.PAC",256,192,opt_der_)&&get(a,"WMU_W00.PAC",224,72,opt_panel_)&&get(b,"WMD_B01.PAC",192,480,all)&&get(b,"WMD_B00.PAC",48,48,opt_back_)) {opt_bot_.assign(all.begin(),all.begin()+192*64);break;}
            }
        }
        // Remove the baked Duelo label only; retain arrow, blue fill and corners.
        if(opt_bot_.size()==192*64)for(int state=0;state<2;++state)for(int y=4;y<22;++y)for(int x=42;x<184;++x)opt_bot_[(state*32+y)*192+x]=opt_bot_[(state*32+y)*192+60];
        // Erase the baked localised exit label; preserve B icon.
        if(opt_back_.size()==48*48)for(int state=0;state<2;++state)for(int y=6;y<19;++y)for(int x=20;x<43;++x)opt_back_[(state*24+y)*48+x]=opt_back_[(state*24+y)*48+19];
        // L17: el rotulo de otros idiomas empieza en la columna 18: rellenar todo el hueco
        // interior (limites por fila del boton, iguales en los cinco idiomas).
        if(opt_back_.size()==48*48){
            static constexpr int fin[2][19]={{40,42,43,43,44,44,44,44,44,44,44,44,44,43,43,42,40,0,0},{0,40,42,43,43,44,44,44,44,44,44,44,44,44,43,43,42,40,0}};
            for(int state=0;state<2;++state){const uint32_t f=opt_back_[(state*24+4)*48+30];
                for(int y=3;y<=20;++y){const int x1=fin[state][y-3];for(int x=18;x<=x1&&x1;++x)opt_back_[(state*24+y)*48+x]=f;}}
        }
    }
    static int coord_op(int v,int n,int size,int border=0) {
        if(!border)return v*size/n;
        if(v<border)return v;if(v>=n-border)return size-n+v;
        return border+(v-border)*(size-2*border)/std::max(1,n-2*border);
    }
    void blit_op(const std::vector<uint32_t>& a,int sw,int sh,int x,int y,int w,int h,int border=0,int row=0) {
        if(a.size()<size_t(sw)*(row+sh)||w<=0||h<=0)return;
        for(int j=0;j<h;++j)for(int i=0;i<w;++i){auto c=a[(row+coord_op(j,h,sh,border))*sw+coord_op(i,w,sw,border)];if(c>>24)pix(x+i,y+j,c);}
    }
    // Destination bounds for a source rectangle; map actual pixels, not rounded ratios.
    template<class F> static std::array<int,2> tramo_op(int n,int first,int last,F map) {
        int a=0,b=n;while(a<n&&map(a)<first)++a;while(b>a&&map(b-1)>=last)--b;
        return {a,b};
    }
    std::array<int,4> zona_volver_op(int w,int h) const {
        auto a=tramo_op(w,20,43,[&](int x){return coord_op(x,w,48,19);});
        // The original label is erased in source rows 6..18. The vertical
        // 24-pixel image is not rescaled in the current menu.
        auto b=tramo_op(h,6,19,[&](int y){return coord_op(y,h,24,19);});
        return {a[0],b[0],a[1],b[1]};
    }
    // L10: common typography grid. Measure ink incl. shadow; keep a fixed
    // font-cell baseline instead of moving text when accents/descenders change.
    std::array<int,4> tinta_op(const std::string& t) const {
        int cx=0;std::array<int,4> b={100000,100000,-100000,-100000};
        for(unsigned char ch:t){auto it=fuente_.mapa.find(ch);if(it==fuente_.mapa.end()){cx+=4;continue;}
            int iz,av;fuente_.ancho(it->second,iz,av);
            for(int yy=0;yy<fuente_.ch;++yy)for(int xx=0;xx<fuente_.cw;++xx)if(fuente_.pixel(it->second,xx,yy)){
                b[0]=std::min(b[0],cx+iz+xx);b[2]=std::max(b[2],cx+iz+xx);b[1]=std::min(b[1],yy);b[3]=std::max(b[3],yy);}
            cx+=av;
        }return b;
    }
    int ancho_tinta_op(const std::string& t) const {auto b=tinta_op(t);return std::max(0,b[2]-b[0]+1);}
    // L13: one text fitting/alignment path. Input here is DS encoding.
    std::string ajustar_op(std::string t,int w,bool puntos=false) const {
        if(w<=0)return {};
        if(!puntos&&ancho_tinta_op(t)<=w)return t;
        const std::string cola="...";
        if(ancho_tinta_op(cola)>w)return {};
        while(!t.empty()&&ancho_tinta_op(t+cola)>w)t.pop_back();
        while(!t.empty()&&t.back()==' ')t.pop_back();
        return t+cola;
    }
    // Alignment: 0 centre, -1 left, 1 right. The baseline is constant within
    // a row. Accent/descender extents are clamped only when actually needed.
    void linea_op(int x,int y,int w,int h,std::string t,uint32_t c=0xffffffffu,int align=0,bool centro_vertical=false,uint32_t sombra=0xff202020u) {
        if(w<=0||h<=0||!fuente_.ok())return;
        t=ajustar_op(std::move(t),w);
        const auto b=tinta_op(t);const int tw=b[2]-b[0]+1,th=b[3]-b[1]+1;
        if(tw<=0||tw>w||th<=0||th>h)return;
        const int dx=align<0?0:align>0?w-tw:(w-tw)/2;
        const int base=centro_vertical?y+(h-th)/2-b[1]:y+(h-fuente_.ch)/2;
        const int dy=std::clamp(base,y-b[1],y+h-1-b[3]);
        texto(x+dx-b[0],dy,t,c,c,1,sombra);
    }
    void rotulo_op(int x,int y,int w,int h,const std::string& utf,uint32_t c=0xffffffffu,int align=0,bool cv=false){linea_op(x,y,w,h,juego(utf),c,align,cv);}
    std::vector<std::string> lineas_op(const std::string& utf,int w) const {
        std::vector<std::string> ls;if(w<=0)return ls;
        // Keep paragraph breaks from mod.txt instead of flattening them.
        std::istringstream all(juego(utf));std::string paragraph;
        while(std::getline(all,paragraph)) {
            std::istringstream in(paragraph);std::string word,line;bool had=false;
            while(in>>word){had=true;
                if(!line.empty()&&ancho_tinta_op(line+" "+word)>w){ls.push_back(line);line.clear();}
                while(ancho_tinta_op(word)>w){size_t n=1;while(n<word.size()&&ancho_tinta_op(word.substr(0,n+1))<=w)++n;ls.push_back(ajustar_op(word.substr(0,n),w));word.erase(0,n);}
                if(!word.empty())line+=line.empty()?word:" "+word;
            }if(!line.empty())ls.push_back(line);else if(!had)ls.emplace_back();
        }return ls;
    }
    void parrafo_op(int x,int y,int w,int h,const std::string& utf,uint32_t c=0xffffffffu,int align=0,bool centrar_bloque=false) {
        const int lh=14,maxlines=h/lh;if(maxlines<=0)return;auto ls=lineas_op(utf,w);
        if(int(ls.size())>maxlines){ls.resize(size_t(maxlines));ls.back()=ajustar_op(ls.back(),w,true);}
        if(centrar_bloque)y+=(h-int(ls.size())*lh)/2;
        for(size_t i=0;i<ls.size();++i)linea_op(x,y+int(i)*lh,w,lh,ls[i],c,align);
    }
    // Measure the flat blue area in both rendered button states. Use the
    // intersection, so selecting an item cannot shift its text. Exclude icon.
    std::array<int,4> zona_op() const {
        if(opt_bot_.size()!=192*64)return {42,4,184,22};
        auto libre=[&](int x,int y){return opt_bot_[y*192+x]==opt_bot_[13*192+100]&&opt_bot_[(32+y)*192+x]==opt_bot_[45*192+100];};
        int a=0,b=0;for(int x=0;x<192;){if(!libre(x,13)){++x;continue;}int l=x;while(x<192&&libre(x,13))++x;if(x-l>b-a){a=l;b=x;}}
        if(b-a<100)return {42,4,184,22};
        auto fila=[&](int y){for(int x=a;x<b;++x)if(!libre(x,y))return false;return true;};
        int t=13,d=14;while(t>0&&fila(t-1))--t;while(d<26&&fila(d))++d;
        if(d-t<fuente_.ch)return {42,4,184,22};return {a,t,b,d};
    }
    // L11: the network screen shares the L10 grid and original art.
    std::string valor_red(int i) const {
        if(i<0||i>5)return "";
        static const char* codes[]={"en","es","fr","de","it","jp"};
        bool loaded=rom_ie2_l13?ie2_ready_l13(codes[i]):i==0?base_rom_l6:(i==5?jp_rom_l6:std::find(idiomas_disp.begin(),idiomas_disp.end(),codes[i])!=idiomas_disp.end());
        if((rom_ie2_l13&&!base_rom_l6)||(i&&!rom_base_l13()))return loc({"Bloqueado: carga la base","Locked: load base first","Bloqué: ROM de base","Gesperrt: Basis laden","Bloccato: carica base"});
        return loaded?loc({"Importada","Imported","Importée","Importiert","Importata"}):loc({"No importada","Not imported","Non importée","Nicht importiert","Non importata"});
    }
    std::string ayuda_red_op(int i) const {
        if(rom_ie2_l13){
            if(i==0)return loc({"Tormenta de Fuego en inglés. Base obligatoria del mod.","English Firestorm. Required mod base.","Tempête de Feu en anglais. Base requise.","Feuersturm Englisch. Basis erforderlich.","Tempesta di Fuoco inglese. Base obbligatoria."});
            return loc({"Importa gráficos y recursos del mod en este idioma.","Import mod graphics and resources in this language.","Importer les ressources du mod.","Mod-Ressourcen importieren.","Importa le risorse del mod."});
        }
        if(i==0)return loc({"Base inglesa YEEP obligatoria. Se conserva el paquete existente.","Required English YEEP base. Existing valid package is accepted.","Base anglaise YEEP obligatoire.","Englische YEEP-Basis erforderlich.","Base inglese YEEP richiesta."});
        if(i==5)return loc({"Solo habilita el mod de voces japonesas.","Unlocks Japanese voices mod only.","Mod voix japonaises uniquement.","Nur Mod für japanische Stimmen.","Solo mod voci giapponesi."});
        return loc({"Importa textos y voces de esta ROM.","Import text and voices from this ROM.","Importer textes et voix.","Texte und Stimmen importieren.","Importa testi e voci."});
    }
    std::string titulo_rom_l6() const {return loc({"Cargar ROM","Load ROM","Charger ROM","ROM laden","Carica ROM"});}
    void dibujar_opciones_verdes() {
        rect(0,0,kAncho,kAlto,0xff38c35bu);
        blit_op(opt_izq_,256,192,0,0,200,225,3);blit_op(opt_der_,256,192,200,0,200,225,3);
        const auto ops=opciones_actuales();const int n=int(ops.size());
        const bool back=sel_==n-1;const int idx=ajuste_actual();
        const std::string titulo=ops[size_t(std::clamp(sel_,0,n-1))];
        std::string info,valor;
        if(back)info=loc({"Regresa al menú anterior.","Return to the previous menu.","Retourne au menu précédent.","Zurück zum vorherigen Menü.","Torna al menu precedente."});
        else if(pantalla_==P::Red){info=escribiendo()?t_.escribe_ip:ayuda_red_op(sel_);valor=valor_red(sel_);}
        else if(pantalla_==P::Opciones)info=ayuda_categoria(sel_);
        else if(pantalla_==P::Ajustes){info=ayuda_ajuste(idx);valor=valor_ajuste(idx);}
        else if(ctrl_kind_l9<0)info=loc({"Elige una categoría de controles.","Choose a control category.","Choisis une catégorie.","Kategorie auswählen.","Scegli una categoria."});
        else if(ctrl_kind_l9==2&&sel_==0){info=loc({"Cambia el dispositivo de los atajos.","Switch the hotkey input device.","Changer le périphérique.","Eingabegerät wechseln.","Cambia dispositivo."});valor=ctrl_device_l9();}
        else if(ctrl_binding_l9(sel_)){info=capturando?ctrl_prompt_l9():loc({"Intro o clic para asignar. Supr para borrar durante la captura.","Enter or click to bind. Del clears during capture.","Entrée pour affecter. Suppr pour effacer.","Enter zum Belegen. Entf zum Löschen.","Invio per assegnare. Canc per eliminare."});valor=ctrl_value_l9(sel_);}
        else info=loc({"Restaura las teclas originales.","Restore the default keys.","Rétablit les touches par défaut.","Standardtasten wiederherstellen.","Ripristina i tasti predefiniti."});
        const std::string seccion=pantalla_==P::Red?(rom_ie2_l13?loc({"ROM de IE2","IE2 ROMs","ROM IE2","IE2-ROMs","ROM IE2"}):titulo_rom_l6()):(pantalla_==P::Opciones?t_.opciones:(pantalla_==P::Controles&&ctrl_kind_l9>=0?ctrl_categoria_l9(ctrl_kind_l9):nombre_categoria(op_cat_)));
        rotulo_op(12,14,176,17,seccion,0xff16385au);
        rect(9,46,182,24,0xff202020u);rect(11,48,178,20,0xff3862a3u);rect(13,50,174,16,0xff294a83u);
        rotulo_op(14,50,172,16,titulo,0xffffc45au);
        if(opt_panel_.size()==224*72)blit_op(opt_panel_,224,72,4,80,192,108,12);else {rect(8,80,184,108,0xffdddddd);rect(11,83,178,102,0xff202020);}
        // Fixed anchors for help and value. Help never jumps when a value appears.
        parrafo_op(26,92,148,56,info);
        if(!valor.empty()){
            rect(23,150,154,1,0xff405c87u);
            if(false){
                // Same fixed value box in both edit states. No wrapping the IP.
                if(escribiendo()) {rect(21,154,158,20,0xff405c87u);rect(22,155,156,18,0xff292929u);}
                rotulo_op(24,156,152,14,valor,0xffffc45au);
            } else parrafo_op(18,156,164,28,valor,0xffffc45au);
        } else if(false){
            rect(23,150,154,1,0xff405c87u);
            rotulo_op(18,156,164,14,valor_red(0)+"  /  "+valor_red(2),0xffffc45au);
            rotulo_op(18,170,164,14,valor_red(1),0xffffc45au);
        }
        const std::string pie=pantalla_==P::Red?
            (escribiendo()?loc({"Intro: guardar","Enter: save","Entrée : enregistrer","Enter: speichern","Invio: salva"}):(aviso_>0?(aviso_texto_.empty()?t_.guardado:aviso_texto_):
             loc({"Intro: importar ROM","Enter: import ROM","Entrée: importer ROM","Enter: ROM laden","Invio: importa ROM"}))) :
            (capturando?ctrl_prompt_l9():(aviso_>0?(aviso_texto_.empty()?t_.guardado:aviso_texto_):t_.cambios_al_jugar));if(aviso_>0)--aviso_;
        parrafo_op(10,192,180,28,pie);
        for(int i=0;i<n;++i){const auto r=caja(i,n);if(!r[2])continue;const bool sel=i==sel_;
            if(i==n-1){
                if(opt_back_.size()==48*48){blit_op(opt_back_,48,24,r[0],r[1],r[2],r[3],19,sel?24:0);auto z=zona_volver_op(r[2],r[3]);rotulo_op(r[0]+z[0],r[1]+z[1],z[2]-z[0],z[3]-z[1],t_.volver,0xffffffffu,0,true);}
                else{rect(r[0],r[1],r[2],r[3],0xff202020);rotulo_op(r[0]+3,r[1]+2,r[2]-6,r[3]-4,t_.volver,0xffffffffu,0,true);}continue;}
            if(opt_bot_.size()==192*64)blit_op(opt_bot_,192,26,r[0],r[1],192,26,0,sel?32:0);
            else {rect(r[0]+3,r[1],186,26,sel?0xfff69c10:0xffdedede);rect(r[0]+6,r[1]+4,180,18,0xff294a83);}
            const auto z=zona_op();const int lx=r[0]+z[0]+4,ly=r[1]+z[1],lw=z[2]-z[0]-8,lh=z[3]-z[1];
            if(pantalla_==P::Controles&&ctrl_binding_l9(i)){
                // Two fixed columns; action and key never push one another.
                const int namew=ctrl_kind_l9==2?94:63;rotulo_op(lx,ly,namew,lh,ops[size_t(i)],0xffffffffu,-1);
                rotulo_op(lx+namew+4,ly,lw-namew-4,lh,ctrl_value_l9(i),0xffffc45au,0);
            } else {
                std::string label=ops[size_t(i)];
                if(pantalla_==P::Controles&&ctrl_kind_l9>=0&&i==ctrl_reset_l9()&&ancho_tinta_op(juego(label))>lw)
                    label=loc({"Restablecer","Reset controls","Réinitialiser","Zurücksetzen","Ripristina"});
                rotulo_op(lx,ly,lw,lh,label,(pantalla_==P::Red&&((rom_ie2_l13&&!base_rom_l6)||(i>0&&!rom_base_l13())))?0xff999999u:0xffffffffu);
            }
        }
        if(pantalla_==P::Controles&&ctrl_kind_l9>=0){rect(208,184,48,18,0xff294a83);rect(260,184,48,18,0xff294a83);rotulo_op(208,184,48,18,"<");rotulo_op(260,184,48,18,">");rotulo_op(208,204,100,16,std::to_string(ctrl_pag_+1)+" / "+std::to_string(ctrl_max_l9()+1),0xff16385au);}
    }
    // L12: album art from SMBinder1/2. Independent of title and communication menus.
    std::vector<uint32_t> album_bg_,album_card_,album_header_;
    bool mod_confirm_=false;
    bool mods_album() const {return pantalla_==P::Mods||pantalla_==P::ModInfo;}
    std::string eliminar_mod_texto() const {return loc({"Borrar","Delete","Supprimer","Löschen","Elimina"});}
    std::string cancelar_mod_texto() const {return loc({"Cancelar","Cancel","Annuler","Abbrechen","Annulla"});}
    void cargar_album_ds(const Rom& rom,const fs::path& dir,bool desde_rom){
        if(!desde_rom){ArteTituloIE1::bmp(dir/"album_bg.bmp",256,192,album_bg_);ArteTituloIE1::bmp(dir/"album_card.bmp",256,192,album_card_);ArteTituloIE1::bmp(dir/"album_header.bmp",216,24,album_header_);}
        else for(const char* lang:{"en","sp","fr","ge","de","it",""}){
            const std::string p=std::string("/data_iz/pic2d/menu/")+(*lang?std::string(lang)+"/":"");
            std::vector<uint8_t> a,b,raw,t;
            if(!rom.archivo(p+"SMBinder1.SPF_",raw)||!ArteTituloIE1::lz10(raw,a)||!rom.archivo(p+"SMBinder2.SPF_",raw)||!ArteTituloIE1::lz10(raw,b))continue;
            auto get=[&](const std::vector<uint8_t>& src,const char* n,int w,int h,std::vector<uint32_t>& v){return ArteTituloIE1::pieza(src,n,t)&&ArteTituloIE1::dibujar_pac(t,w,h,4,v);};
            if(get(a,"CHUP_BG.PAC",256,192,album_bg_)&&get(b,"CHUP_W00.PAC",256,192,album_card_)&&get(b,"CHUP_W01.PAC",216,24,album_header_))break;
        }
        // Erase team name and page separator, retaining the orange frame.
        if(album_header_.size()==216*24)for(int y=4;y<19;++y)for(int x=5;x<211;++x)album_header_[y*216+x]=album_header_[y*216+190];
    }
    int paginas_mod() const {return std::max(1,(int(mods_.size())+4)/5);}
    void pagina_mod(int delta){desplaz_=std::clamp(desplaz_+delta,0,paginas_mod()-1);sel_=mods_.empty()?0:desplaz_*5;seguir_mod();}
    void seguir_mod(){if(sel_>=0&&sel_<int(mods_.size())){desplaz_=sel_/5;mod_sel_=sel_;}}
    std::array<int,4> caja_ficha_mod() const {return {pantalla_==P::Mods?142:4,40,256,134};}
    void boton_album(int x,int y,int w,int h,const std::string& label,bool selected){
        // Reuse original blue communication button, measured in both states.
        if(w<60){rect(x,y,w,h,0xffc3cdd7u);rect(x+2,y+2,w-4,h-4,0xff294a83u);rotulo_op(x+3,y+2,w-6,h-4,label);return;}
        // Keep the icon and outer frame at native width; only stretch the middle.
        auto sx=[&](int k){if(k<40)return k;if(k>=w-8)return 192-w+k;return 40+(k-40)*144/(w-48);};
        if(opt_bot_.size()==192*64){for(int j=0;j<h;++j)for(int k=0;k<w;++k){auto c=opt_bot_[(j*26/h+(selected?32:0))*192+sx(k)];if(c>>24)pix(x+k,y+j,c);}}
        else {rect(x,y,w,h,selected?0xffffa420u:0xffccccccu);rect(x+3,y+3,w-6,h-6,0xff294a83u);}
        auto z=zona_op();auto a=tramo_op(w,z[0],z[2],sx);auto b=tramo_op(h,z[1],z[3],[&](int j){return j*26/h;});
        rotulo_op(x+a[0]+3,y+b[0],a[1]-a[0]-6,b[1]-b[0],label);
    }
    void dibujar_ficha_album(const Mod& m,int x,int y,bool detalle){
        if(album_card_.size()==256*192)blit_op(album_card_,256,134,x,y,256,134,0,58);
        else {rect(x+2,y,252,132,0xffa2b8c4u);rect(x+6,y+4,244,124,0xff405962u);rect(x+14,y+5,68,65,0xff334850u);}
        if(album_header_.size()==216*24)blit_op(album_header_,216,24,x+8,y-25,240,24,3);
        else rect(x+8,y-25,240,24,0xff823700u);
        rotulo_op(x+15,y-21,226,16,m.carpeta);
        // Exact album portrait well. Optional private 64x64 32-bit BMP, no fabricated image.
        if(m.imagen.size()==64*64)blit_op(m.imagen,64,64,x+18,y+7,60,60);
        // Fill the original stat-line region to leave two stable rows; preserve its borders.
        rect(x+99,y+6,146,61,0xff3d555eu);
        parrafo_op(x+103,y+7,138,28,m.nombre,0xffffffffu,0,true);
        rect(x+104,y+36,136,1,0xff91b2bdu);
        rotulo_op(x+103,y+41,138,20,!m.compatible_l10?loc({"Bloqueado","Locked","Bloqué","Gesperrt","Bloccato"}):(m.activo?t_.activo_si:t_.activo_no),m.activo?0xffb9ffb1u:0xffffc4a2u);
        // Original lower description well, with fixed left margin and baseline.
        auto lines=lineas_op(m.info.empty()?t_.sin_info:m.info,230);
        const int count=3;info_max_=detalle?std::max(0,int(lines.size())-count):0;
        int start=detalle?std::clamp(info_scroll_,0,info_max_):0;
        for(int i=0;i<count&&start+i<int(lines.size());++i){auto line=lines[size_t(start+i)];
            if(!detalle&&i==count-1&&start+i+1<int(lines.size()))line=ajustar_op(line,230,true);
            linea_op(x+13,y+80+i*14,230,14,line,0xffffffffu,-1);
        }
        if(detalle&&!mod_confirm_&&info_max_>0)rotulo_op(x+8,y+137,240,15,std::to_string(start+1)+" / "+std::to_string(info_max_+1)+"   "+loc({"Arriba / Abajo","Up / Down","Haut / Bas","Oben / Unten","Su / Giù"}));
    }
    void dibujar_mods_album(){
        rect(0,0,kAncho,kAlto,0xff29294fu);blit_op(album_bg_,256,192,0,0,kAncho,kAlto);
        const int n=int(mods_.size()),i=pantalla_==P::Mods?(sel_<n?sel_:mod_sel_):mod_sel_;
        if(pantalla_==P::Mods){
            rotulo_op(8,12,128,16,t_.mods,0xffffc45au);
            for(int j=desplaz_*5;j<std::min(n,desplaz_*5+5);++j){auto r=caja(j,n+1);boton_album(r[0],r[1],r[2],r[3],mods_[size_t(j)].nombre,j==sel_);}
            if(i>=0&&i<n){auto r=caja_ficha_mod();dibujar_ficha_album(mods_[size_t(i)],r[0],r[1],false);rotulo_op(146,177,250,16,t_.ayuda_info);}
            else if(n==0)parrafo_op(150,78,238,56,t_.sin_mods);
            boton_album(8,179,38,24,"<",false);boton_album(98,179,38,24,">",false);
            rotulo_op(46,179,52,24,std::to_string(desplaz_+1)+" / "+std::to_string(paginas_mod()),0xffffffffu,0,true);
            boton_album(272,197,120,24,t_.salir,sel_==n);
            if(aviso_>0){--aviso_;rotulo_op(8,205,254,16,aviso_texto_.empty()?t_.guardado:aviso_texto_,0xffffc45au);}
        } else if(i>=0&&i<n){
            auto r=caja_ficha_mod();dibujar_ficha_album(mods_[size_t(i)],r[0],r[1],true);
            rotulo_op(268,17,126,18,mod_confirm_?eliminar_mod_texto():t_.mods,0xffffc45au);
            auto ops=opciones_actuales();for(int j=0;j<int(ops.size());++j){auto b=caja(j,int(ops.size()));boton_album(b[0],b[1],b[2],b[3],ops[size_t(j)],sel_==j);}
            if(mod_confirm_){parrafo_op(270,126,122,56,loc({"Se moverá a la papelera de mods.","Move to the mod trash.","Déplacer vers la corbeille.","In den Mod-Papierkorb.","Sposta nel cestino mod."}),0xffffc45au);}
            else rotulo_op(8,202,250,16,loc({"Izq. / Der.: elegir acción","Left / Right: choose action","Gauche / Droite : action","Links / Rechts: Aktion","Sinistra / Destra: azione"}));
            if(aviso_>0){--aviso_;rotulo_op(264,201,132,18,aviso_texto_.empty()?t_.guardado:aviso_texto_,0xffffc45au);}
        }
    }
    // Move only the selected immediate child. No recursive removal. Preserve cfg order,
    // including unknown entries. Unique recovery folder with original mods.cfg.
    bool eliminar_mod_seguro(){
        if(mod_sel_<0||mod_sel_>=int(mods_.size()))return false;
        const std::string id=mods_[size_t(mod_sel_)].carpeta;fs::path leaf(id);
        if(id.empty()||id=="."||id==".."||leaf.has_parent_path()||leaf.is_absolute())return false;
        std::error_code ec;auto src=mods_dir/leaf;auto st=fs::symlink_status(src,ec);if(ec||!fs::is_directory(st)||fs::is_symlink(st))return false;
        auto parent=fs::weakly_canonical(mods_dir,ec);if(ec)return false;auto canon=fs::weakly_canonical(src,ec);if(ec||canon.parent_path()!=parent||canon.filename()!=leaf)return false;
        auto trash=parent.parent_path()/"mods_eliminados";fs::create_directories(trash,ec);if(ec)return false;
        auto trash_real=fs::weakly_canonical(trash,ec);if(ec||trash_real!=trash)return false;
        fs::path slot;for(int k=1;k<=10000;++k){auto candidate=trash/(id+"_"+std::to_string(k));if(fs::create_directory(candidate,ec)){slot=candidate;break;}if(ec)return false;}if(slot.empty())return false;
        const auto cfg=parent/"mods.cfg",backup=slot/"mods.cfg.original",temp=slot/"mods.cfg.nuevo",dest=slot/"mod";
        bool cfg_exists=fs::exists(cfg,ec);if(ec)return false;if(cfg_exists){auto cs=fs::symlink_status(cfg,ec);if(ec||!fs::is_regular_file(cs)||fs::is_symlink(cs))return false;}
        {std::ifstream in(cfg);if(cfg_exists&&!in)return false;std::ofstream out(temp,std::ios::binary);if(!out)return false;
         std::string line;while(std::getline(in,line)){if(recortar(line)!=id)out<<line<<"\n";}if(cfg_exists&&!in.eof())return false;out.close();if(!out)return false;}
        fs::rename(src,dest,ec);if(ec)return false;
        if(cfg_exists){fs::rename(cfg,backup,ec);if(ec){std::error_code undo;fs::rename(dest,src,undo);return false;}}
        fs::rename(temp,cfg,ec);if(ec){std::error_code undo;if(cfg_exists)fs::rename(backup,cfg,undo);fs::rename(dest,src,undo);return false;}
        cargar_mods();pantalla_=P::Mods;mod_confirm_=false;sel_=std::min(mod_sel_,int(mods_.size()));desplaz_=std::clamp(sel_/5,0,paginas_mod()-1);aviso_=120;aviso_texto_=loc({"Mod retirado","Mod removed","Mod retiré","Mod entfernt","Mod rimosso"});return true;
    }

    Fuente fuente_;
    Textos t_ = textos_para("en");
    std::vector<Mod> mods_;
    std::string info_;                  // cuadro de informacion del mod (vacio = cerrado)

    void volver() {
        if(pantalla_==P::Red&&!rom_return_l13.empty()){
            auto id=rom_return_l13;rom_return_l13.clear();rom_ie2_l13=false;
            auto it=std::find_if(mods_.begin(),mods_.end(),[&](const Mod& m){return m.carpeta==id;});
            if(it!=mods_.end()){mod_sel_=int(it-mods_.begin());pantalla_=P::ModInfo;sel_=1;info_scroll_=0;return;}
            pantalla_=P::Mods;sel_=0;seguir_mod();return;
        }
        if (pantalla_ == P::ModInfo) { if(mod_confirm_){mod_confirm_=false;sel_=1;return;} pantalla_ = P::Mods; sel_ = mod_sel_; seguir_mod(); return; }   // de la ficha del mod a la lista
        const P antes = pantalla_;
        if(antes==P::Controles&&ctrl_kind_l9>=0){sel_=ctrl_kind_l9;ctrl_kind_l9=-1;ctrl_pag_=0;return;}
        if(antes==P::Ajustes || antes==P::Controles) { pantalla_=P::Opciones;sel_=op_cat_;ctrl_pag_=0;return; }
        pantalla_ = P::Principal;
        sel_ = antes == P::Red ? 1 : antes == P::Mods ? 2 : antes == P::Opciones ? 3 : 0;
        editando_ip = false;
        desplaz_ = 0;
    }
    void cargar_mods() {
        mods_.clear();
        std::vector<std::string> activos;
        {
            std::ifstream f(mods_dir / "mods.cfg");
            for (std::string l; std::getline(f, l);) { l = recortar(l); if (!l.empty() && l[0] != '#') activos.push_back(l); }
        }
        std::error_code ec;
        for (const auto& e : fs::directory_iterator(mods_dir, ec)) {
            if (!e.is_directory() || e.is_symlink()) continue;
            Mod m; m.carpeta = e.path().filename().string(); if(m.carpeta=="voces_jp"&&!jp_rom_l6)continue; m.nombre = m.carpeta;
            m.compatible_l10 = m.carpeta=="voces_jp" ? jp_rom_l6 : (m.carpeta=="fichajes_imposibles"||m.carpeta=="gerentes"||m.carpeta=="colores_afinidad"||m.carpeta=="entrenamiento_libre"||m.carpeta=="pasion_amistad_max"||m.carpeta=="truco_cuadernos_talentos"||m.carpeta=="truco_cuadernos_prueba"||m.carpeta=="mecanicas_ie2"||m.carpeta=="ojeo_instantaneo"||m.carpeta=="filtros_supertecnicas"||m.carpeta=="valor_escenas"||m.carpeta=="viaje_rapido"||m.carpeta=="descargas_locales");
            // L21: only a candidate in the UI. Python performs authoritative manifest validation.
            if(m.carpeta.size()>=5 && m.carpeta.size()<=52 && m.carpeta.compare(0,4,"ext_")==0 &&
               std::all_of(m.carpeta.begin()+4,m.carpeta.end(),[](char c){return (c>='a'&&c<='z')||(c>='0'&&c<='9')||c=='_';})){
                std::error_code e21;
                // Universal: manifest.json / mod.json (JSON) or mod.ini + files/ (NTR). mod.txt is optional;
                // the Python loader does the authoritative validation.
                for(const char* f21 : {"manifest.json","mod.json","mod.ini"}){
                    std::error_code e22;
                    auto st21=fs::symlink_status(e.path()/f21,e22);
                    if(!e22 && fs::is_regular_file(st21)){m.compatible_l10=true;break;}
                }
            }
            const auto info = leer_cfg(e.path() / "mod.txt");
            // mod.txt: nombre, descripcion y desbloqueo (en espanol) y sus versiones _en, _fr,
            // _de, _it (si falta la del idioma, la inglesa; si tampoco, la espanola)
            const bool es = idioma == "es";
            const std::string suf = idioma == "ge" ? "_de" : "_" + idioma;
            auto campo = [&](const std::string& k) {
                if (!es && info.count(k + suf)) return info.at(k + suf);
                if (!es && info.count(k + "_en")) return info.at(k + "_en");
                return info.count(k) ? info.at(k) : std::string();
            };
            if (!campo("nombre").empty()) m.nombre = campo("nombre");
            m.info = campo("descripcion");
            const std::string desb = campo("desbloqueo");
            if (!desb.empty()) m.info += (m.info.empty() ? "" : "\n\n") + std::string(es ? "Cómo se consigue: " : idioma == "fr" ? "Comment l'obtenir : "
                          : (idioma == "de" || idioma == "ge") ? "So bekommst du ihn: " : idioma == "it" ? "Come ottenerla: "
                          : "How to get it: ") + desb;
            if(m.carpeta=="mecanicas_ie2"&&!ie2_ready_l13(idioma))m.compatible_l10=false;
            m.activo = m.compatible_l10 && std::find(activos.begin(), activos.end(), m.carpeta) != activos.end();
            if(m.carpeta=="mecanicas_ie2"&&!m.compatible_l10)m.info=loc({"Importa Tormenta de Fuego base y la ROM del idioma de textos actual.","Import Firestorm base and the current text language ROM.","Importer la base et la langue actuelle.","Basis und aktuelle Sprache importieren.","Importa base e lingua attuale."})+"\n\n"+m.info;
            else if(!m.compatible_l10)m.info=loc({"Pendiente de adaptación NTR. No disponible.","NTR adaptation pending. Unavailable.","Adaptation NTR en attente.","NTR-Anpassung ausstehend.","Adattamento NTR in attesa."})+"\n\n"+m.info;
            if(m.carpeta.compare(0,4,"ext_")==0) m.info += "\n\n"+loc({"Partida independiente por combinacion de mods externos.","Separate save for each external mod configuration.","Sauvegarde distincte par combinaison de mods.","Separater Spielstand pro Mod-Kombination.","Salvataggio separato per combinazione di mod."});
            // L18: sin avisos de desarrollo ("experimental", "pendiente de prueba") en las descripciones.
            ArteTituloIE1::bmp(e.path()/"imagen.bmp",64,64,m.imagen);
            mods_.push_back(std::move(m));
        }
        if(!jp_rom_l6){Mod m;m.carpeta="voces_jp";m.nombre=loc({"Voces japonesas","Japanese voices","Voix japonaises","Japanische Stimmen","Voci giapponesi"});m.info=loc({"Bloqueado: importa la ROM japonesa desde Cargar ROM. Además de las voces originales, añade el Equipo Layton (Layton, Luke, Anthony, Don Paolo, Flora y Chelmey) al mod Fichajes imposibles.","Locked: import the Japanese ROM from Load ROM. Besides the original voices, it adds the Layton Team (Layton, Luke, Anthony, Don Paolo, Flora and Chelmey) to the Impossible signings mod.","Bloqué : importe la ROM japonaise depuis Charger ROM. En plus des voix originales, elle ajoute l'équipe Layton (Layton, Luke, Anthony, Don Paolo, Flora et Chelmey) au mod Recrues impossibles.","Gesperrt: Importiere die japanische ROM über ROM laden. Neben den Originalstimmen fügt sie das Team Layton (Layton, Luke, Anthony, Don Paolo, Flora und Chelmey) zum Mod Unmögliche Transfers hinzu.","Bloccato: importa la ROM giapponese da Carica ROM. Oltre alle voci originali, aggiunge la squadra Layton (Layton, Luke, Anthony, Don Paolo, Flora e Chelmey) al mod Ingaggi impossibili."});mods_.push_back(m);}
        std::sort(mods_.begin(), mods_.end(), [&](const Mod& a, const Mod& b) {
            const auto ia = std::find(activos.begin(), activos.end(), a.carpeta), ib = std::find(activos.begin(), activos.end(), b.carpeta);
            if (ia != ib) return ia < ib;
            return a.carpeta < b.carpeta;
        });
    }
    void guardar_mods() {
        // IE1-NTR L10: keep existing order/comments, remove disabled entries, append newly enabled.
        auto p=mods_dir/"mods.cfg", tmp=mods_dir/"mods.cfg.l10.tmp";
        std::vector<std::string> lines,seen;
        std::ifstream in(p); for(std::string l;std::getline(in,l);){
            auto id=recortar(l);auto it=std::find_if(mods_.begin(),mods_.end(),[&](const Mod& m){return m.carpeta==id;});
            if(it==mods_.end()){lines.push_back(l);continue;}
            if((it->activo&&it->compatible_l10||(!it->compatible_l10&&id=="mecanicas_ie2"))&&std::find(seen.begin(),seen.end(),id)==seen.end()){lines.push_back(id);seen.push_back(id);}
        }
        in.close();
        for(const auto& m:mods_)if(m.activo&&m.compatible_l10&&std::find(seen.begin(),seen.end(),m.carpeta)==seen.end())lines.push_back(m.carpeta);
        std::error_code ec; bool ok=false;
        if(!fs::exists(tmp,ec)&&!ec){std::ofstream f(tmp,std::ios::binary);for(auto& l:lines)f<<l<<"\n";f.close();if(f){fs::rename(tmp,p,ec);ok=!ec;}if(!ok)fs::remove(tmp,ec);}
        if(!ok){cargar_mods();aviso_=180;aviso_texto_=loc({"Error al guardar","Save failed","Échec sauvegarde","Speichern fehlgeschlagen","Salvataggio fallito"});return;}
        aviso_=90;aviso_texto_.clear();
    }
    std::vector<std::string> opciones_actuales() const {
        switch (pantalla_) {
            case P::Principal: return {loc({"Continuar","Continue","Continuer","Fortsetzen","Continua"}),titulo_rom_l6(),t_.mods,t_.opciones,t_.salir};
            case P::Partida: return {loc({"Continuar","Continue","Continuer","Fortsetzen","Continua"}),loc({"Cargar partida","Load save","Charger partie","Spielstand laden","Carica partita"}),t_.salir};
            case P::Red:
                if(rom_ie2_l13)return {loc({"Base Firestorm (BEEP)","Firestorm base (BEEP)","Base Firestorm (BEEP)","Feuersturm-Basis (BEEP)","Base Firestorm (BEEP)"}),"Español","Français","Deutsch","Italiano",t_.volver};
                return {loc({"Base europea (YEEP)","European base (YEEP)","Base européenne (YEEP)","Europäische Basis (YEEP)","Base europea (YEEP)"}),"Español","Français","Deutsch","Italiano",loc({"Japonés (solo mod)","Japanese (mod only)","Japonais (mod)","Japanisch (Mod)","Giapponese (mod)"}),t_.volver};
            case P::Mods: {
                std::vector<std::string> v;
                for (const auto& m : mods_) v.push_back((m.activo ? "[x] " : "[ ] ") + m.nombre);
                v.push_back(t_.volver);
                return v;
            }
            case P::Opciones: return {nombre_categoria(0),nombre_categoria(1),nombre_categoria(2),nombre_categoria(3),nombre_categoria(4),t_.volver};
            case P::Ajustes:
                if(op_cat_==0) return {t_.pantalla,t_.tamano,t_.disposicion,t_.escalado,loc({"Resolución 3D","3D resolution","Résolution 3D","3D-Auflösung","Risoluzione 3D"}),loc({"Filtro","Filter","Filtre","Filter","Filtro"}),t_.volver};
                if(op_cat_==1) return {loc({"Mostrar FPS","Show FPS","Afficher FPS","FPS anzeigen","Mostra FPS"}),loc({"Volumen","Volume","Volume","Lautstärke","Volume"}),loc({"Avance rápido","Fast forward","Avance rapide","Vorspulen","Avanzamento"}),loc({"Rebobinado","Rewind","Retour","Rücklauf","Riavvolgimento"}),loc({"Duración","Duration","Durée","Dauer","Durata"}),t_.volver};
                if(op_cat_==4)return {loc({"Anchura","Width","Largeur","Breite","Larghezza"}),loc({"Altura","Height","Hauteur","Höhe","Altezza"}),loc({"Separación","Gap","Espacement","Abstand","Spazio"}),loc({"Pantallas pequeñas","Small screens","Petits écrans","Kleine Bildschirme","Schermi piccoli"}),t_.volver};
                return {t_.idioma,t_.voces,t_.volver};
            case P::ModInfo:
                if (mod_sel_ >= int(mods_.size())) return {t_.volver};
                if(mod_confirm_)return {eliminar_mod_texto(),cancelar_mod_texto()};
                if(mod_rom_button_l13())return {mods_[size_t(mod_sel_)].compatible_l10?(mods_[size_t(mod_sel_)].activo?t_.desactivar:t_.activar):loc({"Bloqueado","Locked","Bloqué","Gesperrt","Bloccato"}),titulo_rom_l6(),t_.volver,eliminar_mod_texto()};
                return {mods_[size_t(mod_sel_)].compatible_l10?(mods_[size_t(mod_sel_)].activo?t_.desactivar:t_.activar):loc({"Bloqueado","Locked","Bloqué","Gesperrt","Bloccato"}),t_.volver,eliminar_mod_texto()};
            case P::Controles: {
                std::vector<std::string> v;
                if(ctrl_kind_l9<0)return {ctrl_categoria_l9(0),ctrl_categoria_l9(1),ctrl_categoria_l9(2),t_.volver};
                if(ctrl_kind_l9==2){v.push_back(loc({"Dispositivo: ","Device: ","Périphérique: ","Gerät: ","Dispositivo: "})+ctrl_device_l9());auto h=ctrl_hot_labels_l9();v.insert(v.end(),h.begin(),h.end());}
                else v=t_.botones_ds;
                v.push_back(t_.por_defecto);
                v.push_back(t_.volver);
                return v;
            }
        }
        return {};
    }
public:
    // escribir la IP (solo con "IP del otro PC" en modo edicion)
    bool escribiendo() const { return pantalla_ == P::Red && editando_ip; }
    void escribir(char c) {
        if (!escribiendo()) return;
        if (((c >= '0' && c <= '9') || c == '.') && red_ip.size() < 15) red_ip += c;
    }
    void borrar() { if (escribiendo() && !red_ip.empty()) red_ip.pop_back(); }
private:
    void cambiar(int dir) {
        if(pantalla_==P::Red)return;
        if (pantalla_ == P::Ajustes) {
            const int ajuste=ajuste_actual();
            auto ciclo = [&](std::string& v) {
                auto it = std::find(idiomas_disp.begin(), idiomas_disp.end(), v);
                const int n = int(idiomas_disp.size()), i = it == idiomas_disp.end() ? 0 : int(it - idiomas_disp.begin());
                v = idiomas_disp[size_t((i + dir + n) % n)];
            };
            switch (ajuste) {
                case 0: ciclo(idioma); refrescar_roms_l6(); break;   // el lanzador tambien cambia de idioma
                case 1: ciclo(voces); break;
                case 2: pant_completa = !pant_completa; break;
                case 3: tamano = 1+(tamano-1+dir+6)%6; break;
                case 4: layout_l8b = (layout_l8b+dir+3)%3; break;
                case 5: fill_l8c=(fill_l8c+dir+4)%4;break;
                case 6: res3d=1+(res3d-1+dir+4)%4; break;
                case 7: filtro=(filtro+dir+4)%4;break;
                case 8: mostrar_fps=!mostrar_fps;break;
                case 9: volumen=std::clamp(volumen+dir*5,0,100);break;
                case 10: velocidad=2+(velocidad-2+dir+9)%9;break;
                case 11: rebobinar=!rebobinar;break;
                case 12: segundos=std::clamp(segundos+dir*5,5,120);break;
                case 13:fill_width=std::clamp(fill_width+dir*5,25,100);break;case 14:fill_height=std::clamp(fill_height+dir*5,25,100);break;case 15:screen_gap=std::clamp(screen_gap+dir,0,10);break;case 16:hybrid_small_width=std::clamp(hybrid_small_width+dir,25,50);break;
                default: return;
            }
            guardar();
        }
    }
    Accion aceptar() {
        switch (pantalla_) {
            case P::Principal:
                if (sel_ == 0) { pantalla_ = P::Partida; sel_=0; actualizar_partida(); }
                if(sel_==1){rom_ie2_l13=false;rom_return_l13.clear();pantalla_=P::Red;sel_=0;}
                if(sel_==2){pantalla_=P::Mods;sel_=0;cargar_mods();}
                if(sel_==3){leer_opciones_l8();pantalla_=P::Opciones;sel_=0;}
                if (sel_ == 4) return Accion::Salir;
                break;
            case P::Partida:
                if(sel_==0)return Accion::Jugar;
                if(sel_==1)return Accion::ImportarSav;
                volver();break;
            case P::Red:
                if(sel_==(rom_ie2_l13?5:6)){volver();break;}
                if((rom_ie2_l13&&!base_rom_l6)||(sel_>0&&!rom_base_l13())){aviso_=150;aviso_texto_=valor_red(sel_);break;}
                rom_sel_l6=sel_+(rom_ie2_l13?10:0);return Accion::ImportarRom;
            case P::Mods:
                if (sel_ < int(mods_.size())) { mod_sel_ = sel_; pantalla_ = P::ModInfo; sel_ = 0; info_scroll_ = 0; mod_confirm_=false; aviso_=0; }   // ficha del mod
                else volver();
                break;
            case P::ModInfo:
                if(mod_confirm_){if(sel_==0){if(!eliminar_mod_seguro()){mod_confirm_=false;sel_=1;aviso_=180;aviso_texto_=loc({"No se pudo eliminar","Remove failed","Échec suppression","Entfernen fehlgeschlagen","Rimozione fallita"});}}else volver();}
                else if(sel_==0&&mod_sel_<int(mods_.size())){if(mods_[size_t(mod_sel_)].compatible_l10){mods_[size_t(mod_sel_)].activo=!mods_[size_t(mod_sel_)].activo;guardar_mods();}}
                else if(sel_==1&&mod_rom_button_l13()){if(in_game_l15){pause_notice_l15(loc({"Importa desde el lanzador","Import from launcher","Importer depuis le lanceur","Im Launcher importieren","Importa dal launcher"}));break;}rom_return_l13=mods_[size_t(mod_sel_)].carpeta;rom_ie2_l13=rom_return_l13=="mecanicas_ie2";pantalla_=P::Red;sel_=rom_ie2_l13?0:5;}
                else if(sel_==(mod_rom_button_l13()?3:2)&&mod_sel_<int(mods_.size())){
                    if(in_game_l15){pause_notice_l15(loc({"Borra desde el lanzador","Remove from launcher","Supprimer depuis le lanceur","Im Launcher entfernen","Rimuovi dal launcher"}));break;}
                    std::error_code ec; if(!fs::is_directory(mods_dir/mods_[size_t(mod_sel_)].carpeta,ec)||ec){aviso_=180;aviso_texto_=loc({"Mod no instalado","Mod not installed","Mod non installé","Mod nicht installiert","Mod non installato"});}
                    else{mod_confirm_=true;sel_=1;}
                }
                else volver();
                break;
            case P::Opciones:
                if(sel_>=5) volver();
                else {op_cat_=sel_;pantalla_=sel_==2?P::Controles:P::Ajustes;sel_=0;ctrl_pag_=0;ctrl_kind_l9=-1;desplaz_=0;}
                break;
            case P::Ajustes:
                if(ajuste_actual()>=0) cambiar(1);else volver();
                break;
            case P::Controles: {
                if(ctrl_kind_l9<0){if(sel_<3){ctrl_kind_l9=sel_;sel_=0;ctrl_pag_=0;}else volver();break;}
                if(ctrl_kind_l9==2&&sel_==0){hot_device_l9=1-hot_device_l9;break;}
                if(ctrl_binding_l9(sel_)){capturando=true;cap_idx_=sel_;}
                else if(sel_==ctrl_reset_l9()){
                    auto& v=ctrl_values_l9();auto old=v;
                    if(ctrl_kind_l9==0)v.assign(kNtrDefaultsL8.begin(),kNtrDefaultsL8.end());
                    else if(ctrl_kind_l9==1)v.assign(kPadDefaultsL9.begin(),kPadDefaultsL9.end());
                    else if(hot_device_l9)v.assign(kHotPadDefaultsL9.begin(),kHotPadDefaultsL9.end());
                    else v.assign(kHotDefaultsL9.begin(),kHotDefaultsL9.end());
                    if(!guardar_controles_l9())v=std::move(old);
                }else volver();
                break;
            }
        }
        return Accion::Nada;
    }
    // ---- dibujo ----
    void pix(int x, int y, uint32_t c) { if (x >= 0 && y >= 0 && x < kAncho && y < kAlto) px[y * kAncho + x] = c; }
    void rect(int x0, int y0, int w, int h, uint32_t c) { for (int y = y0; y < y0 + h; ++y) for (int x = x0; x < x0 + w; ++x) pix(x, y, c); }
    int ancho(const std::string& t, int esc = 1) const {
        if (!fuente_.ok()) return int(t.size()) * 6 * esc;
        int w = 0;
        for (unsigned char c : t) { const auto it = fuente_.mapa.find(c); if (it == fuente_.mapa.end()) { w += 4; continue; } int iz, av; fuente_.ancho(it->second, iz, av); w += av; }
        return w * esc;
    }
    void texto(int x, int y, const std::string& t, uint32_t c1, uint32_t c2, int esc = 1, uint32_t sombra = 0xFF101830) {
        if (!fuente_.ok()) return;
        int cx = x;
        for (unsigned char c : t) {
            const auto it = fuente_.mapa.find(c);
            if (it == fuente_.mapa.end()) { cx += 4 * esc; continue; }
            int iz, av; fuente_.ancho(it->second, iz, av);
            for (int r = 0; r < fuente_.ch; ++r)
                for (int k = 0; k < fuente_.cw; ++k) {
                    const int v = fuente_.pixel(it->second, k, r);
                    if (!v) continue;
                    uint32_t col = v == 2 ? sombra : (r < fuente_.ch / 2 ? c1 : c2);
                    for (int sy = 0; sy < esc; ++sy) for (int sx = 0; sx < esc; ++sx) pix(cx + (iz + k) * esc + sx, y + r * esc + sy, col);
                }
            cx += av * esc;
        }
    }
public:
    std::array<int, 4> caja(int i, int n) const;
};

inline std::array<int, 4> Lanzador::caja(int i, int n) const {
    if(pantalla_==P::Partida){if(i==0)return {88,24,224,128};if(i==1)return {88,154,224,32};return {272,184,48,24};}
    if(pantalla_==P::Principal && botones_ds_ok()) { const int w=ancho_principal_ds(); return {(kAncho-w)/2,84+i*28,w,26}; }
    if(opciones_verdes()) {
        if(i==n-1) return {316,197,76,24};
        if(pantalla_==P::Red||(pantalla_==P::Ajustes&&op_cat_==0))return {204,5+i*31,192,26};
        if(pantalla_==P::Controles&&ctrl_kind_l9>=0) { const int pos=i-ctrl_pag_*5;if(pos<0||pos>=5)return {0,0,0,0};return {204,20+pos*33,192,26}; }
        return {204,20+i*33,192,26};
    }
    if(pantalla_==P::Mods){if(i==n-1)return {272,197,120,24};int j=i-desplaz_*5;if(j<0||j>=5)return {0,0,0,0};return {6,35+j*28,132,26};}
    if(pantalla_==P::ModInfo)return {266,48+i*39,130,26};
    // botones centrados; en listas largas, dos columnas
    const bool lista = n > 6;
    const int w = lista ? 180 : 170, h = lista ? 14 : (n >= 5 ? 18 : 22), gap = lista ? 2 : (n >= 5 ? 5 : 6);
    if (!lista) {   // entre el subtitulo (y ~70) y el pie (16 px abajo)
        const int arriba = n >= 5 ? 72 : 90;
        const int total = n * h + (n - 1) * gap, y0 = arriba + (kAlto - arriba - 18 - total) / 2;
        return {(kAncho - w) / 2, y0 + i * (h + gap), w, h};
    }
    const int col = i < (n + 1) / 2 ? 0 : 1, fila = col ? i - (n + 1) / 2 : i;
    return {12 + col * (w + 16), 70 + fila * (h + gap), w, h};
}

inline void Lanzador::dibujar(bool logo_externo) {
    if(pantalla_==P::Partida){dibujar_partida();return;}
    if(opciones_verdes()) {dibujar_opciones_verdes();return;}
    if(mods_album()){dibujar_mods_album();return;}
    if (arte_titulo_.ok()) {
        arte_titulo_.pintar(px, pantalla_ == P::Principal, !(logo_externo && logo_separado_visible()));
    } else {
        // Fallback original si el archivo del titulo no existe o no es compatible.
        // fondo: degradado azul oscuro con franjas, como los menus del juego
        for (int y = 0; y < kAlto; ++y) {
            const int k = y * 255 / kAlto;
            const uint32_t c = 0xFF000000u | uint32_t(16 + k / 12) << 16 | uint32_t(32 + k / 7) << 8 | uint32_t(78 + k / 5);
            for (int x = 0; x < kAncho; ++x) px[y * kAncho + x] = ((x + y) / 6) % 2 ? c : c + 0x00030305;
        }
        // titulo
        const std::string tit = "INAZUMA ELEVEN";
        const int tw = ancho(tit, 2);
        rect(0, 14, kAncho, 40, 0xFF0C1A40);
        rect(0, 14, kAncho, 2, 0xFFF89838); rect(0, 52, kAncho, 2, 0xFFF89838);
        texto((kAncho - tw) / 2, 20, tit, 0xFFFFF070, 0xFFF0A020, 2, 0xFF5A2408);
    }
    std::string sub;
    if (pantalla_ == P::Mods) sub = t_.mods;
    else if (pantalla_ == P::Red) sub = t_.jugar_red;
    else if (pantalla_ == P::ModInfo && mod_sel_ < int(mods_.size())) sub = mods_[size_t(mod_sel_)].nombre;
    else if (pantalla_ == P::Opciones) sub = t_.opciones;
    else if (pantalla_ == P::Controles) sub = t_.controles;
    if (!sub.empty()) { const std::string s = juego(sub); texto((kAncho - ancho(s)) / 2, 58, s, 0xFFB4E6FF, 0xFF64B4E6); }
    // ficha del mod: su informacion y su estado, encima de los botones
    if (pantalla_ == P::ModInfo && mod_sel_ < int(mods_.size())) {
        const Mod& m = mods_[size_t(mod_sel_)];
        const int bx = 16, by = 70, bw = kAncho - 32, bh = kAlto - 70 - 52;
        rect(bx - 1, by - 1, bw + 2, bh + 2, 0xFFF89838);
        rect(bx, by, bw, bh, 0xE0101830);
        std::vector<std::string> lineas;
        std::string parrafo;
        std::istringstream todo(juego(m.info.empty() ? t_.sin_info : m.info));
        while (std::getline(todo, parrafo)) {
            std::string linea, palabra;
            std::istringstream ps(parrafo);
            while (ps >> palabra) {
                const std::string prueba = linea.empty() ? palabra : linea + " " + palabra;
                if (ancho(prueba) > bw - 22 && !linea.empty()) { lineas.push_back(linea); linea = palabra; }
                else linea = prueba;
            }
            lineas.push_back(linea);
        }
        const int alto_linea = 12, caben = (bh - 6 - 16) / alto_linea;   // la ultima fila es para el estado
        info_max_ = std::max(0, int(lineas.size()) - caben);
        info_scroll_ = std::clamp(info_scroll_, 0, info_max_);
        int y = by + 4;
        for (int i = info_scroll_; i < int(lineas.size()) && i < info_scroll_ + caben; ++i, y += alto_linea)
            texto(bx + 6, y, lineas[size_t(i)], 0xFFF8F8F8, 0xFFD0D0E0);
        // flechas si hay mas texto arriba o abajo (se mueve con arriba/abajo o la rueda)
        if (info_scroll_ > 0) texto(bx + bw - 12, by + 3, "^", 0xFFFFF070, 0xFFF0C040);
        if (info_scroll_ < info_max_) texto(bx + bw - 12, by + bh - 30, "v", 0xFFFFF070, 0xFFF0C040);
        const std::string est = juego(m.activo ? t_.activo_si : t_.activo_no);
        texto(bx + 6, by + bh - 15, est, m.activo ? 0xFF90FF90 : 0xFFFFB0A0, m.activo ? 0xFF50D050 : 0xFFE07060);
    }
    // botones
    const auto ops = opciones_actuales();
    if (pantalla_ == P::Mods && mods_.empty()) {
        const std::string s = juego(t_.sin_mods);
        texto((kAncho - ancho(s)) / 2, 80, s, 0xFFF8F8F8, 0xFFD0D0E0);
    }
    for (int i = 0; i < int(ops.size()); ++i) {
        const auto r = caja(i, int(ops.size()));
        const bool s = i == sel_;
        if(pantalla_==P::Principal && botones_ds_ok()) {dibujar_boton_ds(r,s,juego(ops[size_t(i)]),i);continue;}
        rect(r[0] - 1, r[1] - 1, r[2] + 2, r[3] + 2, s ? 0xFFFFFFFF : 0xFF5A2408);
        rect(r[0], r[1], r[2], r[3], s ? 0xFFF89838 : 0xFFD86810);
        rect(r[0], r[1], r[2], r[3] / 2, s ? 0xFFFFB050 : 0xFFE88020);
        linea_op(r[0]+3,r[1]+1,r[2]-6,r[3]-2,juego(ops[size_t(i)]),0xffffffffu,0,true,0xff5a2408u);
    }
    // pie
    std::string pie;
    if (capturando) pie = t_.pulsa_tecla;
    else if (aviso_ > 0) { --aviso_; pie = aviso_texto_.empty() ? t_.guardado : aviso_texto_; }
    else if (pantalla_ == P::Mods && !mods_.empty()) pie = t_.ayuda_info;
    else if (pantalla_ == P::Red) pie = editando_ip ? t_.escribe_ip : t_.ayuda_red;
    else if (pantalla_ != P::Principal) pie = t_.cambios_al_jugar;
    if (!pie.empty()) {
        const std::string s = juego(pie);
        rect(0, kAlto - 16, kAncho, 16, 0xC0101830);
        texto((kAncho - ancho(s)) / 2, kAlto - 14, s, 0xFFFFF070, 0xFFF0C040);
    }
    // cuadro de informacion del mod
    if (!info_.empty()) {
        const int bx = 24, by = 26, bw = kAncho - 48, bh = kAlto - 52;
        rect(bx - 2, by - 2, bw + 4, bh + 4, 0xFFF89838);
        rect(bx, by, bw, bh, 0xF0101830);
        // partir en lineas por palabras
        std::vector<std::string> lineas;
        std::string parrafo;
        std::istringstream todo(juego(info_));
        while (std::getline(todo, parrafo)) {
            std::string linea, palabra;
            std::istringstream ps(parrafo);
            while (ps >> palabra) {
                const std::string prueba = linea.empty() ? palabra : linea + " " + palabra;
                if (ancho(prueba) > bw - 16 && !linea.empty()) { lineas.push_back(linea); linea = palabra; }
                else linea = prueba;
            }
            lineas.push_back(linea);
        }
        int y = by + 8;
        for (size_t i = 0; i < lineas.size() && y < by + bh - 30; ++i, y += 14)
            texto(bx + 8, y, lineas[i], i == 0 ? 0xFFFFF070 : 0xFFF8F8F8, i == 0 ? 0xFFF0C040 : 0xFFD0D0E0);
        const std::string c = juego(t_.cerrar_info);
        texto(bx + (bw - ancho(c)) / 2, by + bh - 18, c, 0xFFB4E6FF, 0xFF64B4E6);
    }
}

}  // namespace lanz
