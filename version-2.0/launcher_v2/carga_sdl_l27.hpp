// ============================================================================
//  IE1-NTR L27: pegamento SDL de la pantalla de carga y lectura del progreso.
//  Sin Windows: lo de procesos esta en lanzador.cpp.
// ============================================================================
#pragma once
#include <SDL3/SDL.h>
#include <algorithm>
#include <cstdlib>
#include <ctime>
#include <iterator>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>
#include "carga_l27.hpp"

namespace l27 {

// Dibuja una pantalla de carga sobre la ventana del lanzador y devuelve el estado de presentacion al salir.
struct Pantalla {
    SDL_Window* win = nullptr; SDL_Renderer* ren = nullptr; SDL_Texture* tex = nullptr;
    int tw = 0, th = 0, lw = 0, lh = 0; SDL_RendererLogicalPresentation modo = SDL_LOGICAL_PRESENTATION_DISABLED;
    bool ok = false; bienv::Carga C;
    explicit Pantalla(SDL_Window* w, bool es) : win(w) {
        if (!w) return;
        ren = SDL_GetRenderer(w); if (!ren) return;
        SDL_GetRenderLogicalPresentation(ren, &lw, &lh, &modo);
        SDL_SetRenderLogicalPresentation(ren, 0, 0, SDL_LOGICAL_PRESENTATION_DISABLED);
        C.pie = es ? "No cierres esta ventana." : "Please keep this window open.";
        ok = true;
    }
    ~Pantalla() {
        if (tex) SDL_DestroyTexture(tex);
        if (ok) SDL_SetRenderLogicalPresentation(ren, lw, lh, modo);
    }
    Pantalla(const Pantalla&) = delete; Pantalla& operator=(const Pantalla&) = delete;
    void mostrar(const bienv::EstadoCarga& e, double t) {
        if (!ok) return;
        int w = 0, h = 0; SDL_GetWindowSizeInPixels(win, &w, &h); if (w <= 0 || h <= 0) return;
        if (!tex || w != tw || h != th) {
            if (tex) SDL_DestroyTexture(tex);
            tex = SDL_CreateTexture(ren, SDL_PIXELFORMAT_ARGB8888, SDL_TEXTUREACCESS_STREAMING, w, h);
            tw = w; th = h; C.tamano(w, h);
        }
        if (!tex) return;
        SDL_UpdateTexture(tex, nullptr, C.dibujar(e, t), w * 4);
        SDL_SetRenderDrawColor(ren, 0, 0, 0, 255); SDL_RenderClear(ren);
        SDL_RenderTexture(ren, tex, nullptr, nullptr); SDL_RenderPresent(ren);
    }
};

// Ultimas lineas (completas) del registro de un paso: solo se lee el final del archivo.
inline std::vector<std::string> cola(const std::filesystem::path& log, size_t bytes = 8192) {
    std::vector<std::string> r; std::ifstream f(log, std::ios::binary); if (!f) return r;
    f.seekg(0, std::ios::end); const long long n = (long long)f.tellg(); if (n <= 0) return r;
    const long long s = n > (long long)bytes ? n - (long long)bytes : 0; f.seekg(s);
    std::string t(size_t(n - s), '\0'); f.read(t.data(), std::streamsize(t.size())); t.resize(size_t(f.gcount()));
    size_t p = s > 0 ? t.find('\n') : std::string::npos; p = (s > 0 && p != std::string::npos) ? p + 1 : 0;
    while (p < t.size()) { size_t e = t.find('\n', p); if (e == std::string::npos) break;
        std::string l = t.substr(p, e - p); if (!l.empty() && l.back() == '\r') l.pop_back(); r.push_back(l); p = e + 1; }
    return r;
}
inline bool dos_numeros(const std::string& l, size_t desde, long long& a, long long& b) {
    char* fin = nullptr; const char* s = l.c_str() + desde; a = std::strtoll(s, &fin, 10); if (fin == s || *fin != '/') return false;
    s = fin + 1; b = std::strtoll(s, &fin, 10); return fin != s;
}
inline std::string num(long long a) { return std::to_string(a); }

// Compilacion del juego en este PC (juego_l24.log): descarga del compilador + 5 pasos.
inline bienv::EstadoCarga estado_compilar(const std::vector<std::string>& ls, bool es) {
    bienv::EstadoCarga e; e.titulo = es ? "Preparando el juego" : "Preparing the game"; e.paso = es ? "Empezando…" : "Starting…";
    static const float base[5] = {0.f, .06f, .18f, .20f, .96f}, span[5] = {.06f, .12f, .02f, .76f, .04f};
    const char* ps_es[5] = {"Extrayendo el código de la ROM", "Traduciendo el código ARM a C++", "Añadiendo los puntos de los mods", "Compilando el juego", "Enlazando el ejecutable"};
    const char* ps_en[5] = {"Extracting the ROM code", "Translating ARM code to C++", "Adding the mod hooks", "Compiling the game", "Linking the executable"};
    int paso = 0; long long ph = 0, pt = 0, dh = 0, dt = 0; bool desc = false, descom = false;
    for (const auto& l : ls) {
        long long a, b;
        if (l.rfind("DESCARGA ", 0) == 0 && dos_numeros(l, 9, a, b)) { dh = a; dt = b; desc = true; descom = false; }
        else if (l.rfind("Descomprimiendo", 0) == 0) { descom = true; desc = false; }
        else if (l.rfind("PASO ", 0) == 0 && dos_numeros(l, 5, a, b) && a >= 1 && a <= 5) { paso = int(a); ph = pt = 0; desc = descom = false; }
        else if (l.rfind("PROGRESO ", 0) == 0 && dos_numeros(l, 9, a, b) && b > 0) { ph = a; pt = b; if (paso < 4) paso = 4; desc = descom = false; }
    }
    if (desc) {
        e.titulo = es ? "Descargando el compilador" : "Downloading the compiler";
        e.paso = es ? "Solo la primera vez · no se vuelve a descargar" : "First time only · it is not downloaded again";
        e.detalle = num(dh) + " / " + num(dt) + " MB"; e.frac = dt > 0 ? float(dh) / float(dt) : -1.f; return e;
    }
    if (descom) { e.paso = es ? "Descomprimiendo el compilador" : "Unpacking the compiler"; return e; }
    if (paso >= 1) {
        e.paso = (es ? "Paso " + num(paso) + " de 5 · " : "Step " + num(paso) + " of 5 · ") + (es ? ps_es : ps_en)[paso - 1];
        float f = base[paso - 1];
        if (paso == 4 && pt > 0) { f += span[3] * float(ph) / float(pt); e.detalle = num(ph) + " / " + num(pt) + (es ? " archivos" : " files"); }
        e.frac = f;
    }
    return e;
}

// Descarga e instalacion de una actualizacion (salida de updater.py descargar).
inline bienv::EstadoCarga estado_actualizar(const std::vector<std::string>& ls, bool es) {
    bienv::EstadoCarga e; e.titulo = es ? "Descargando la actualización" : "Downloading the update"; e.paso = es ? "Conectando…" : "Connecting…";
    long long h = 0, t = 0, xi = 0, xn = 0; bool ver = false;
    for (const auto& l : ls) { long long a, b;
        if (l.rfind("DESCARGA ", 0) == 0 && dos_numeros(l, 9, a, b)) { h = a; t = b; }
        else if (l == "VERIFICANDO") ver = true;
        else if (l.rfind("EXTRAER ", 0) == 0 && dos_numeros(l, 8, a, b)) { xi = a; xn = b; } }
    if (xn > 0) { e.paso = es ? "Descomprimiendo los archivos" : "Unpacking the files"; e.frac = .85f + .15f * float(xi) / float(xn); e.detalle = num(xi) + " / " + num(xn); }
    else if (ver) { e.paso = es ? "Comprobando que la descarga es correcta" : "Checking the download is intact"; e.frac = .82f; }
    else if (t > 0) { e.paso = es ? "Descargando el paquete" : "Downloading the package"; e.frac = .8f * float(h) / float(t); e.detalle = num(h) + " / " + num(t) + " MB"; }
    return e;
}

inline bienv::EstadoCarga estado_texto(const std::string& titulo, const std::string& paso) { bienv::EstadoCarga e; e.titulo = titulo; e.paso = paso; return e; }

}  // namespace l27
