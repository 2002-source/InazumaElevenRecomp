#pragma once
// IE1-NTR L15: native-resolution cascading pause menu, independent of SDL.
#include <array>
#include <string>
#include <vector>
#include <algorithm>
#include <cstdint>
#include <functional>
namespace ie1_pause {
enum class Page { Root, States, Save, Load, Config, Controls, System, ConfirmSave, ConfirmRestart, ConfirmQuit };
enum class Act { None, Resume, Save, Load, Settings, Mods, Restart, Quit };
struct Result { Act action=Act::None; int value=0; };
struct Level { Page page; int sel=0; };
struct Rect { int x,y,w,h; bool contains(int px,int py) const {return px>=x&&py>=y&&px<x+w&&py<y+h;} };
inline std::string normalize_lang(std::string s){
 if(s=="sp")s="es";if(s=="ge")s="de";
 return s=="es"||s=="fr"||s=="de"||s=="it"?s:"en";
}
struct Menu {
 std::string lang="en", notice; std::vector<Level> stack{{Page::Root,0}};
 std::array<int,10> states{}; // 0 empty, 1 compatible, 2 incompatible
 bool blocked=false; int slot=0;
 // IE1-NTR L15C: measured cartridge font, shared with the renderer and hit tests.
 std::function<int(const std::string&,bool)> measure;
 static constexpr int header=16,row=16,footer=8;
 int text_width(const std::string& s,bool title)const{return measure?measure(s,title):int(s.size())*(title?7:10);}

 std::string tr(const char* es,const char* en,const char* fr,const char* de,const char* it)const{return lang=="es"?es:lang=="fr"?fr:lang=="de"?de:lang=="it"?it:en;}
 std::string title(Page p)const{switch(p){case Page::Root:return tr("Menú","Menu","Menu","Menü","Menu");case Page::States:return tr("Estados","States","États","Spielstände","Stati");case Page::Save:return tr("Guardar estado","Save state","Sauvegarder","Speichern","Salva stato");case Page::Load:return tr("Cargar estado","Load state","Charger état","Laden","Carica stato");case Page::Config:return tr("Configuración","Settings","Options","Optionen","Opzioni");case Page::Controls:return tr("Controles","Controls","Commandes","Steuerung","Comandi");case Page::System:return tr("Sistema","System","Système","System","Sistema");case Page::ConfirmSave:return tr("¿Sobrescribir?","Overwrite?","Remplacer ?","Ersetzen?","Sostituire?");case Page::ConfirmRestart:return tr("¿Reiniciar?","Restart?","Redémarrer ?","Neustart?","Riavviare?");case Page::ConfirmQuit:return tr("¿Cerrar?","Close?","Fermer ?","Schließen?","Chiudere?");}return {};}
 std::vector<std::string> rows(Page p) const {switch(p){case Page::Root:return {title(Page::States),title(Page::Config),"Mods",title(Page::System)};case Page::States:return {title(Page::Save),title(Page::Load)};case Page::Config:return {tr("Idiomas","Languages","Langues","Sprachen","Lingue"),tr("Gráficos","Graphics","Graphismes","Grafik","Grafica"),tr("Llenado","Screen fill","Remplissage","Bildfüllung","Riempimento"),tr("Juego y audio","Game & audio","Jeu et audio","Spiel & Ton","Gioco e audio"),title(Page::Controls)};case Page::Controls:return {tr("Teclado","Keyboard","Clavier","Tastatur","Tastiera"),tr("Mando","Gamepad","Manette","Controller","Controller"),tr("Atajos","Hotkeys","Raccourcis","Tastenkürzel","Scorciatoie")};case Page::System:return {tr("Reiniciar","Restart","Redémarrer","Neustart","Riavvia"),tr("Cerrar","Close","Fermer","Schließen","Chiudi")};case Page::Save:case Page::Load:{std::vector<std::string> r;for(int i=0;i<10;++i)r.push_back(std::to_string(i+1)+"  "+(states[i]==0?tr("Vacío","Empty","Vide","Leer","Vuoto"):states[i]==1?tr("Guardado","Saved","Sauvé","Gespeichert","Salvato"):tr("Incompatible","Incompatible","Incompatible","Inkompatibel","Incompatibile")));return r;}default:return {tr("Sí","Yes","Oui","Ja","Sì"),tr("No","No","Non","Nein","No")};}}
 Rect box(size_t depth)const {
  auto p=stack[depth].page;auto labels=rows(p);
  int need=std::max(80,text_width(title(p),true)+39);
  for(const auto& s:labels)need=std::max(need,text_width(s,false)+18);
  int w=std::min(248,(need+7)&~7),h=header+row*int(labels.size())+footer;
  int x=5,y=6;
  if(depth){auto parent=box(depth-1);x=parent.x+16;y=parent.y+header+row*stack[depth-1].sel;}
  x=std::clamp(x,2,256-w-2);y=std::clamp(y,2,192-h-2);return{x,y,w,h};
 }
 void push(Page p,int sel=0){stack.push_back({p,sel});notice.clear();}
 Result back(){notice.clear();if(stack.size()==1)return{Act::Resume};stack.pop_back();return{};}
 void move(int d){auto& l=stack.back();int n=int(rows(l.page).size());l.sel=(l.sel+n+d)%n;notice.clear();}
 Result accept(){notice.clear();auto l=stack.back();switch(l.page){case Page::Root:if(l.sel==0)push(Page::States);else if(l.sel==1)push(Page::Config);else if(l.sel==2)return{Act::Mods};else push(Page::System);break;case Page::States:if(blocked){notice=tr("Estados bloqueados por mods","States blocked by mods","États bloqués par mods","Mods sperren Zustände","Stati bloccati dai mod");break;}push(l.sel==0?Page::Save:Page::Load);break;case Page::Save:if(blocked)break;slot=l.sel+1;if(states[l.sel]!=0)push(Page::ConfirmSave,1);else return{Act::Save,slot};break;case Page::Load:if(blocked||states[l.sel]!=1){notice=tr("Estado no disponible","State unavailable","État indisponible","Nicht verfügbar","Stato non disponibile");break;}return{Act::Load,l.sel+1};case Page::Config:if(l.sel==4)push(Page::Controls);else {const int cats[]={3,0,4,1};return{Act::Settings,cats[l.sel]};}break;case Page::Controls:return{Act::Settings,10+l.sel};case Page::System:push(l.sel==0?Page::ConfirmRestart:Page::ConfirmQuit,1);break;case Page::ConfirmSave:if(l.sel==0)return{Act::Save,slot};return back();case Page::ConfirmRestart:if(l.sel==0)return{Act::Restart};return back();case Page::ConfirmQuit:if(l.sel==0)return{Act::Quit};return back();}return{};}
 Result click(int x,int y){auto r=box(stack.size()-1);if(!r.contains(x,y)||x<r.x+3||x>=r.x+r.w-3)return{};if(y<r.y+header){if(x>=r.x+r.w-24&&x<r.x+r.w-4)return back();return{};}int i=(y-r.y-header)/row;if(i>=0&&i<int(rows(stack.back().page).size())){stack.back().sel=i;return accept();}return{};}
};
}

