#pragma once
// IE1-NTR L15C: native glyph ink bounds and cascade composition. Include after lanzador_ui.hpp.
#include <ntr/ie1_pause.h>
#include <ntr/ie1_pause_art.h>
#include <sstream>
namespace ie1_pause_visual {
struct Ink {int lo=0,hi=-1,top=0,bottom=-1,advance=0;};
struct Fonts {
 lanz::Fuente row,title;
 bool load(const std::filesystem::path& p){std::vector<uint8_t> data;if(!lanz::leer(p,data))return false;row.cargar(std::move(data));title.cargar(std::vector<uint8_t>(std::begin(ie1_pause_art::title_font),std::end(ie1_pause_art::title_font)));return row.ok()&&row.cw==11&&row.ch==12&&row.bpp==1&&title.ok()&&title.cw==7&&title.ch==8&&title.bpp==1;}
 template<class Plot> Ink walk(const std::string& text,bool head,Plot&& plot)const{
  const auto& f=head?title:row;Ink b;int pen=0;
  for(unsigned char c:lanz::juego(text)){
   auto it=f.mapa.find(c);if(it==f.mapa.end()){pen+=5;continue;}int iz,av;f.ancho(it->second,iz,av);
   for(int y=0;y<f.ch;++y)for(int x=0;x<f.cw;++x)if(f.pixel(it->second,x,y)==1){int xx=pen+iz+x;if(b.hi<b.lo){b.lo=b.hi=xx;b.top=b.bottom=y;}else{b.lo=std::min(b.lo,xx);b.hi=std::max(b.hi,xx);b.top=std::min(b.top,y);b.bottom=std::max(b.bottom,y);}plot(xx,y);}
   pen+=av+1; // original reference: one extra pixel of tracking
  }b.advance=pen;return b;
 }
 Ink ink(const std::string& text,bool head)const{return walk(text,head,[](int,int){});}
 int width(const std::string& text,bool head)const{auto b=ink(text,head);return b.hi<b.lo?0:b.hi-b.lo+1;}
 template<class Plot> void draw(const std::string& text,bool head,int x,int y,int w,int h,Plot&& plot)const{
  auto b=ink(text,head);if(b.hi<b.lo)return;const auto& f=head?title:row;int bx=x-b.lo,by=y+(h-f.ch)/2; // fixed native baseline, independent of accents and descenders
  walk(text,head,[&](int xx,int yy){xx+=bx;yy+=by;if(xx>=x&&xx<x+w&&yy>=y&&yy<y+h)plot(xx,yy,0xffffffffu);});
 }
};
inline std::vector<std::string> wrap(const Fonts& f,const std::string& text,int max){
 std::istringstream in(text);std::vector<std::string> out;std::string line,word;
 while(in>>word){std::string next=line.empty()?word:line+" "+word;if(!line.empty()&&f.width(next,false)>max){out.push_back(line);line=word;}else line=next;}
 if(!line.empty())out.push_back(line);return out;
}
inline void draw(lanz::Lanzador& ui,const ie1_pause::Menu& m,const Fonts& fonts){
 std::fill(std::begin(ui.px),std::end(ui.px),0u);
 using namespace ie1_pause;
 for(size_t depth=0;depth<m.stack.size();++depth){
  const auto b=m.box(depth);auto rows=m.rows(m.stack[depth].page);bool active=depth+1==m.stack.size();
  // Original inactive menu is dimmed; do not dim twice in deeper cascades.
  auto plot=[&](int x,int y,uint32_t c){if(x>=0&&x<256&&y>=0&&y<192)ui.px[y*lanz::kAncho+x]=active?c:0xff000000u|((c&0xfefefeu)>>1);};
  ie1_pause_art::strip(0,b.x,b.y,b.w,plot);
  fonts.draw(m.title(m.stack[depth].page),true,b.x+13,b.y+4,b.w-39,12,plot);
  ie1_pause_art::tile(20,b.x+b.w-24,b.y,plot);
  for(int i=0;i<int(rows.size());++i){int y=b.y+Menu::header+i*Menu::row;
   ie1_pause_art::strip(3,b.x,y,b.w,plot);
   if(i==m.stack[depth].sel)ie1_pause_art::strip(15,b.x,y,b.w,plot);
   fonts.draw(rows[i],false,b.x+11,y+2,b.w-18,12,plot);
  }
  ie1_pause_art::strip(12,b.x,b.y+Menu::header+Menu::row*int(rows.size()),b.w,plot);
 }
 if(!m.notice.empty()){
  auto lines=wrap(fonts,m.notice,226);int w=80;for(auto& line:lines)w=std::max(w,fonts.width(line,false)+20);w=std::min(248,(w+7)&~7);int x=(256-w)/2,y=192-6-16*int(lines.size())-8;
  auto plot=[&](int xx,int yy,uint32_t c){if(xx>=0&&xx<256&&yy>=0&&yy<192)ui.px[yy*lanz::kAncho+xx]=c;};
  // Original black header and footer strips, no approximated graphic.
  for(auto& line:lines){ie1_pause_art::strip(0,x,y,w,plot);fonts.draw(line,false,x+9,y+3,w-18,13,plot);y+=16;}
  ie1_pause_art::strip(12,x,y,w,plot);
 }
}
}
