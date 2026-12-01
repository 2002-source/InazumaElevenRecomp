#pragma once
// IE1-NTR L11: real V13 DLL ABI, initialized from the already composed PAK.
// L12: original code patches are virtualized at verified sites.
#include <ntr/guest.h>
#include <ntr/ie1_patch.h>
#include <ntr/nitro.h>
#include <ntr/common.h>
#include <array>
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#endif
namespace ntr { void session_info(const std::string& key, const std::string& value); }
namespace ntr::ie1_mods_overlay {
struct Host { uint32_t version; void* ctx; uint8_t*(*datos)(void*); size_t(*tamano)(void*); int(*redimensionar)(void*,size_t); void(*log)(const char*); };
struct Mem { uint32_t version; uint32_t(*r32)(uint32_t); uint16_t(*r16)(uint32_t); uint8_t(*r8)(uint32_t); void(*w32)(uint32_t,uint32_t); void(*w16)(uint32_t,uint16_t); void(*w8)(uint32_t,uint8_t); int(*copiar)(uint32_t,uint8_t*,uint32_t); };
inline bool managed=false;
using Prepare=int(*)(const Host*,const wchar_t*);
using Frame=void(*)(const Mem*);
using Active=int(*)();
using Keys=void(*)(uint16_t);
using Touch=void(*)(int,int,int);
using Draw=int(*)(const uint32_t*,int,const uint32_t*,int,const uint32_t**,const uint32_t**);
using WatchKeys=int(*)(uint16_t);
using WatchTouch=int(*)(int,int,int);
inline Frame frame_fn=nullptr;
inline Active active_fn=nullptr, draw_needed_fn=nullptr;
inline Keys key_fn=nullptr;
inline Touch touch_fn=nullptr;
inline Draw draw_fn=nullptr;
inline WatchKeys watch_keys_fn=nullptr;
inline WatchTouch watch_touch_fn=nullptr;
inline bool keys_consumed=false,touch_consumed=false;
inline bool range(uint32_t a,uint32_t n,uint32_t b,uint32_t e){return a>=b&&uint64_t(a)+n<=e;}
inline bool read_ok(uint32_t a,uint32_t n){return range(a,n,0x02000000u,0x02400000u);}
// Training/player records, opponent name, NPC signal, passion/friendship, two inventory bytes.
// The whitelist excludes ARM9 text/code, overlay code, injected-code buffers and MMIO.
inline bool write_ok(uint32_t a,uint32_t n){
    return range(a,n,0x020e0480u,0x020e0480u+132u*0xfcu) ||
           range(a,n,0x020e8a5cu,0x020e8a7cu) ||
           range(a,n,0x020dc0fcu,0x020dc100u) ||
           range(a,n,0x020caba0u,0x020caba8u) ||
           range(a,n,0x020cab1au,0x020cab1cu) ||
           range(a,n,0x020ca8beu,0x020ca8bfu) || range(a,n,0x020ca8f2u,0x020ca8f3u) || range(a,n,0x020ca904u,0x020ca905u);
}
inline uint8_t read8(uint32_t a){return read_ok(a,1)&&g_read_pages[a>>12]?uint8_t(ie1_patch::read(a,1)):0;}
inline uint16_t read16(uint32_t a){return !(a&1)&&read_ok(a,2)&&g_read_pages[a>>12]?uint16_t(ie1_patch::read(a,2)):0;}
inline uint32_t read32(uint32_t a){return !(a&3)&&read_ok(a,4)&&g_read_pages[a>>12]?ie1_patch::read(a,4):0;}
inline void deny_write(uint32_t a){static std::array<uint32_t,64> warned{};static size_t count=0;if(count<warned.size()&&std::find(warned.begin(),warned.begin()+count,a)==warned.begin()+count){warned[count++]=a;NTR_LOG("[mods L12] blocked write %08X\n",a);}}
inline bool extra_data(uint32_t a,uint32_t n,uint32_t v){
    const uint32_t bits=ie1_patch::mask;
    if((bits&4)&&((a==0x020FA1B8u&&n==4)||(a==0x020E8ABAu&&n==2)))return true;
    if(bits&4){ // Level-up speech bubble: pointer must come from an actual player record.
        for(uint32_t j=0;j<100;++j){const uint32_t p=rd32(0x020E0480u+j*0xfcu+0xe8u);
            if(p>=0x02000000u&&p<0x023F0000u&&!(p&3)&&((a==p+0x12&&n==2&&v==40)||(a==p+0x14&&n==2&&v==0)||(a==p+0x1c&&n==1&&v==9)))return true;}
    }
    if(bits&64){
        if(a==0x020D3D20u&&n==1&&v>=1&&v<=7)return true;
        if(a>=0x0211810Bu&&a<0x023F0000u&&n==1&&v<=1&&rd32(a-0x10B)==0x02117F5Cu)return true;
        uint32_t mgr=rd32(0x020C46CCu);if(mgr>=0x02000000u&&mgr<0x023F0000u)for(uint32_t i=0;i<24;++i){uint32_t e=mgr+0x30+i*0xd4;
            if(e<0x023F0000u&&rd32(e+0x5c)==0x100u&&n==4&&(a==e+0x6c||a==e+0x70||a==e+0x74))return true;}
        if(a>=0x02180038u&&a<0x023F0000u&&n==4&&(v==0||v==0xb4000u)&&rd32(a-56)==0x00140193u&&rd32(a-52)==0x01023069u&&rd32(a-16)==0x0105305du)return true;
    }return false;
}
inline void mod_write(uint32_t a,uint32_t v,uint32_t n){
    if(!read_ok(a,n)||!g_write_pages[a>>12]||(a&(n-1))){deny_write(a);return;}
    if(ie1_patch::scratch(a,n)){ie1_patch::write(a,v,n);return;}
    if(n==4&&ie1_patch::is_site(a)){if(!ie1_patch::write_code(a,v))deny_write(a);return;}
    if(write_ok(a,n)||extra_data(a,n,v)){ie1_patch::write(a,v,n);return;}deny_write(a);
}
inline void write8(uint32_t a,uint8_t v){mod_write(a,v,1);}
inline void write16(uint32_t a,uint16_t v){mod_write(a,v,2);}
inline void write32(uint32_t a,uint32_t v){mod_write(a,v,4);}
inline int copy(uint32_t a,uint8_t* out,uint32_t n){
    if(!out||!read_ok(a,n))return 0;
    // Validate all pages before writing to caller's output.
    for(uint32_t off=0;off<n;){uint32_t p=a+off,k=std::min(n-off,0x1000u-(p&0xfffu));if(!g_read_pages[p>>12])return 0;off+=k;}
    for(uint32_t off=0;off<n;){uint32_t p=a+off,k=std::min(n-off,0x1000u-(p&0xfffu));std::memcpy(out+off,g_read_pages[p>>12]+(p&0xfffu),k);off+=k;}
    return 1;
}
inline const Mem mem{2,read32,read16,read8,write32,write16,write8,copy};
inline bool overlay_active(){return active_fn&&active_fn()!=0;}
inline uint16_t guest_keys(uint16_t raw){return overlay_active()||keys_consumed?0:raw;}
inline bool guest_touch(bool raw){return raw&&!overlay_active()&&!touch_consumed;}
inline void input(uint16_t raw,int x,int y,bool down){
    if(!frame_fn)return;
    const bool was=overlay_active();
    if(!was){
        // Retain the ABI for closed-menu input; with guarded ARM-dependent filters.
        if(watch_keys_fn&&watch_keys_fn(raw))keys_consumed=true;
        if(watch_touch_fn&&watch_touch_fn(x,y,int(down)))touch_consumed=true;
    }
    if(was||overlay_active()){
        keys_consumed=true;touch_consumed=true;
        if(key_fn)key_fn(raw);
        if(overlay_active()&&touch_fn)touch_fn(x,y,int(down));
    }
    // Even if closing consumed a button, do not leak it into the DS until released.
    if(!overlay_active()){if(!raw)keys_consumed=false;if(!down)touch_consumed=false;}
}
inline void frame(){if(frame_fn)frame_fn(&mem);}
inline constexpr int W=256,H=192;
inline std::array<uint32_t,W*H> native_top{},native_bottom{};
inline std::vector<uint32_t> hd_top,hd_bottom;
inline void native_copy(const uint32_t* p,int s,std::array<uint32_t,W*H>& out){
    if(s==1){std::memcpy(out.data(),p,sizeof(uint32_t)*out.size());return;}
    for(int y=0;y<H;y++)for(int x=0;x<W;x++)out[y*W+x]=p[(y*s)*W*s+x*s];
}
inline void draw(const uint32_t*& top,int& ts,const uint32_t*& bot,int& bs){
    if(!draw_fn||!(overlay_active()||(draw_needed_fn&&draw_needed_fn()))||!top||!bot||ts<1||ts>4||bs<1||bs>4)return;
    // Use native copies only while the overlay is open. Preserve the original HD
    // screen and its scale if the DLL returns the input pointer unchanged.
    native_copy(top,ts,native_top);native_copy(bot,bs,native_bottom);
    const uint32_t *a=native_top.data(),*b=native_bottom.data();
    if(draw_fn(a,W,b,W,&a,&b)){
        auto blend=[](const uint32_t*& src,int scale,const uint32_t* changed,const auto& native,auto& hd){
            if(!changed||changed==native.data())return;
            if(scale==1){src=changed;return;}
            hd.assign(src,src+size_t(W)*H*scale*scale);
            for(int y=0;y<H;++y)for(int x=0;x<W;++x){size_t i=y*W+x;if(changed[i]==native[i])continue;
                for(int dy=0;dy<scale;++dy)for(int dx=0;dx<scale;++dx)hd[(y*scale+dy)*W*scale+x*scale+dx]=changed[i];}
            src=hd.data();
        };
        blend(top,ts,a,native_top,hd_top);blend(bot,bs,b,native_bottom,hd_bottom);
    }
}
inline bool supported(const std::string& s){return s=="fichajes_imposibles"||s=="gerentes"||s=="colores_afinidad"||s=="entrenamiento_libre"||s=="pasion_amistad_max"||s=="truco_cuadernos_talentos"||s=="truco_cuadernos_prueba"||s=="mecanicas_ie2"||s=="ojeo_instantaneo"||s=="filtros_supertecnicas"||s=="valor_escenas"||s=="viaje_rapido"||s=="descargas_locales";}
inline bool init(const RomImage& rom){
#ifdef _WIN32
    const wchar_t* cp=_wgetenv(L"IE1_MODS_CFG_L11");if(!cp||!*cp)return true;
    managed=true;std::filesystem::path cfg(cp);
    std::ifstream f(cfg);if(!f){NTR_LOG("[mods L11] missing launch snapshot\n");return false;}
    bool any=false;uint32_t wanted=0;std::vector<std::string> seen;
    for(std::string s;std::getline(f,s);){if(!s.empty()&&s.back()=='\r')s.pop_back();if(s.empty())continue;
        if(!supported(s)||std::find(seen.begin(),seen.end(),s)!=seen.end()){NTR_LOG("[mods L11] invalid launch snapshot\n");return false;}seen.push_back(s);any=true;
        if(s=="gerentes") wanted|=1u;
        if(s=="colores_afinidad") wanted|=2u;
        if(s=="mecanicas_ie2") wanted|=4u;
        if(s=="ojeo_instantaneo") wanted|=8u;
        if(s=="filtros_supertecnicas") wanted|=16u;
        if(s=="valor_escenas") wanted|=32u;
        if(s=="viaje_rapido") wanted|=64u;
        if(s=="descargas_locales") wanted|=128u;
    }
    if(!f.eof())return false;
    if(!any)return true;
    wchar_t exe[32768];DWORD len=GetModuleFileNameW(nullptr,exe,32768);if(!len||len>=32768)return false;
    const auto dll=std::filesystem::path(exe).parent_path()/L"ie1_mods.dll";
    HMODULE h=LoadLibraryW(dll.c_str());if(!h){NTR_LOG("[mods L11] DLL load failed (%lu)\n",(unsigned long)GetLastError());return false;}
    // Process lifetime handle: all returned texture pointers and log callbacks stay valid.
    auto prep=reinterpret_cast<Prepare>(GetProcAddress(h,"ie1_mods_preparar_ntr_v1"));
    auto fr=reinterpret_cast<Frame>(GetProcAddress(h,"ie1_mods_fotograma_v1"));
    auto ac=reinterpret_cast<Active>(GetProcAddress(h,"ie1_mods_overlay_activo_v1"));
    auto nd=reinterpret_cast<Active>(GetProcAddress(h,"ie1_mods_draw_needed_l12"));
    auto ke=reinterpret_cast<Keys>(GetProcAddress(h,"ie1_mods_overlay_teclas_v1"));
    auto to=reinterpret_cast<Touch>(GetProcAddress(h,"ie1_mods_overlay_toque_v1"));
    auto dr=reinterpret_cast<Draw>(GetProcAddress(h,"ie1_mods_overlay_dibujar_v1"));
    auto wk=reinterpret_cast<WatchKeys>(GetProcAddress(h,"ie1_mods_vigilar_teclas_v1"));
    auto wt=reinterpret_cast<WatchTouch>(GetProcAddress(h,"ie1_mods_vigilar_toque_v1"));
    if(!prep||!fr||!ac||!nd||!ke||!to||!dr||!wk||!wt){NTR_LOG("[mods L11] incompatible DLL\n");FreeLibrary(h);return false;}
    if(rom.size()<0x4000||rom.size()>512ull*1024*1024){FreeLibrary(h);return false;}
    try {
        std::vector<uint8_t> image(static_cast<size_t>(rom.size()));
        // Final PAK already includes the verified data composition; copy it once,
        // before boot. Metadata mode never mutates the PAK and cannot resize it.
        rom.read(0,image.data(),uint32_t(image.size()));
        if(std::memcmp(image.data()+12,"YEEP",4)!=0){FreeLibrary(h);return false;}
        const Host host{1,&image,[](void* p)->uint8_t*{return static_cast<std::vector<uint8_t>*>(p)->data();},
            [](void* p)->size_t{return static_cast<std::vector<uint8_t>*>(p)->size();},
            [](void*,size_t)->int{return 0;},[](const char* s){NTR_LOG("%s\n",s);}};
        if(!prep(&host,cfg.c_str())){NTR_LOG("[mods L11] bootstrap failed\n");FreeLibrary(h);return false;}
    } catch(...) {FreeLibrary(h);return false;}
    ie1_patch::mask=wanted;frame_fn=fr;active_fn=ac;draw_needed_fn=nd;key_fn=ke;touch_fn=to;draw_fn=dr;watch_keys_fn=wk;watch_touch_fn=wt;
    {std::string list;for(const auto& s:seen){if(!list.empty())list+=",";list+=s;}session_info("mods",list);}
    NTR_LOG("[mods L11] V13 DLL connected (%zu active modules, guarded RAM)\n",seen.size());
#else
    (void)rom;
#endif
    return true;
}
}
