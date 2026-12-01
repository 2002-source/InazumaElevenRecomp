#pragma once
// IE1-NTR L8C: shared presentation and inverse touch geometry. No guest timing or texture resolution changes.
#include <algorithm>
#include <cmath>
#include <ntr/ie1_layout.h>
namespace ntr::ie1_fill {
struct Rect { double x,y,w,h; };
struct Settings { int mode=0, width=100, height=100, gap=0, small=33; }; // fit, integer, stretch, custom
inline Rect area(int layout,int ow,int oh,Settings s) {
    if(ow<=0||oh<=0)return {0,0,0,0};
    double w=ow,h=oh;
    if(s.mode==3){w*=std::clamp(s.width,25,100)/100.0;h*=std::clamp(s.height,25,100)/100.0;}
    else if(s.mode!=2){
        const int lw=ie1_layout::window_width(layout),lh=ie1_layout::window_height(layout);
        double fit=std::min(w/lw,h/lh);
        if(s.mode==1&&fit>=1)fit=std::floor(fit);
        w=lw*fit;h=lh*fit;
    }
    return {(ow-w)/2,(oh-h)/2,w,h};
}
inline Rect screen(int layout,int index,Rect a,Settings s,bool right=false){
    const double gap=std::clamp(s.gap,0,10)/100.0;
    if(layout==2){
        const double split=s.small==33?1.0/3.0:std::clamp(s.small,25,50)/100.0;
        const double gx=a.w*gap,gy=a.h*gap,sw=(a.w-gx)*split,bw=a.w-gx-sw;
        const double sx=right?a.x+bw+gx:a.x,bx=right?a.x:a.x+sw+gx;
        const double sh=(a.h-gy)/2;
        return index==2?Rect{bx,a.y,bw,a.h}:Rect{sx,a.y+index*(sh+gy),sw,sh};
    }
    if(layout==1){const double g=a.w*gap,w=(a.w-g)/2;return {a.x+index*(w+g),a.y,w,a.h};}
    const double g=a.h*gap,h=(a.h-g)/2;return {a.x,a.y+index*(h+g),a.w,h};
}
inline bool touch(int layout,double px,double py,Rect a,Settings s,int& x,int& y,bool right=false){
    for(int i=1;i<ie1_layout::count(layout);++i){auto r=screen(layout,i,a,s,right);
        if(!(r.w>0&&r.h>0&&px>=r.x&&py>=r.y&&px<r.x+r.w&&py<r.y+r.h))continue;
        x=std::clamp(int((px-r.x)*256/r.w),0,255);y=std::clamp(int((py-r.y)*192/r.h),0,191);return true;}
    return false;
}
inline Rect logical(Rect a,int lw,int lh,int ow,int oh){
    if(ow<=0||oh<=0)return {0,0,0,0};
    return {a.x*lw/ow,a.y*lh/oh,a.w*lw/ow,a.h*lh/oh};
}
}
