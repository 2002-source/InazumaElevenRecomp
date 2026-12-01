#pragma once
// IE1-NTR L8B: original IE3 hybrid geometry plus the two L8 layouts.
namespace ntr::ie1_layout {
struct Rect { int x,y,w,h; };
constexpr int mode(int selected,bool legacy_wide) { return selected>=0 && selected<=2 ? selected : int(legacy_wide); }
constexpr int count(int layout) { return layout==2?3:2; }
constexpr int source(int i) { return i==0?0:1; }
constexpr Rect screen(int layout,int index,bool right=false) {
    if(layout==2) {
        if(index==2) return {right?0:768,0,1536,1296};
        return {right?1536:0,index*648,768,648};
    }
    return {layout==1?index*256:0,layout==1?0:index*192,256,192};
}
constexpr int width(int layout) { return layout==2?2304:layout==1?512:256; }
constexpr int height(int layout) { return layout==2?1296:layout==1?192:384; }
constexpr int window_width(int layout) { return layout==2?384:width(layout); }
constexpr int window_height(int layout) { return layout==2?216:height(layout); }
inline bool touch(int layout,float lx,float ly,int& x,int& y,bool right=false) {
    for(int i=1;i<count(layout);++i) {
        const auto r=screen(layout,i,right);
        if (!(lx>=r.x && lx<r.x+r.w && ly>=r.y && ly<r.y+r.h)) continue;
        x=int((double(lx)-r.x)*256/r.w); y=int((double(ly)-r.y)*192/r.h); return true;
    }
    return false;
}
}
