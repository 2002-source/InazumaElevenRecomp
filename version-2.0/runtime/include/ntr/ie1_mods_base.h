#pragma once
// IE1-NTR L10: exclusively the two verified V13 direct RAM cheats; no ARM injection.
#include <cstdlib>
#include <cstring>
#include <ntr/guest.h>
namespace ntr::ie1_mods_base {
inline unsigned flags(){const char* p=std::getenv("IE1_MODS_L10_RAM");if(!p||std::strlen(p)!=1||*p<'0'||*p>'3')return 0;return unsigned(*p-'0');}
inline void frame(){static const unsigned m=flags();if(!m)return;
    if(m&1u){wr32(0x020caba0u,999999u);wr32(0x020caba4u,999999u);}
    if(m&2u)wr16(0x020cab1au,0x6363u);
}
}
