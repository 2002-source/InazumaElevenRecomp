// IE1-NTR L11: invoke the actual V13 DLL in the isolated composition helper.
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <exception>
#include <fstream>
#include <vector>
#include <windows.h>
struct Ie1ModsHost {uint32_t version;void* ctx;uint8_t*(*datos)(void*);size_t(*tamano)(void*);int(*redimensionar)(void*,size_t);void(*log)(const char*);};
int main(){
    namespace fs=std::filesystem;
    wchar_t exe[32768]; DWORD n=GetModuleFileNameW(nullptr,exe,32768);
    if(!n||n>=32768)return 2;
    auto dll=fs::path(exe).parent_path()/L"ie1_mods.dll";
    HMODULE h=LoadLibraryW(dll.c_str());if(!h){std::fprintf(stderr,"L11 DLL load error %lu\n",(unsigned long)GetLastError());return 2;}
    auto fn=reinterpret_cast<int(*)(const Ie1ModsHost*,const wchar_t*)>(GetProcAddress(h,"ie1_mods_componer_ntr_v1"));
    if(!fn)return 3;
    std::ifstream f("entrada.nds",std::ios::binary|std::ios::ate);if(!f)return 2;
    auto size=f.tellg();if(size<0x4000||size>512ll*1024*1024)return 2;
    std::vector<uint8_t> rom(static_cast<size_t>(size));f.seekg(0);if(!f.read(reinterpret_cast<char*>(rom.data()),size))return 2;f.close();
    const Ie1ModsHost host{1,&rom,
       [](void* p)->uint8_t*{return static_cast<std::vector<uint8_t>*>(p)->data();},
       [](void* p)->size_t{return static_cast<std::vector<uint8_t>*>(p)->size();},
       [](void* p,size_t need)->int{
           auto& r=*static_cast<std::vector<uint8_t>*>(p);
           constexpr size_t cap=512ull*1024*1024;
           if(need>cap){std::fprintf(stderr,"[L14B] requested %zu bytes, cap %zu\n",need,cap);return 0;}
           if(need<=r.size())return 1;
           const size_t aligned=(need+511u)&~size_t(511u);
           if(aligned>cap)return 0;
           // Grow logical size only as necessary. Reserve headroom once per growth step,
           // but never let the vector's geometric growth exceed the permitted ROM size.
           try {
               if(aligned>r.capacity()){
                   size_t wanted=r.capacity()+r.capacity()/4;
                   if(wanted<aligned)wanted=aligned;
                   if(wanted>cap)wanted=cap;
                   r.reserve(wanted);
               }
               r.resize(aligned,255);
           } catch(const std::exception& e){std::fprintf(stderr,"[L14B] allocation failed: %s\n",e.what());return 0;}
           return 1;
       },
       [](const char* s){std::fprintf(stderr,"%s\n",s);}};
    if(!fn(&host,L"mods_l10.cfg"))return 3;
    std::ofstream o("salida.nds",std::ios::binary);o.write(reinterpret_cast<const char*>(rom.data()),std::streamsize(rom.size()));o.close();return o?0:4;
}
