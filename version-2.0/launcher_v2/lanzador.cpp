// ============================================================================
//  Lanzador de Inazuma Eleven (port): Jugar / Mods / Opciones / Salir
//  Lee lanzador.ini junto al ejecutable (rutas del runner, ROM, datos...).
//  Ajustes que guarda (en la carpeta de datos):
//    lanzador.cfg   modo=performance|normal, vsync=0|1
//    controles.cfg  teclado -> botones de la DS (lo lee el juego al arrancar)
//    mods.cfg       (carpeta de mods) mods activos
// ============================================================================
#include <SDL3/SDL.h>
#include <SDL3/SDL_main.h>

#include "lanzador_ui.hpp"
#include "bienvenida.hpp"
#include "carga_sdl_l27.hpp"   // L27
#include <cstdlib>
#include <functional>
#include <array>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <commdlg.h>
#include <tlhelp32.h>
#endif

using namespace lanz;

namespace {

// IE1-NTR: launch the existing executable without V13 flags or touching V13.
struct Rutas {
    fs::path base, runner, datos, rom, idiomas, mods, pak, partida, config;
    bool arte_rom=false;
};
static fs::path base_datos_l21(const char* bp){fs::path b=bp?fs::u8path(bp):fs::current_path();return fs::is_directory(b/"data")?b/"data":b;}  // IE1-NTR L21
__attribute__((used)) static const char k_diseno_l21[]="IE1NTR_DISENO_DATA_2";
__attribute__((used)) static const char k_compilar_l24[]="IE1NTR_L24_COMPILAR";
Rutas leer_rutas() {
    Rutas r;
    const char* bp=SDL_GetBasePath();
    r.base=base_datos_l21(bp);
    auto ini=leer_cfg(r.base/"lanzador.ini");
    auto ruta=[&](const char* key,const char* def){auto it=ini.find(key);fs::path p=fs::u8path(it==ini.end()?def:it->second);return p.is_absolute()?p:r.base/p;};
    r.runner=ruta("runner","../build/cmake-rel/game/Inazuma Eleven Recomp.exe");
    r.pak=ruta("pak","../build/cmake-rel/game/ie1_eur.pak");
    r.datos=r.base/"ajustes";r.idiomas=r.datos/"idiomas";r.mods=r.datos/"mods";
    r.rom=ruta("rom","");r.config=r.base/"ie1_eur.ini";
    r.partida=r.runner.parent_path()/"saves"/"ie1_eur.sav";
    return r;
}
bool ui_es_l7(){const char* p=SDL_GetBasePath();return p && leer_cfg(base_datos_l21(p)/"ajustes"/"idiomas_l6.cfg")["textos"]=="es";}
void mensaje(SDL_Window* win,const char* msg,bool error=false) {
    if(ui_es_l7()){ static const std::map<std::string,std::string> es={
{"Close the game before importing a save.","Cierra el juego antes de importar una partida."},
{"IE1-NTR requires a raw 64 KiB (.sav) save. Nothing was changed.","IE1-NTR requiere una partida .sav de 64 KiB. No se ha cambiado nada."},
{"This is already the active save.","Esta ya es la partida activa."},
{"Could not read the save.","No se pudo leer la partida."},
{"IE3 save rejected.","Partida de IE3 rechazada."},
{"The save is empty.","La partida está vacía."},
{"Could not validate the IE1 EU save (CRC). The active save was not changed.","No se pudo validar la partida europea de IE1 (CRC). La partida activa no ha cambiado."},
{"The game is running. Import cancelled.","El juego está abierto. Importación cancelada."},
{"Could not create the saves directory.","No se pudo crear la carpeta de partidas."},
{"A temporary import already exists. Check it before continuing.","Ya existe una importación temporal. Revísala antes de continuar."},
{"Could not write the temporary file.","No se pudo escribir el archivo temporal."},
{"Could not back up the save. Cancelled.","No se pudo respaldar la partida. Operación cancelada."},
{"Could not replace the save. The previous copy was preserved.","No se pudo reemplazar la partida. Se conservó la copia anterior."},
{"Save imported. Check its contents in the game.","Partida importada. Comprueba su contenido en el juego."},
{"Python CLANG64 is missing. Run the L6 installer again.","No se encuentra Python CLANG64. Ejecuta de nuevo el instalador L7."},
{"Could not run ROM importer. See roms_l6.log.","No se pudo abrir el importador de ROM. Consulta roms_l6.log."},
{"ROM preparation failed. See roms_l6.log. Original ROM and save unchanged.","Falló la preparación de la ROM. Consulta roms_l6.log. La ROM original y la partida no se modificaron."},
{"Close the game before importing a ROM.","Cierra el juego antes de importar una ROM."},
{"Japanese ROM imported: the Japanese voices mod is unlocked (enable it in Mods) and the Layton Team joins the Impossible signings mod.","ROM japonesa importada: se desbloquea el mod de voces japonesas (actívalo en Mods) y el Equipo Layton se une al mod Fichajes imposibles."},
{"Firestorm resources imported. Open Mods to enable IE2 mechanics.","Recursos de Tormenta de Fuego importados. Activa Mecánicas IE2 en Mods."},
{"ROM imported. Select text and voice languages in Options.","ROM importada. Elige los idiomas de textos y voces en Opciones."},
{"The game executable or configuration is missing.","No se encuentra el ejecutable o la configuración del juego."},
{"Could not save settings. Check ie1_eur.ini.","No se guardaron los ajustes. Revisa ie1_eur.ini."},
{"The game is already running.","El juego ya está abierto."},
{"Could not prepare the game. See juego_l24.log.","No se pudo preparar el juego. Consulta juego_l24.log."},
{"Missing ARM9 text patch. See roms_l6.log.","Falta el parche de textos ARM9. Consulta roms_l6.log."},
{"Could not start IE1-NTR. Check the DLLs beside the game executable.","No se pudo iniciar IE1-NTR. Comprueba las DLL junto al ejecutable."},
{"The game exited with an error. Check the logs/sessoes folder.","El juego se cerró con un error. Consulta la carpeta logs/sessoes."},
{"The active save has an unexpected size. Import a valid .sav.","La partida activa tiene un tamaño incorrecto. Importa un .sav válido."}}; auto it=es.find(msg);if(it!=es.end())msg=it->second.c_str();}
    else {
        // L18: los avisos de importar ROM tambien en frances, aleman e italiano.
        const char* p=SDL_GetBasePath();const std::string lang=p?leer_cfg(base_datos_l21(p)/"ajustes"/"idiomas_l6.cfg")["textos"]:"";
        static const std::map<std::string,std::array<const char*,3>> otros={
{"Japanese ROM imported: the Japanese voices mod is unlocked (enable it in Mods) and the Layton Team joins the Impossible signings mod.",{"ROM japonaise importée : le mod des voix japonaises est débloqué (active-le dans Mods) et l'équipe Layton rejoint le mod Recrues impossibles.","Japanische ROM importiert: Der Mod mit japanischen Stimmen ist freigeschaltet (aktiviere ihn unter Mods) und das Team Layton kommt zum Mod Unmögliche Transfers.","ROM giapponese importata: il mod delle voci giapponesi è sbloccato (attivalo in Mod) e la squadra Layton si unisce al mod Ingaggi impossibili."}},
{"ROM imported. Select text and voice languages in Options.",{"ROM importée. Choisis la langue des textes et des voix dans Options.","ROM importiert. Wähle die Sprache für Texte und Stimmen unter Optionen.","ROM importata. Scegli la lingua dei testi e delle voci in Opzioni."}},
{"Firestorm resources imported. Open Mods to enable IE2 mechanics.",{"Ressources de Firestorm importées. Active Mécaniques IE2 dans Mods.","Firestorm-Ressourcen importiert. Aktiviere IE2-Mechaniken unter Mods.","Risorse di Firestorm importate. Attiva Meccaniche IE2 in Mod."}}};
        const int k=lang=="fr"?0:(lang=="de"||lang=="ge")?1:lang=="it"?2:-1;
        if(k>=0){auto it=otros.find(msg);if(it!=otros.end())msg=it->second[size_t(k)];}
    }

    SDL_ShowSimpleMessageBox(error?SDL_MESSAGEBOX_ERROR:SDL_MESSAGEBOX_INFORMATION,"Inazuma Eleven Recomp V.2.0.1",msg,win);
}
#if defined(_WIN32)
// Windows dialog: paths with accents and spaces are not converted to ANSI.
bool juego_abierto(const Rutas& r) {
    HANDLE snap=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);
    if(snap==INVALID_HANDLE_VALUE)return true;
    PROCESSENTRY32W e{};e.dwSize=sizeof e;bool found=false;
    if(!Process32FirstW(snap,&e)){CloseHandle(snap);return true;}
    // IE1-NTR L16: launcher and game share the filename, not the path.
    do {
        if(e.th32ProcessID==GetCurrentProcessId())continue;
        if(_wcsicmp(e.szExeFile,r.runner.filename().c_str())!=0 && _wcsicmp(e.szExeFile,L"ie1_eur.exe")!=0)continue;
        HANDLE proc=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,FALSE,e.th32ProcessID);
        if(!proc){found=true;break;}
        std::wstring path(32768,L'\0');DWORD len=DWORD(path.size());
        BOOL ok=QueryFullProcessImageNameW(proc,0,path.data(),&len);CloseHandle(proc);
        if(!ok){found=true;break;}path.resize(len);
        std::error_code ec;
        if(fs::equivalent(fs::path(path),r.runner,ec)){found=true;break;}
        ec.clear();
        if(fs::equivalent(fs::path(path),r.runner.parent_path()/L"ie1_eur.exe",ec)){found=true;break;}
    }while(Process32NextW(snap,&e));
    CloseHandle(snap);return found;
}
void importar(const Rutas& r,SDL_Window* win) {
    if(juego_abierto(r)){mensaje(win,"Close the game before importing a save.",true);return;}
    wchar_t nombre[32768]={};OPENFILENAMEW d{};d.lStructSize=sizeof d;
    d.lpstrFilter=L"Nintendo DS save (*.sav)\0*.sav\0\0";d.lpstrFile=nombre;d.nMaxFile=32768;
    d.Flags=OFN_FILEMUSTEXIST|OFN_PATHMUSTEXIST|OFN_NOCHANGEDIR;d.lpstrDefExt=L"sav";
    if(!GetOpenFileNameW(&d))return;
    const fs::path src(nombre);std::error_code ec;
    if(fs::file_size(src,ec)!=65536||ec){mensaje(win,"IE1-NTR requires a raw 64 KiB (.sav) save. Nothing was changed.",true);return;}
    if(fs::equivalent(src,r.partida,ec)&&!ec){mensaje(win,"This is already the active save.");return;}ec.clear();
    std::vector<uint8_t> data;if(!leer(src,data)||data.size()!=65536){mensaje(win,"Could not read the save.",true);return;}
    for(size_t o:{size_t(4),size_t(0x8004)})if(!std::memcmp(data.data()+o,"INAZUMA_ELEVEN3",15)){mensaje(win,"IE3 save rejected.",true);return;}
    if(std::all_of(data.begin(),data.end(),[](uint8_t x){return x==0xff;})||std::all_of(data.begin(),data.end(),[](uint8_t x){return x==0;})){mensaje(win,"The save is empty.",true);return;}
    if(!leer_ficha_ie1(data).ok){mensaje(win,"Could not validate the IE1 EU save (CRC). The active save was not changed.",true);return;}
    if(MessageBoxW(nullptr,ui_es_l7()?L"Partida europea de IE1 válida. Se respaldará la anterior.\n\n¿Reemplazar la partida activa?":L"Valid European IE1 save. The previous save will be backed up.\n\nReplace the active save?",ui_es_l7()?L"Cargar partida":L"Load save",MB_YESNO|MB_ICONWARNING|MB_DEFBUTTON2)!=IDYES)return;
    if(juego_abierto(r)){mensaje(win,"The game is running. Import cancelled.",true);return;}
    fs::create_directories(r.partida.parent_path(),ec);if(ec){mensaje(win,"Could not create the saves directory.",true);return;}
    auto tmp=r.partida;tmp+=L".importando";
    if(fs::exists(tmp,ec)||ec){mensaje(win,"A temporary import already exists. Check it before continuing.",true);return;}
    {std::ofstream f(tmp,std::ios::binary);f.write(reinterpret_cast<const char*>(data.data()),data.size());f.close();if(!f){fs::remove(tmp,ec);mensaje(win,"Could not write the temporary file.",true);return;}}
    if(fs::exists(r.partida,ec)){
        bool backed=false;for(int i=1;i<10000;++i){auto bak=r.partida;bak+=L".backup-"+std::to_wstring(i);ec.clear();if(fs::exists(bak,ec))continue;if(ec)break;if(fs::copy_file(r.partida,bak,fs::copy_options::none,ec)){backed=true;break;}break;}
        if(!backed){fs::remove(tmp,ec);mensaje(win,"Could not back up the save. Cancelled.",true);return;}
    }
    if(!MoveFileExW(tmp.c_str(),r.partida.c_str(),MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH)){fs::remove(tmp,ec);mensaje(win,"Could not replace the save. The previous copy was preserved.",true);return;}
    mensaje(win,"Save imported. Check its contents in the game.");
}
// IE1-NTR L14: observable startup without running other launcher actions while busy.
struct TituloL14 {
    SDL_Window* win; std::string old;
    explicit TituloL14(SDL_Window* w):win(w){if(w){const char* t=SDL_GetWindowTitle(w);if(t)old=t;}}
    ~TituloL14(){if(win)SDL_SetWindowTitle(win,old.c_str());}
    void update(const std::string&,Uint64){}   // L28: el titulo de la ventana no cambia durante la carga
};
static void espera_eventos_l14(){SDL_Event ev;while(SDL_PollEvent(&ev)){} } // discard actions during preparation
static void log_arranque_l14(const Rutas& r,const std::string& text){std::ofstream f(r.base/"arranque_L14.log",std::ios::app);f<<text<<std::endl;}
static BOOL CALLBACK ventana_juego_l14(HWND w,LPARAM param){auto* data=reinterpret_cast<std::pair<DWORD,bool>*>(param);DWORD pid=0;GetWindowThreadProcessId(w,&pid);if(pid==data->first&&IsWindowVisible(w)&&!GetWindow(w,GW_OWNER)){data->second=true;return FALSE;}return TRUE;}
// IE1-NTR L24: avance de la compilacion del juego (ultima linea DESCARGA/PASO/PROGRESO de juego_l24.log).
static std::string progreso_l24(const fs::path& log){
    std::ifstream f(log,std::ios::binary);if(!f)return {};f.seekg(0,std::ios::end);const long long n=(long long)f.tellg();if(n<=0)return {};
    const long long s=n>4096?n-4096:0;f.seekg(s);std::string t(size_t(n-s),'\0');f.read(t.data(),std::streamsize(t.size()));t.resize(size_t(f.gcount()));
    std::string last;size_t p=0;
    while(p<t.size()){size_t e=t.find('\n',p);if(e==std::string::npos)break;std::string l=t.substr(p,e-p);if(!l.empty()&&l.back()=='\r')l.pop_back();
        if(l.rfind("PASO ",0)==0||l.rfind("PROGRESO ",0)==0||l.rfind("DESCARGA ",0)==0)last=l;p=e+1;}
    if(last.empty())return {};
    std::string num=last.substr(last.find(' ')+1);num=num.substr(0,num.find(' '));const bool es=ui_es_l7();
    if(last.rfind("PROGRESO",0)==0)return std::string(es?"Compilando el juego ":"Compiling the game ")+num;
    if(last.rfind("DESCARGA",0)==0)return std::string(es?"Descargando el compilador ":"Downloading the compiler ")+num+" MB";
    return std::string(es?"Preparando el juego, paso ":"Preparing the game, step ")+num;
}
// IE1-NTR L27: progreso en pantalla del paso que corre (registro propio de cada accion).
static bienv::EstadoCarga estado_accion_l27(const std::wstring& action,const fs::path& log){
    const bool es=ui_es_l7();
    if(action==L"build")return l27::estado_compilar(l27::cola(log),es);
    if(action==L"prepare"||action==L"init")return l27::estado_texto(es?"Preparando ROM y mods":"Preparing ROM and mods",es?"Comprobando tus archivos…":"Checking your files…");
    return l27::estado_texto(es?"Importando la ROM":"Importing the ROM",es?"Comprobando y preparando tu ROM…":"Checking and preparing your ROM…");
}
// IE1-NTR L6: run the local ROM preparer without shell interpolation.
// IE1-NTR L17: 0 bien, 1 falta Python, 2 no se pudo abrir, 3 fallo (ver registro), 4 no se pudo escribir el registro.
int rom_helper_l17(const Rutas& r,SDL_Window* win,const std::wstring& action,const std::wstring& lang,const fs::path& source,const std::function<void()>& tick) {
    auto c=leer_cfg(r.base/"python.cfg");auto python=fs::u8path(c["python"]);
    if(python.is_relative())python=(r.base/python).lexically_normal();   // IE1-NTR L21
    if(!fs::is_regular_file(python))return 1;
    auto quote=[](const std::wstring& x){return L"\""+x+L"\"";};
    std::wstring cmd=quote(python.wstring())+L" -u "+quote((r.base/"import_roms.py").wstring())+L" "+action+L" --launcher "+quote(r.base.lexically_normal().wstring())+L" --pak "+quote(r.pak.lexically_normal().wstring())+L" --lang "+lang;
    if(!source.empty())cmd+=L" --source "+quote(source.wstring());
    // The base path can end in a separator: Windows quotes need the final separator removed.
    auto at=cmd.find(L" --pak ");if(at!=std::wstring::npos&&at>=2&&cmd[at-2]==L'\\')cmd.erase(at-2,1);
    SECURITY_ATTRIBUTES sa{sizeof(sa),nullptr,TRUE};auto log=r.base/(action==L"init"?"roms_l6_init.log":action==L"prepare"?"roms_l6.log":action==L"build"?"juego_l24.log":"roms_l6_import.log");
    HANDLE h=CreateFileW(log.c_str(),GENERIC_WRITE,FILE_SHARE_READ,&sa,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(h==INVALID_HANDLE_VALUE)return 4;
    HANDLE input=CreateFileW(L"NUL",GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,&sa,OPEN_EXISTING,0,nullptr);
    STARTUPINFOW si{};si.cb=sizeof(si);si.dwFlags=STARTF_USESTDHANDLES;si.hStdOutput=h;si.hStdError=h;si.hStdInput=input;PROCESS_INFORMATION pi{};
    BOOL ok=CreateProcessW(python.c_str(),cmd.data(),nullptr,nullptr,TRUE,CREATE_NO_WINDOW,nullptr,r.base.c_str(),&si,&pi);CloseHandle(h);if(input!=INVALID_HANDLE_VALUE)CloseHandle(input);
    if(!ok)return 2;
    TituloL14 title(win);const auto begin=SDL_GetTicks();DWORD code=1;DWORD wait=WAIT_TIMEOUT;
    const std::string phase=ui_es_l7()?"Preparando ROM y mods; registro: roms_l6.log":"Preparing ROM and mods; log: roms_l6.log";
    l27::Pantalla pant_l27(tick?nullptr:win,ui_es_l7());   // L27: pantalla de carga con barra (si hay ventana)
    while((wait=WaitForSingleObject(pi.hProcess,(tick||pant_l27.ok)?33:100))==WAIT_TIMEOUT){const std::string ph24=action==L"build"?progreso_l24(log):std::string();title.update(ph24.empty()?phase:ph24,begin);if(tick)tick();else{if(pant_l27.ok)pant_l27.mostrar(estado_accion_l27(action,log),(SDL_GetTicks()-begin)/1000.0);espera_eventos_l14();}}
    if(wait==WAIT_OBJECT_0)GetExitCodeProcess(pi.hProcess,&code);
    CloseHandle(pi.hThread);CloseHandle(pi.hProcess);
    return code?3:0;
}
bool rom_helper(const Rutas& r,SDL_Window* win,const std::wstring& action,const std::wstring& lang=L"en",const fs::path& source={}) {
    switch(rom_helper_l17(r,win,action,lang,source,{})){
        case 0: return true;
        case 1: mensaje(win,"Python CLANG64 is missing. Run the L6 installer again.",true);return false;
        case 2: mensaje(win,"Could not run ROM importer. See roms_l6.log.",true);return false;
        case 4: mensaje(win,"Cannot write roms_l6.log / No se puede escribir roms_l6.log.",true);return false;
        default:
            if(action==L"build")mensaje(win,"Could not prepare the game. See juego_l24.log.",true);
            else if(action==L"prepare")mensaje(win,"ROM preparation failed. See roms_l6.log. Original ROM and save unchanged.",true);
            else mensaje(win,"ROM import/init failed. See roms_l6_import.log or roms_l6_init.log / Falló importación o inicio.",true);
            return false;
    }
}
void importar_rom(const Rutas& r,SDL_Window* win,int index){
    if(juego_abierto(r)){mensaje(win,"Close the game before importing a ROM.",true);return;}
    static const wchar_t* codes[]={L"en",L"es",L"fr",L"de",L"it",L"jp"};const bool ie2=index>=10; if(ie2)index-=10; if(index<0||index>(ie2?4:5))return;
    wchar_t nombre[32768]={};OPENFILENAMEW d{};d.lStructSize=sizeof d;d.lpstrFilter=L"Nintendo DS ROM (*.nds)\0*.nds\0\0";d.lpstrFile=nombre;d.nMaxFile=32768;d.Flags=OFN_FILEMUSTEXIST|OFN_PATHMUSTEXIST|OFN_NOCHANGEDIR;d.lpstrDefExt=L"nds";
    if(!GetOpenFileNameW(&d))return;
    if(rom_helper(r,win,ie2?L"import-ie2":L"import",codes[index],fs::path(nombre)))mensaje(win,ie2?"Firestorm resources imported. Open Mods to enable IE2 mechanics.":(index==5?"Japanese ROM imported: the Japanese voices mod is unlocked (enable it in Mods) and the Layton Team joins the Impossible signings mod.":"ROM imported. Select text and voice languages in Options."));
}

// IE1-NTR L27: actualizaciones automaticas. updater.py (Python del paquete) consulta GitHub, descarga y aplica.
static std::wstring sin_barra_l27(fs::path p){std::wstring s=p.lexically_normal().wstring();while(s.size()>3&&(s.back()==L'\\'||s.back()==L'/'))s.pop_back();return s;}
// 0 bien, 1 falta Python, 2 no se pudo abrir, 3 fallo. est recibe la ruta del registro de este paso.
static int py_l27(const Rutas& r,SDL_Window* win,const std::wstring& args,const char* logname,const std::function<bienv::EstadoCarga(const fs::path&)>& est){
    auto c=leer_cfg(r.base/"python.cfg");auto python=fs::u8path(c["python"]);if(python.is_relative())python=(r.base/python).lexically_normal();
    if(!fs::is_regular_file(python))return 1;
    auto q=[](const std::wstring& x){return L"\""+x+L"\"";};
    std::wstring cmd=q(python.wstring())+L" -I -u "+q((r.base/"updater.py").wstring())+L" "+args+L" --launcher "+q(sin_barra_l27(r.base));
    SECURITY_ATTRIBUTES sa{sizeof(sa),nullptr,TRUE};const auto log=r.base/logname;
    HANDLE h=CreateFileW(log.c_str(),GENERIC_WRITE,FILE_SHARE_READ,&sa,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);if(h==INVALID_HANDLE_VALUE)return 2;
    HANDLE in=CreateFileW(L"NUL",GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,&sa,OPEN_EXISTING,0,nullptr);
    STARTUPINFOW si{};si.cb=sizeof(si);si.dwFlags=STARTF_USESTDHANDLES;si.hStdOutput=h;si.hStdError=h;si.hStdInput=in;PROCESS_INFORMATION pi{};
    BOOL ok=CreateProcessW(python.c_str(),cmd.data(),nullptr,nullptr,TRUE,CREATE_NO_WINDOW,nullptr,r.base.c_str(),&si,&pi);CloseHandle(h);if(in!=INVALID_HANDLE_VALUE)CloseHandle(in);
    if(!ok)return 2;
    l27::Pantalla pant(win,ui_es_l7());const auto t0=SDL_GetTicks();DWORD code=1,wait;
    while((wait=WaitForSingleObject(pi.hProcess,33))==WAIT_TIMEOUT){if(pant.ok)pant.mostrar(est(log),(SDL_GetTicks()-t0)/1000.0);espera_eventos_l14();}
    if(wait==WAIT_OBJECT_0)GetExitCodeProcess(pi.hProcess,&code);
    CloseHandle(pi.hThread);CloseHandle(pi.hProcess);return code?3:0;
}
static std::string texto_l27(const fs::path& p){std::ifstream f(p,std::ios::binary);return std::string((std::istreambuf_iterator<char>(f)),std::istreambuf_iterator<char>());}
// Valor simple de una clave de actualizacion.json: "k": "texto" o "k": 123 (suficiente para el JSON que escribe updater.py).
static std::string json_l27(const std::string& t,const char* k){
    auto p=t.find(std::string("\"")+k+"\"");if(p==std::string::npos)return {};p=t.find(':',p);if(p==std::string::npos)return {};++p;
    while(p<t.size()&&t[p]==' ')++p;std::string v;
    if(p<t.size()&&t[p]=='"'){for(++p;p<t.size()&&t[p]!='"';++p){if(t[p]=='\\'&&p+1<t.size()){++p;if(t[p]=='n')v+='\n';else if(t[p]=='u')p+=4;else v+=t[p];}else v+=t[p];}}
    else while(p<t.size()&&t[p]!=','&&t[p]!='\n'&&t[p]!='}')v+=t[p++];
    return v;
}
// true = el lanzador debe cerrarse: updater.py aplicar copia la version nueva y lo vuelve a abrir.
bool actualizar_l27(const Rutas& r,SDL_Window* win){
    std::error_code ec;const bool es=ui_es_l7();
    if(leer_cfg(r.datos/"actualizaciones.cfg")["auto"]=="0")return false;
    if(!fs::is_regular_file(r.base/"version.txt",ec)||!fs::is_regular_file(r.base/"updater.py",ec)||juego_abierto(r))return false;
    const auto est_json=r.datos/"actualizacion.json";const long long ahora=(long long)std::time(nullptr);
    std::string js=texto_l27(est_json);
    if(js.empty()||ahora-std::atoll(json_l27(js,"comprobado").c_str())>6*3600){
        const int c=py_l27(r,win,L"comprobar","actualizar_l27_paso.log",[&](const fs::path&){return l27::estado_texto(es?"Buscando actualizaciones":"Checking for updates",es?"Conectando con GitHub…":"Connecting to GitHub…");});
        if(c!=0)return false;
        js=texto_l27(est_json);
    }
    if(json_l27(js,"estado")!="nueva")return false;
    const std::string nueva=json_l27(js,"ultima"),actual=json_l27(js,"actual");
    {auto p=leer_cfg(r.datos/"actualizacion_pospuesta.cfg");if(p["version"]==nueva&&ahora-std::atoll(p["hasta"].c_str())<0)return false;}
    std::string notas=json_l27(js,"notas");if(notas.size()>500){notas.resize(500);notas+="…";}
    const std::string msg=(es?"Hay una versión nueva: ":"A new version is available: ")+nueva+(es?" (tienes la ":" (you have ")+actual+(es?").\n\n":").\n\n")+(notas.empty()?"":notas+"\n\n")+
        (es?"¿Descargarla e instalarla ahora? Tus partidas, ajustes, ROM importada y mods activados se conservan.":"Download and install it now? Your saves, settings, imported ROM and enabled mods are kept.");
    SDL_MessageBoxButtonData bt[2]={{SDL_MESSAGEBOX_BUTTON_RETURNKEY_DEFAULT,1,es?"Actualizar ahora":"Update now"},{SDL_MESSAGEBOX_BUTTON_ESCAPEKEY_DEFAULT,0,es?"Más tarde":"Later"}};
    SDL_MessageBoxData md{};md.flags=SDL_MESSAGEBOX_INFORMATION;md.window=win;md.title="Inazuma Eleven Recomp V.2.0.1";md.message=msg.c_str();md.numbuttons=2;md.buttons=bt;
    int eleg=0;if(!SDL_ShowMessageBox(&md,&eleg)||eleg!=1){
        std::ofstream(r.datos/"actualizacion_pospuesta.cfg")<<"version="<<nueva<<"\nhasta="<<(ahora+24*3600)<<"\n";return false;}
    const int c=py_l27(r,win,L"descargar","actualizar_l27_paso.log",[&](const fs::path& log){return l27::estado_actualizar(l27::cola(log),es);});
    if(c!=0){SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR,"Inazuma Eleven Recomp V.2.0.1",es?"No se pudo descargar la actualización. Sigues con la versión actual. Detalles en actualizar_l27.log.":"The update could not be downloaded. You keep the current version. Details in actualizar_l27.log.",win);return false;}
    SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_INFORMATION,"Inazuma Eleven Recomp V.2.0.1",es?"Actualización descargada. El lanzador se cerrará un momento para instalarla y se volverá a abrir solo. Si el juego cambió, se recompilará la próxima vez que pulses Jugar.":"Update downloaded. The launcher will close for a moment to install it and reopen by itself. If the game changed, it will be recompiled the next time you press Play.",win);
    auto c2=leer_cfg(r.base/"python.cfg");auto python=fs::u8path(c2["python"]);if(python.is_relative())python=(r.base/python).lexically_normal();
    wchar_t exe[32768]={};GetModuleFileNameW(nullptr,exe,32768);
    auto q=[](const std::wstring& x){return L"\""+x+L"\"";};
    std::wstring cmd=q(python.wstring())+L" -I -u "+q((r.base/"updater.py").wstring())+L" aplicar --launcher "+q(sin_barra_l27(r.base))+L" --pid "+std::to_wstring(GetCurrentProcessId())+L" --relanzar "+q(exe);
    STARTUPINFOW si{};si.cb=sizeof(si);PROCESS_INFORMATION pi{};
    if(!CreateProcessW(python.c_str(),cmd.data(),nullptr,nullptr,FALSE,CREATE_NO_WINDOW|DETACHED_PROCESS,nullptr,r.base.c_str(),&si,&pi)){
        SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR,"Inazuma Eleven Recomp V.2.0.1",es?"No se pudo iniciar la instalación. La actualización quedó descargada; vuelve a abrir el lanzador.":"The installation could not be started. The update is downloaded; open the launcher again.",win);return false;}
    CloseHandle(pi.hThread);CloseHandle(pi.hProcess);return true;
}
int jugar(const Rutas& r,SDL_Window* win) {
    std::error_code ec;
    const bool sdk_l24=fs::is_regular_file(r.base/"sdk"/"sdk.json",ec);   // IE1-NTR L24: el juego se compila en este PC
    if((!fs::is_regular_file(r.runner,ec)&&!sdk_l24)||!fs::is_regular_file(r.config,ec)){mensaje(win,"The game executable or configuration is missing.",true);return -1;}
    if(juego_abierto(r)){mensaje(win,"The game is already running.",true);return -1;}
    if(sdk_l24&&!rom_helper(r,win,L"build")){log_arranque_l14(r,"build failed; see juego_l24.log");return -1;}
    {std::ofstream reset(r.base/"arranque_L14.log");reset<<"prepare start"<<std::endl;}
    if(!rom_helper(r,win,L"prepare")){log_arranque_l14(r,"prepare failed; see roms_l6.log");return -1;}
    log_arranque_l14(r,"prepare OK");
    auto active=leer_cfg(r.datos/"roms_l6_launch.cfg");
    fs::path launchpak=r.pak;
    if(active["active"]=="composed")launchpak=r.datos/"roms_l6"/"ie1_eur_idiomas.pak";
    else if(active["active"]=="imported")launchpak=r.datos/"roms_l6"/"ie1_eur.pak";
    else if(active["active"]!="existing"){log_arranque_l14(r,"invalid launch state");mensaje(win,"Invalid ROM preparation state / Estado de ROM inválido. roms_l6.log",true);return -1;}
    if(!fs::is_regular_file(launchpak,ec)){log_arranque_l14(r,"launch PAK missing");mensaje(win,"Prepared PAK missing / Falta PAK preparado. roms_l6.log",true);return -1;}
    log_arranque_l14(r,"PAK: "+launchpak.u8string());
    const auto profile=active["profile"];
    if(!profile.empty() && (profile.size()!=64 || !std::all_of(profile.begin(),profile.end(),[](char c){return (c>='0'&&c<='9')||(c>='a'&&c<='f');}))){mensaje(win,"Invalid external save profile",true);return -1;}
    if(!profile.empty()){
        auto dir=r.runner.parent_path()/"saves"/"mods_universales"/profile;
        if(!fs::is_regular_file(dir/"profile.json",ec)){mensaje(win,"Missing external save profile",true);return -1;}
        log_arranque_l14(r,"Universal mod save profile: "+profile);
        mensaje(win,ui_es_l7()?"Los mods externos usan una partida independiente. Tu partida principal no se modifica. Al quitar los mods volveras a ella.":"External mods use a separate save. Your main save is unchanged. Disable the external mods to return to it.");
    }
    if(profile.empty()&&!active["aviso"].empty())mensaje(win,active["aviso"].c_str());
    // V13 resources are always mapped onto /en/. Keep console language English so those slots are used.
    DWORD nl=GetEnvironmentVariableW(L"IE1_IDIOMA",nullptr,0);std::wstring oldlang(nl,L'\0');if(nl){DWORD k=GetEnvironmentVariableW(L"IE1_IDIOMA",oldlang.data(),nl);oldlang.resize(k<nl?k:0);}
    // NTR_CONFIG is supported by host.cpp. Preserve the child's inherited environment otherwise.
    DWORD n=GetEnvironmentVariableW(L"NTR_CONFIG",nullptr,0);std::wstring old(n,L'\0');if(n){DWORD k=GetEnvironmentVariableW(L"NTR_CONFIG",old.data(),n);old.resize(k<n?k:0);}
    if(!SetEnvironmentVariableW(L"NTR_CONFIG",r.config.c_str()))return -1;
    SetEnvironmentVariableW(L"IE1_IDIOMA",L"1");
    // IE1-NTR L7: environment only for this child; preserve independent text and voice choices.
    DWORD np=GetEnvironmentVariableW(L"IE1_TEXT_PATCH_L7",nullptr,0);
    std::wstring oldpatch(np,L'\0');if(np){DWORD k=GetEnvironmentVariableW(L"IE1_TEXT_PATCH_L7",oldpatch.data(),np);oldpatch.resize(k<np?k:0);}
    auto text_patch=r.datos/"arm9_l7"/"activo.bin";
    const bool translated=active["textos"]!="en";
    if(translated&&!fs::is_regular_file(text_patch)){
        SetEnvironmentVariableW(L"NTR_CONFIG",n?old.c_str():nullptr);SetEnvironmentVariableW(L"IE1_IDIOMA",nl?oldlang.c_str():nullptr);
        mensaje(win,"Missing ARM9 text patch. See roms_l6.log.",true);return -1;
    }
    SetEnvironmentVariableW(L"IE1_TEXT_PATCH_L7",translated?text_patch.c_str():nullptr);
    DWORD nu=GetEnvironmentVariableW(L"IE1_UI_LANG_L7",nullptr,0);std::wstring oldui(nu,L'\0');if(nu){DWORD k=GetEnvironmentVariableW(L"IE1_UI_LANG_L7",oldui.data(),nu);oldui.resize(k<nu?k:0);}
    SetEnvironmentVariableW(L"IE1_UI_LANG_L7",active["textos"]=="es"?L"es":L"en");

    // IE1-NTR L11: the original mod DLL consumes the validated per-launch snapshot.
    struct EnvL11 { const wchar_t* key; std::wstring old; bool had; bool ok;
        EnvL11(const wchar_t* k,const wchar_t* v):key(k),had(false),ok(false){DWORD z=GetEnvironmentVariableW(k,nullptr,0);if(z){old.resize(z);DWORD n=GetEnvironmentVariableW(k,old.data(),z);old.resize(n<z?n:0);had=true;}ok=SetEnvironmentVariableW(k,v)!=0 || (!v && GetLastError()==ERROR_ENVVAR_NOT_FOUND);}
        ~EnvL11(){SetEnvironmentVariableW(key,had?old.c_str():nullptr);} };
    auto mods_path=r.datos/"mods";auto mods_cfg=r.datos/"mods_l11_activos.cfg";
    auto lang_l11=std::wstring(active["textos"].begin(),active["textos"].end());
    EnvL11 modsdir(L"IE1_MODS_DIR",mods_path.c_str()), modscfg(L"IE1_MODS_CFG_L11",mods_cfg.c_str()),modslang(L"IE1_TEXTOS",lang_l11.c_str());
    EnvL11 oldcheat(L"IE1_MODS_L10_RAM",L"0"), restart_l15(L"IE1_L15_LAUNCHER",L"1");
    const auto profsave=std::wstring(L"saves/mods_universales/")+std::wstring(profile.begin(),profile.end())+L"/ie1_eur.sav";
    EnvL11 saveprofile(L"NTR_SAVE",profile.empty()?nullptr:profsave.c_str()), stateprofile(L"IE1_MOD_PROFILE",profile.empty()?nullptr:profsave.c_str());
    bool modsenv=modsdir.ok&&modscfg.ok&&modslang.ok&&oldcheat.ok&&restart_l15.ok&&saveprofile.ok&&stateprofile.ok;
    std::wstring cmd=L"\""+r.runner.wstring()+L"\" \""+launchpak.wstring()+L"\"";
    SECURITY_ATTRIBUTES sa{sizeof(sa),nullptr,TRUE};
    HANDLE out=CreateFileW((r.base/"juego_L14.log").c_str(),GENERIC_WRITE,FILE_SHARE_READ,&sa,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
    HANDLE in=CreateFileW(L"NUL",GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,&sa,OPEN_EXISTING,0,nullptr);
    STARTUPINFOW si{};si.cb=sizeof si;PROCESS_INFORMATION pi{};
    if(out!=INVALID_HANDLE_VALUE&&in!=INVALID_HANDLE_VALUE){si.dwFlags=STARTF_USESTDHANDLES;si.hStdOutput=out;si.hStdError=out;si.hStdInput=in;}
    BOOL ok=modsenv&&CreateProcessW(r.runner.c_str(),cmd.data(),nullptr,nullptr,si.dwFlags!=0,CREATE_NO_WINDOW,nullptr,r.runner.parent_path().c_str(),&si,&pi);
    DWORD spawn_error=ok?0:GetLastError();if(out!=INVALID_HANDLE_VALUE)CloseHandle(out);if(in!=INVALID_HANDLE_VALUE)CloseHandle(in);
    SetEnvironmentVariableW(L"NTR_CONFIG",n?old.c_str():nullptr);
    SetEnvironmentVariableW(L"IE1_IDIOMA",nl?oldlang.c_str():nullptr);
    SetEnvironmentVariableW(L"IE1_TEXT_PATCH_L7",np?oldpatch.c_str():nullptr);
    SetEnvironmentVariableW(L"IE1_UI_LANG_L7",nu?oldui.c_str():nullptr);
    if(!ok){log_arranque_l14(r,"CreateProcess failed: "+std::to_string(spawn_error));mensaje(win,"Could not start IE1-NTR. Check the DLLs beside the game executable.",true);return -1;}
    log_arranque_l14(r,"game PID: "+std::to_string(pi.dwProcessId));
    TituloL14 title(win);const auto begin=SDL_GetTicks();bool hidden=false;DWORD wait;
    while((wait=WaitForSingleObject(pi.hProcess,100))==WAIT_TIMEOUT){
        if(!hidden){std::pair<DWORD,bool> visible{pi.dwProcessId,false};EnumWindows(ventana_juego_l14,reinterpret_cast<LPARAM>(&visible));
            if(visible.second){SDL_HideWindow(win);hidden=true;log_arranque_l14(r,"game window visible");}
            else title.update(ui_es_l7()?"Iniciando juego; registro: juego_L14.log":"Starting game; log: juego_L14.log",begin);}
        espera_eventos_l14();
    }
    DWORD code=1;if(wait==WAIT_OBJECT_0)GetExitCodeProcess(pi.hProcess,&code);CloseHandle(pi.hThread);CloseHandle(pi.hProcess);if(hidden)SDL_ShowWindow(win);SDL_RaiseWindow(win);
    log_arranque_l14(r,"game exit: "+std::to_string(code));
    if(code&&code!=75)mensaje(win,"The game exited with an error. Check the logs/sessoes folder.",true);
    return int(code);
}
#else
bool rom_helper(const Rutas&,SDL_Window*,const std::wstring&){return false;}
int rom_helper_l17(const Rutas&,SDL_Window*,const std::wstring&,const std::wstring&,const fs::path&,const std::function<void()>&){return 2;}
bool juego_abierto(const Rutas&){return false;}
bool actualizar_l27(const Rutas&,SDL_Window*){return false;}   // L27
void importar_rom(const Rutas&,SDL_Window*,int){}
void importar(const Rutas&,SDL_Window* win){mensaje(win,"Importacion disponible en Windows.",true);}
int jugar(const Rutas&,SDL_Window* win){mensaje(win,"Esta compilacion es para Windows.",true);return -1;}
#endif

// Icono de la ventana: el de la ROM (banner +0x20 dibujo 32x32 de 4 bits en tiles de
// 8x8, +0x220 paleta BGR555, color 0 transparente). L17: se lee de la ROM importada;
// el .exe lleva un icono propio (sin datos del juego).
SDL_Surface* icono_rom(const Rom& rom) {
    const uint32_t b = rom.u32(0x68);
    std::vector<uint8_t> ban;
    if (!b || !rom.leer_bytes(b, 0x240, ban) || ban.size() != 0x240) return nullptr;
    SDL_Surface* s = SDL_CreateSurface(32, 32, SDL_PIXELFORMAT_ARGB8888);
    if (!s) return nullptr;
    uint32_t pal[16];
    for (int i = 0; i < 16; ++i) {
        const uint16_t c = uint16_t(ban[0x220 + 2 * i] | ban[0x221 + 2 * i] << 8);
        pal[i] = 0xFF000000u | uint32_t((c & 31) * 255 / 31) << 16 | uint32_t((c >> 5 & 31) * 255 / 31) << 8 |
                 uint32_t((c >> 10 & 31) * 255 / 31);
    }
    bool algo = false;
    for (int t = 0; t < 16; ++t)
        for (int i = 0; i < 32; ++i) {
            const uint8_t v = ban[0x20 + t * 32 + i];
            for (int k = 0; k < 2; ++k) {
                const int c = k ? v >> 4 : v & 15;
                const int x = (t % 4) * 8 + (i % 4) * 2 + k, y = (t / 4) * 8 + i / 4;
                auto* fila = reinterpret_cast<uint32_t*>(static_cast<uint8_t*>(s->pixels) + y * s->pitch);
                fila[x] = c ? pal[c] : 0u; algo = algo || c;
            }
        }
    if (!algo) { SDL_DestroySurface(s); return nullptr; }
    return s;
}

// IE1-NTR L17: la ROM importada (o el paquete del juego en desarrollo).
bool abrir_rom_l17(const Rutas& r, Rom& rom) {
    rom = Rom{};
    std::error_code ec;
    for (const auto& p : {r.datos / "roms_l6" / "ie1_eur.pak", r.pak}) {
        if (!fs::is_regular_file(p, ec)) continue;
        Rom x;
        if (x.abrir_pak(p)) { rom = std::move(x); return true; }
    }
    return false;
}

// La primera vez (sin ROM) el lanzador siempre sale en ingles.
std::string idioma_sistema_l17(const Rutas&) { return "en"; }

// Mensaje claro a partir del registro del importador.
std::string error_importar_l17(const Rutas& r, int codigo, const std::string& idioma) {
    auto t = [&](const char* es, const char* en, const char* fr, const char* de, const char* it) {
        return std::string(idioma == "es" ? es : idioma == "fr" ? fr : idioma == "de" ? de : idioma == "it" ? it : en);
    };
    if (codigo == 1) return t("No se encuentra Python (python.cfg). Reinstala el lanzador.", "Python was not found (python.cfg). Reinstall the launcher.",
                             "Python est introuvable (python.cfg). Réinstalle le lanceur.", "Python wurde nicht gefunden (python.cfg). Installiere den Launcher neu.",
                             "Python non trovato (python.cfg). Reinstalla il launcher.");
    std::string log;
    { std::ifstream f(r.base / "roms_l6_import.log"); std::string l; while (std::getline(f, l)) if (l.rfind("ERROR:", 0) == 0) log = l; }
    if (log.find("Wrong game code") != std::string::npos)
        return t("Esa ROM no es la europea en inglés (código YEEP). La española, francesa, alemana o italiana se añaden después, desde Opciones.",
                 "That ROM is not the European English one (code YEEP). Spanish, French, German or Italian ROMs are added later, from Options.",
                 "Cette ROM n’est pas l’européenne anglaise (code YEEP). Les ROM espagnole, française, allemande ou italienne s’ajoutent ensuite, depuis Options.",
                 "Das ist nicht die europäische englische ROM (Code YEEP). Spanische, französische, deutsche oder italienische ROMs fügst du später unter Optionen hinzu.",
                 "Questa ROM non è quella europea in inglese (codice YEEP). Le ROM spagnola, francese, tedesca o italiana si aggiungono dopo, da Opzioni.");
    if (log.find("Wrong YEEP revision") != std::string::npos)
        return t("Es la ROM europea en inglés, pero de otra revisión. Hace falta la del SHA-1 d55169c0…", "It is the European English ROM, but a different revision. The one with SHA-1 d55169c0… is required.",
                 "C’est bien la ROM européenne anglaise, mais d’une autre révision. Il faut celle au SHA-1 d55169c0…", "Das ist die europäische englische ROM, aber eine andere Revision. Benötigt wird SHA-1 d55169c0…",
                 "È la ROM europea in inglese, ma di un’altra revisione. Serve quella con SHA-1 d55169c0…");
    if (log.find("ROM too large") != std::string::npos || log.find("NDS") != std::string::npos || log.find("Invalid") != std::string::npos || log.find("IE1 data") != std::string::npos)
        return t("El archivo no es una ROM válida de Inazuma Eleven.", "The file is not a valid Inazuma Eleven ROM.", "Le fichier n’est pas une ROM valide d’Inazuma Eleven.",
                 "Die Datei ist keine gültige Inazuma-Eleven-ROM.", "Il file non è una ROM valida di Inazuma Eleven.");
    return t("No se pudo cargar la ROM. Los detalles están en roms_l6_import.log, en la carpeta del lanzador.", "Could not load the ROM. Details are in roms_l6_import.log, in the launcher folder.",
             "Impossible de charger la ROM. Les détails sont dans roms_l6_import.log, dans le dossier du lanceur.", "Die ROM konnte nicht geladen werden. Details stehen in roms_l6_import.log im Launcher-Ordner.",
             "Impossibile caricare la ROM. I dettagli sono in roms_l6_import.log, nella cartella del launcher.");
}

// Pantalla de primera vez: solo "Cargar ROM". Devuelve true cuando hay ROM valida.
bool bienvenida_l17(const Rutas& r, SDL_Window* win, SDL_Renderer* ren, Rom& rom) {
    bienv::Bienvenida B; B.idioma = idioma_sistema_l17(r);
    SDL_SetRenderLogicalPresentation(ren, 0, 0, SDL_LOGICAL_PRESENTATION_DISABLED);
    SDL_Texture* tex = nullptr; int tw = 0, th = 0;
    SDL_Gamepad* mando = nullptr;
    { int n = 0; SDL_JoystickID* ids = SDL_GetGamepads(&n); for (int i = 0; ids && i < n && !mando; ++i) mando = SDL_OpenGamepad(ids[i]); SDL_free(ids); }
    auto presentar = [&]() {
        int w = 0, h = 0; SDL_GetWindowSizeInPixels(win, &w, &h);
        if (w <= 0 || h <= 0) return;
        if (!tex || w != tw || h != th) {
            if (tex) SDL_DestroyTexture(tex);
            tex = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ARGB8888, SDL_TEXTUREACCESS_STREAMING, w, h);
            tw = w; th = h; B.tamano(w, h);
        }
        if (!tex) return;
        if (B.sucio()) SDL_UpdateTexture(tex, nullptr, B.dibujar(), w * 4);
        SDL_SetRenderDrawColor(ren, 0, 0, 0, 255); SDL_RenderClear(ren);
        SDL_RenderTexture(ren, tex, nullptr, nullptr); SDL_RenderPresent(ren);
    };
    auto escala = [&]() { const float d = SDL_GetWindowPixelDensity(win); return d > 0 ? d : 1.f; };
    bool listo = false, seguir = true;
    while (seguir && !listo) {
        SDL_Event e; bienv::Accion a = bienv::Accion::Nada;
        while (SDL_PollEvent(&e)) {
            switch (e.type) {
                case SDL_EVENT_QUIT: seguir = false; break;
                case SDL_EVENT_MOUSE_MOTION: B.raton(int(e.motion.x * escala()), int(e.motion.y * escala())); break;
                case SDL_EVENT_MOUSE_BUTTON_DOWN: if (e.button.button == SDL_BUTTON_LEFT) a = B.clic(int(e.button.x * escala()), int(e.button.y * escala())); break;
                case SDL_EVENT_KEY_DOWN: {
                    const SDL_Scancode sc = e.key.scancode;
                    if (sc == SDL_SCANCODE_UP) a = B.tecla(bienv::Tecla::Arriba);
                    else if (sc == SDL_SCANCODE_DOWN || sc == SDL_SCANCODE_TAB) a = B.tecla(bienv::Tecla::Abajo);
                    else if (sc == SDL_SCANCODE_LEFT) a = B.tecla(bienv::Tecla::Izquierda);
                    else if (sc == SDL_SCANCODE_RIGHT) a = B.tecla(bienv::Tecla::Derecha);
                    else if (sc == SDL_SCANCODE_RETURN || sc == SDL_SCANCODE_KP_ENTER || sc == SDL_SCANCODE_SPACE || sc == SDL_SCANCODE_Z) a = B.tecla(bienv::Tecla::Aceptar);
                    else if (sc == SDL_SCANCODE_ESCAPE || sc == SDL_SCANCODE_X) a = B.tecla(bienv::Tecla::Atras);
                    break;
                }
                case SDL_EVENT_GAMEPAD_ADDED: if (!mando) mando = SDL_OpenGamepad(e.gdevice.which); break;
                case SDL_EVENT_GAMEPAD_BUTTON_DOWN:
                    switch (e.gbutton.button) {
                        case SDL_GAMEPAD_BUTTON_DPAD_UP: case SDL_GAMEPAD_BUTTON_DPAD_LEFT: a = B.tecla(bienv::Tecla::Arriba); break;
                        case SDL_GAMEPAD_BUTTON_DPAD_DOWN: case SDL_GAMEPAD_BUTTON_DPAD_RIGHT: a = B.tecla(bienv::Tecla::Abajo); break;
                        case SDL_GAMEPAD_BUTTON_SOUTH: case SDL_GAMEPAD_BUTTON_START: a = B.tecla(bienv::Tecla::Aceptar); break;
                        case SDL_GAMEPAD_BUTTON_EAST: a = B.tecla(bienv::Tecla::Atras); break;
                        default: break;
                    }
                    break;
                default: break;
            }
        }
        if (a == bienv::Accion::Salir) seguir = false;
        if (a == bienv::Accion::Cargar) {
#if defined(_WIN32)
            if (juego_abierto(r)) B.error(B.idioma == "es" ? "Cierra el juego antes de cargar la ROM." : "Close the game before loading the ROM.");
            else {
                wchar_t nombre[32768] = {}; OPENFILENAMEW d{}; d.lStructSize = sizeof d; d.hwndOwner = nullptr;
                d.lpstrFilter = L"Nintendo DS ROM (*.nds)\0*.nds\0\0"; d.lpstrFile = nombre; d.nMaxFile = 32768;
                d.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST | OFN_NOCHANGEDIR; d.lpstrDefExt = L"nds";
                if (GetOpenFileNameW(&d)) {
                    B.cargando(true); presentar();
                    const Uint64 t0 = SDL_GetTicks();
                    auto tick = [&]() { SDL_Event ev; while (SDL_PollEvent(&ev)) {} B.tiempo((SDL_GetTicks() - t0) / 1000.0); presentar(); };
                    const int c = rom_helper_l17(r, win, L"import", L"en", fs::path(nombre), tick);
                    if (c == 0 && abrir_rom_l17(r, rom)) listo = true;
                    else B.error(error_importar_l17(r, c == 0 ? 3 : c, B.idioma));
                }
                SDL_FlushEvents(SDL_EVENT_FIRST, SDL_EVENT_LAST);
            }
#endif
        }
        presentar();
        SDL_Delay(B.esta_cargando() ? 16 : 10);
    }
    if (mando) SDL_CloseGamepad(mando);
    if (tex) SDL_DestroyTexture(tex);
    return listo;
}

}  // namespace

int main(int argc, char** argv) {
    if (!SDL_Init(SDL_INIT_VIDEO | SDL_INIT_GAMEPAD)) return 1;
    const Rutas rutas = leer_rutas();
    bool forzar_bienvenida = false;   // L17: --primera-vez muestra la pantalla de bienvenida aunque ya haya ROM
    for (int i = 1; i < argc; ++i) if (std::string(argv[i]) == "--primera-vez") forzar_bienvenida = true;
    Rom rom;
    static Lanzador L;
    L.datos = rutas.datos;
    L.ntr_config = rutas.config;
    L.partida = rutas.partida;
    L.mods_dir = rutas.mods;
    L.idiomas_dir = rutas.idiomas;
    std::error_code ec;
    fs::create_directories(rutas.datos, ec);
    rom_helper(rutas,nullptr,L"init");

    SDL_Window* win = SDL_CreateWindow("Inazuma Eleven Recomp V.2.0.1", kAncho * 3, kAlto * 3, SDL_WINDOW_RESIZABLE);
    SDL_Renderer* ren = win ? SDL_CreateRenderer(win, nullptr) : nullptr;
    if (!ren) { SDL_Quit(); return 1; }
    SDL_SetRenderVSync(ren, 1);
    // L17: sin ROM no hay interfaz del juego; solo la pantalla de bienvenida.
    if (forzar_bienvenida || !abrir_rom_l17(rutas, rom)) {
        if (!bienvenida_l17(rutas, win, ren, rom)) { SDL_DestroyRenderer(ren); SDL_DestroyWindow(win); SDL_Quit(); return 0; }
    }
    if(actualizar_l27(rutas,win)){SDL_DestroyRenderer(ren);SDL_DestroyWindow(win);SDL_Quit();return 0;}   // L27: version nueva instalandose
    L.iniciar(rom,rutas.base/"arte_local",true);
    L.exportar_arte_l17(rutas.base/"arte_local");   // L17: para el menu de pausa del juego
    if (SDL_Surface* ico = icono_rom(rom)) { SDL_SetWindowIcon(win, ico); SDL_DestroySurface(ico); }
    SDL_SetRenderLogicalPresentation(ren, kAncho, kAlto, SDL_LOGICAL_PRESENTATION_LETTERBOX);
    SDL_Texture* tex = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ARGB8888, SDL_TEXTUREACCESS_STREAMING, kAncho, kAlto);
    if (!tex) { SDL_DestroyRenderer(ren); SDL_DestroyWindow(win); SDL_Quit(); return 1; }
    SDL_SetTextureScaleMode(tex, SDL_SCALEMODE_NEAREST);
    // Textura independiente: no reducir el logo al framebuffer 400x225.
    SDL_Texture* tex_logo = nullptr;
    if (const auto* original = L.logo_original()) {
        tex_logo = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ARGB8888, SDL_TEXTUREACCESS_STATIC, 256, 128);
        if (tex_logo && (!SDL_UpdateTexture(tex_logo, nullptr, original, 256 * 4) ||
                         !SDL_SetTextureScaleMode(tex_logo, SDL_SCALEMODE_NEAREST) ||
                         !SDL_SetTextureBlendMode(tex_logo, SDL_BLENDMODE_BLEND))) {
            SDL_DestroyTexture(tex_logo); tex_logo = nullptr;
        }
    }
    SDL_Gamepad* mando = nullptr;
    // IE1-NTR L9: arms each axis at neutral to avoid capturing a held stick/trigger.
    std::array<bool,SDL_GAMEPAD_AXIS_COUNT> axis_ready{};
    auto arm_axes=[&](){for(int i=0;i<SDL_GAMEPAD_AXIS_COUNT;++i)axis_ready[size_t(i)]=mando&&std::abs(int(SDL_GetGamepadAxis(mando,SDL_GamepadAxis(i))))<=8000;};
    auto open_pad=[&](){if(mando)return;int count=0;SDL_JoystickID* ids=SDL_GetGamepads(&count);for(int i=0;ids&&i<count&&!mando;++i)mando=SDL_OpenGamepad(ids[i]);SDL_free(ids);arm_axes();};
    open_pad();

    bool seguir = true;
    while (seguir) {
        SDL_Event e;
        while (SDL_PollEvent(&e)) {
            Accion a = Accion::Nada;
            const bool was_capturing=L.capturando;
            switch (e.type) {
                case SDL_EVENT_QUIT: seguir = false; break;
                case SDL_EVENT_GAMEPAD_ADDED: if(!mando){mando=SDL_OpenGamepad(e.gdevice.which);arm_axes();}break;
                case SDL_EVENT_GAMEPAD_REMOVED: if(mando&&SDL_GetGamepadID(mando)==e.gdevice.which){SDL_CloseGamepad(mando);mando=nullptr;open_pad();}break;
                case SDL_EVENT_GAMEPAD_AXIS_MOTION: {
                    if(!L.capturando||!L.captura_mando_l9()||!mando||e.gaxis.which!=SDL_GetGamepadID(mando))break;
                    const int ax=e.gaxis.axis,val=e.gaxis.value;if(ax<0||ax>=SDL_GAMEPAD_AXIS_COUNT)break;
                    if(std::abs(val)<=8000)axis_ready[size_t(ax)]=true;
                    else if(axis_ready[size_t(ax)]&&std::abs(val)>20000){
                        const char* name=SDL_GetGamepadStringForAxis(SDL_GamepadAxis(ax));
                        if(name&&*name)L.capturar(std::string(name)+(val<0?"-":"+"),true);
                    }break;
                }
                case SDL_EVENT_KEY_DOWN: {
                    const SDL_Scancode sc = e.key.scancode;
                    if (L.capturando) {
                        if(e.key.repeat)break;
                        if (sc == SDL_SCANCODE_ESCAPE) L.tecla(Tecla::Atras);
                        else if(sc==SDL_SCANCODE_DELETE)L.capturar("",false,true);
                        else if(!L.captura_mando_l9()&&e.key.key!=SDLK_UNKNOWN){const char* name=SDL_GetKeyName(e.key.key);if(name)L.capturar(name);}
                        break;
                    }
                    if (L.escribiendo()) {               // escribiendo la IP del otro PC
                        if (sc >= SDL_SCANCODE_1 && sc <= SDL_SCANCODE_9) L.escribir(char('1' + (sc - SDL_SCANCODE_1)));
                        else if (sc == SDL_SCANCODE_0) L.escribir('0');
                        else if (sc >= SDL_SCANCODE_KP_1 && sc <= SDL_SCANCODE_KP_9) L.escribir(char('1' + (sc - SDL_SCANCODE_KP_1)));
                        else if (sc == SDL_SCANCODE_KP_0) L.escribir('0');
                        else if (sc == SDL_SCANCODE_PERIOD || sc == SDL_SCANCODE_KP_PERIOD) L.escribir('.');
                        else if (sc == SDL_SCANCODE_BACKSPACE) L.borrar();
                        else if (sc == SDL_SCANCODE_RETURN || sc == SDL_SCANCODE_KP_ENTER || sc == SDL_SCANCODE_ESCAPE)
                            a = L.tecla(Tecla::Aceptar);
                        break;
                    }
                    if (sc == SDL_SCANCODE_UP) a = L.tecla(Tecla::Arriba);
                    else if (sc == SDL_SCANCODE_DOWN) a = L.tecla(Tecla::Abajo);
                    else if (sc == SDL_SCANCODE_LEFT) a = L.tecla(Tecla::Izquierda);
                    else if (sc == SDL_SCANCODE_RIGHT) a = L.tecla(Tecla::Derecha);
                    else if (sc == SDL_SCANCODE_RETURN || sc == SDL_SCANCODE_KP_ENTER || sc == SDL_SCANCODE_SPACE || sc == SDL_SCANCODE_Z)
                        a = L.tecla(Tecla::Aceptar);
                    else if (sc == SDL_SCANCODE_ESCAPE || sc == SDL_SCANCODE_BACKSPACE || sc == SDL_SCANCODE_X)
                        a = L.tecla(Tecla::Atras);
                    else if (sc == SDL_SCANCODE_TAB || sc == SDL_SCANCODE_I)
                        a = L.tecla(Tecla::Info);
                    break;
                }
                case SDL_EVENT_GAMEPAD_BUTTON_DOWN:
                    if(!mando||e.gbutton.which!=SDL_GetGamepadID(mando))break;
                    if (L.capturando) {
                        if(L.captura_mando_l9()){
                            const auto b=SDL_GamepadButton(e.gbutton.button);const char* name=nullptr;
                            switch(b){case SDL_GAMEPAD_BUTTON_SOUTH:name="south";break;case SDL_GAMEPAD_BUTTON_EAST:name="east";break;case SDL_GAMEPAD_BUTTON_WEST:name="west";break;case SDL_GAMEPAD_BUTTON_NORTH:name="north";break;default:name=SDL_GetGamepadStringForButton(b);break;}
                            if(name&&*name)L.capturar(name,true);
                        }break;
                    }
                    switch (e.gbutton.button) {
                        case SDL_GAMEPAD_BUTTON_DPAD_UP: a = L.tecla(Tecla::Arriba); break;
                        case SDL_GAMEPAD_BUTTON_DPAD_DOWN: a = L.tecla(Tecla::Abajo); break;
                        case SDL_GAMEPAD_BUTTON_DPAD_LEFT: a = L.tecla(Tecla::Izquierda); break;
                        case SDL_GAMEPAD_BUTTON_DPAD_RIGHT: a = L.tecla(Tecla::Derecha); break;
                        case SDL_GAMEPAD_BUTTON_SOUTH: case SDL_GAMEPAD_BUTTON_START: a = L.tecla(Tecla::Aceptar); break;
                        case SDL_GAMEPAD_BUTTON_EAST: a = L.tecla(Tecla::Atras); break;
                        case SDL_GAMEPAD_BUTTON_NORTH: case SDL_GAMEPAD_BUTTON_BACK: a = L.tecla(Tecla::Info); break;
                        default: break;
                    }
                    break;
                case SDL_EVENT_MOUSE_WHEEL:
                    L.rueda(e.wheel.y > 0 ? 1 : e.wheel.y < 0 ? -1 : 0);
                    break;
                case SDL_EVENT_MOUSE_MOTION: case SDL_EVENT_MOUSE_BUTTON_DOWN: {
                    SDL_ConvertEventToRenderCoordinates(ren, &e);
                    const int x = e.type == SDL_EVENT_MOUSE_MOTION ? int(e.motion.x) : int(e.button.x);
                    const int y = e.type == SDL_EVENT_MOUSE_MOTION ? int(e.motion.y) : int(e.button.y);
                    if (e.type == SDL_EVENT_MOUSE_MOTION) L.raton(x, y);
                    else if (e.button.button == SDL_BUTTON_LEFT) a = L.clic(x, y);
                    else if (e.button.button == SDL_BUTTON_RIGHT) a = L.clic_derecho(x, y);
                    break;
                }
                default: break;
            }
            if(!was_capturing&&L.capturando)arm_axes();
            if (a == Accion::Salir) seguir = false;
            if(a==Accion::ImportarRom){importar_rom(rutas,win,L.rom_sel_l6);if(abrir_rom_l17(rutas,rom))L.rom_l17=rom;L.refrescar_roms_l6();L.guardar();}
            if(a==Accion::ImportarSav){importar(rutas,win);L.actualizar_partida();}
            if(a==Accion::Jugar){
                if(L.partida_existe&&!L.partida_tamano)mensaje(win,"The active save has an unexpected size. Import a valid .sav.",true);
                else if(!L.opciones_ok_l8)mensaje(win,"Could not save settings. Check ie1_eur.ini.",true);
                else {int code;do{code=jugar(rutas,win);}while(code==75);}
                {auto idi=leer_cfg(rutas.datos/"idiomas_l6.cfg");if(idi.count("textos"))L.idioma=idi["textos"];if(idi.count("voces"))L.voces=idi["voces"];L.refrescar_roms_l6();}
                L.leer_opciones_l8();L.actualizar_partida();SDL_FlushEvents(SDL_EVENT_FIRST, SDL_EVENT_LAST);
            }
        }
        const bool logo_externo = tex_logo && L.logo_separado_visible();
        L.dibujar(logo_externo);
        SDL_UpdateTexture(tex, nullptr, L.px, kAncho * 4);
        SDL_SetRenderDrawColor(ren, 0, 0, 0, 255);
        SDL_RenderClear(ren);
        SDL_RenderTexture(ren, tex, nullptr, nullptr);
        if (logo_externo) {
            const auto r = L.caja_logo();
            const SDL_FRect dst{float(r[0]), float(r[1]), float(r[2]), float(r[3])};
            if (!SDL_RenderTexture(ren, tex_logo, nullptr, &dst)) {
                // Fallo de presentacion: recupera el dibujo L2 en el mismo fotograma.
                SDL_DestroyTexture(tex_logo); tex_logo = nullptr;
                L.dibujar(false);
                SDL_UpdateTexture(tex, nullptr, L.px, kAncho * 4);
                SDL_RenderClear(ren);
                SDL_RenderTexture(ren, tex, nullptr, nullptr);
            }
        }
        SDL_RenderPresent(ren);
    }
    if (mando) SDL_CloseGamepad(mando);
    if (tex_logo) SDL_DestroyTexture(tex_logo);
    SDL_DestroyTexture(tex);
    SDL_DestroyRenderer(ren);
    SDL_DestroyWindow(win);
    SDL_Quit();
    return 0;
}
