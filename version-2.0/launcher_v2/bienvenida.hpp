// ============================================================================
//  IE1-NTR L17: pantalla de bienvenida (primera vez, sin ROM).
//  No usa nada del juego: fondo, letra (Inter, SIL OFL 1.1) e icono son propios.
//  Dibuja en un bufer ARGB del tamano real de la ventana (texto suave).
//  Sin SDL: lanzador.cpp solo sube el bufer y pasa raton/teclado/mando.
// ============================================================================
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>
#include "ui_fuente.hpp"

namespace bienv {

// ------------------------------------------------------------------ letra --
struct Letra {
    struct G { uint32_t cp; int w, h, x, y; float adv; std::vector<uint8_t> a; };
    std::vector<G> g; std::vector<uif::Kern> kern; int asc = 0, size = 48;
    template <size_t N> void cargar(const uif::Glifo* gl, int n, const uif::Kern* k, int nk, const uint8_t (&datos)[N], int asc_, int size_) {
        asc = asc_; size = size_; g.clear(); kern.assign(k, k + nk);
        for (int i = 0; i < n; ++i) {
            G x{gl[i].cp, gl[i].w, gl[i].h, gl[i].x, gl[i].y, gl[i].adv64 / 64.f, {}};
            const size_t total = size_t(x.w) * size_t(x.h);
            x.a.reserve(total);
            size_t p = gl[i].off;
            while (x.a.size() < total && p < N) {
                const int v = datos[p] >> 4, r = (datos[p] & 15) + 1; ++p;
                for (int j = 0; j < r && x.a.size() < total; ++j) x.a.push_back(uint8_t(v * 17));
            }
            x.a.resize(total, 0);
            g.push_back(std::move(x));
        }
    }
    const G* buscar(uint32_t cp) const {
        auto it = std::lower_bound(g.begin(), g.end(), cp, [](const G& a, uint32_t c) { return a.cp < c; });
        if (it != g.end() && it->cp == cp) return &*it;
        if (cp != '?') return buscar('?');
        return nullptr;
    }
    float par(uint32_t a, uint32_t b) const {
        if (a > 0xFFFF || b > 0xFFFF) return 0;
        for (const auto& k : kern) if (k.a == a && k.b == b) return k.k64 / 64.f;
        return 0;
    }
};

inline std::vector<uint32_t> utf8(const std::string& s) {
    std::vector<uint32_t> r;
    for (size_t i = 0; i < s.size();) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        uint32_t cp = c; int n = 0;
        if (c >= 0xF0) { cp = c & 7; n = 3; } else if (c >= 0xE0) { cp = c & 15; n = 2; } else if (c >= 0xC0) { cp = c & 31; n = 1; }
        ++i;
        for (int k = 0; k < n && i < s.size(); ++k, ++i) cp = cp << 6 | (static_cast<unsigned char>(s[i]) & 63);
        r.push_back(cp);
    }
    return r;
}

// ----------------------------------------------------------------- lienzo --
struct Lienzo {
    std::vector<uint32_t> px; int w = 0, h = 0;
    void tamano(int a, int b) { w = std::max(1, a); h = std::max(1, b); px.assign(size_t(w) * h, 0xff000000u); }
    static uint32_t mezcla(uint32_t d, uint32_t c, float a) {
        if (a <= 0) return d;
        if (a >= 1) return 0xff000000u | (c & 0xffffff);
        uint32_t r = 0xff000000u;
        for (unsigned sh : {0u, 8u, 16u}) {
            const float x = float(d >> sh & 255) * (1 - a) + float(c >> sh & 255) * a;
            r |= uint32_t(std::lround(x)) << sh;
        }
        return r;
    }
    void punto(int x, int y, uint32_t c, float a) { if (x >= 0 && y >= 0 && x < w && y < h) px[size_t(y) * w + x] = mezcla(px[size_t(y) * w + x], c, a); }
    static float sdf_rrect(float px_, float py_, float x, float y, float w_, float h_, float r) {
        const float cx = x + w_ / 2, cy = y + h_ / 2;
        const float qx = std::fabs(px_ - cx) - (w_ / 2 - r), qy = std::fabs(py_ - cy) - (h_ / 2 - r);
        const float ox = std::max(qx, 0.f), oy = std::max(qy, 0.f);
        return std::sqrt(ox * ox + oy * oy) + std::min(std::max(qx, qy), 0.f) - r;
    }
    // Rectangulo redondeado con borde suavizado. borde>0: solo el contorno.
    void rrect(float x, float y, float w_, float h_, float r, uint32_t c, float a = 1, float borde = 0) {
        r = std::min({r, w_ / 2, h_ / 2});
        const int x0 = std::max(0, int(std::floor(x - 1))), x1 = std::min(w, int(std::ceil(x + w_ + 1)));
        const int y0 = std::max(0, int(std::floor(y - 1))), y1 = std::min(h, int(std::ceil(y + h_ + 1)));
        for (int j = y0; j < y1; ++j) for (int i = x0; i < x1; ++i) {
            const float d = sdf_rrect(i + .5f, j + .5f, x, y, w_, h_, r);
            float cov = std::clamp(.5f - d, 0.f, 1.f);
            if (borde > 0) cov = std::min(cov, std::clamp(d + borde + .5f, 0.f, 1.f));
            if (cov > 0) punto(i, j, c, cov * a);
        }
    }
    // Sombra difusa bajo un rectangulo redondeado.
    void sombra(float x, float y, float w_, float h_, float r, float difusion, float a) {
        const int x0 = std::max(0, int(x - difusion)), x1 = std::min(w, int(x + w_ + difusion));
        const int y0 = std::max(0, int(y - difusion)), y1 = std::min(h, int(y + h_ + difusion));
        for (int j = y0; j < y1; ++j) for (int i = x0; i < x1; ++i) {
            const float d = sdf_rrect(i + .5f, j + .5f, x, y, w_, h_, r);
            if (d <= 0) { punto(i, j, 0, a); continue; }
            const float t = d / difusion; if (t >= 1) continue;
            punto(i, j, 0, a * (1 - t) * (1 - t));
        }
    }
    void halo(float cx, float cy, float rad, uint32_t c, float a) {
        const int x0 = std::max(0, int(cx - rad)), x1 = std::min(w, int(cx + rad));
        const int y0 = std::max(0, int(cy - rad)), y1 = std::min(h, int(cy + rad));
        for (int j = y0; j < y1; ++j) for (int i = x0; i < x1; ++i) {
            const float dx = (i - cx) / rad, dy = (j - cy) / rad, d2 = dx * dx + dy * dy;
            if (d2 >= 1) continue;
            const float t = 1 - d2; punto(i, j, c, a * t * t);
        }
    }
    // Poligono relleno con cobertura 4x4 (suave).
    void poligono(const std::vector<std::array<float, 2>>& p, uint32_t c, float a = 1) {
        if (p.size() < 3) return;
        float mnx = 1e9f, mxx = -1e9f, mny = 1e9f, mxy = -1e9f;
        for (auto& q : p) { mnx = std::min(mnx, q[0]); mxx = std::max(mxx, q[0]); mny = std::min(mny, q[1]); mxy = std::max(mxy, q[1]); }
        auto dentro = [&](float x, float y) {
            bool in = false;
            for (size_t i = 0, j = p.size() - 1; i < p.size(); j = i++)
                if ((p[i][1] > y) != (p[j][1] > y) && x < (p[j][0] - p[i][0]) * (y - p[i][1]) / (p[j][1] - p[i][1]) + p[i][0]) in = !in;
            return in;
        };
        for (int j = std::max(0, int(mny)); j <= std::min(h - 1, int(mxy)); ++j)
            for (int i = std::max(0, int(mnx)); i <= std::min(w - 1, int(mxx)); ++i) {
                int n = 0;
                for (int sy = 0; sy < 4; ++sy) for (int sx = 0; sx < 4; ++sx) n += dentro(i + (sx + .5f) / 4, j + (sy + .5f) / 4);
                if (n) punto(i, j, c, a * n / 16.f);
            }
    }
    // Arco (para el indicador de carga).
    void arco(float cx, float cy, float r, float grosor, float desde, float largo, uint32_t c, float a) {
        const int x0 = std::max(0, int(cx - r - grosor)), x1 = std::min(w, int(cx + r + grosor + 1));
        const int y0 = std::max(0, int(cy - r - grosor)), y1 = std::min(h, int(cy + r + grosor + 1));
        for (int j = y0; j < y1; ++j) for (int i = x0; i < x1; ++i) {
            const float dx = i + .5f - cx, dy = j + .5f - cy, d = std::sqrt(dx * dx + dy * dy);
            const float cov = std::clamp(grosor / 2 + .5f - std::fabs(d - r), 0.f, 1.f);
            if (cov <= 0) continue;
            float ang = std::atan2(dy, dx) - desde; const float dos_pi = 6.2831853f;
            while (ang < 0) ang += dos_pi; while (ang >= dos_pi) ang -= dos_pi;
            if (ang > largo) continue;
            punto(i, j, c, a * cov * (0.25f + 0.75f * ang / largo));
        }
    }
    // Texto: muestreo por area desde el atlas de 48 px (nitido a cualquier tamano).
    float medir(const Letra& L, const std::string& s, float tam) const {
        const float k = tam / L.size; float x = 0; uint32_t prev = 0;
        for (uint32_t cp : utf8(s)) { const auto* g = L.buscar(cp); if (!g) continue; if (prev) x += L.par(prev, cp) * k; x += g->adv * k; prev = cp; }
        return x;
    }
    void texto(const Letra& L, const std::string& s, float x, float base, float tam, uint32_t c, float a = 1) {
        const float k = tam / L.size; uint32_t prev = 0;
        const int taps = std::clamp(int(std::ceil(1 / k)) + 1, 2, 6);
        for (uint32_t cp : utf8(s)) {
            const auto* g = L.buscar(cp); if (!g) continue;
            if (prev) x += L.par(prev, cp) * k;
            prev = cp;
            if (g->w > 0 && g->h > 0) {
                const float gx = x + g->x * k, gy = base + g->y * k;
                const int i0 = std::max(0, int(std::floor(gx))), i1 = std::min(w, int(std::ceil(gx + g->w * k)) + 1);
                const int j0 = std::max(0, int(std::floor(gy))), j1 = std::min(h, int(std::ceil(gy + g->h * k)) + 1);
                for (int j = j0; j < j1; ++j) for (int i = i0; i < i1; ++i) {
                    float sum = 0;
                    for (int ty = 0; ty < taps; ++ty) for (int tx = 0; tx < taps; ++tx) {
                        const float sx = (i + (tx + .5f) / taps - gx) / k - .5f, sy = (j + (ty + .5f) / taps - gy) / k - .5f;
                        const int ax = int(std::floor(sx)), ay = int(std::floor(sy)); const float fx = sx - ax, fy = sy - ay;
                        auto at = [&](int u, int v) -> float { return (u < 0 || v < 0 || u >= g->w || v >= g->h) ? 0.f : g->a[size_t(v) * g->w + u] / 255.f; };
                        sum += (at(ax, ay) * (1 - fx) + at(ax + 1, ay) * fx) * (1 - fy) + (at(ax, ay + 1) * (1 - fx) + at(ax + 1, ay + 1) * fx) * fy;
                    }
                    float cov = sum / float(taps * taps);
                    if (cov > 0.004f) punto(i, j, c, a * std::pow(std::min(cov, 1.f), 0.85f));
                }
            }
            x += g->adv * k;
        }
    }
    // Ajusta un parrafo a un ancho (cortes por palabras).
    std::vector<std::string> lineas(const Letra& L, const std::string& s, float tam, float ancho) const {
        std::vector<std::string> r; std::string actual, palabra;
        auto vaciar = [&]() {
            if (palabra.empty()) return;
            const std::string prueba = actual.empty() ? palabra : actual + " " + palabra;
            if (!actual.empty() && medir(L, prueba, tam) > ancho) { r.push_back(actual); actual = palabra; }
            else actual = prueba;
            palabra.clear();
        };
        for (char ch : s) { if (ch == ' ') vaciar(); else if (ch == '\n') { vaciar(); r.push_back(actual); actual.clear(); } else palabra += ch; }
        vaciar(); if (!actual.empty()) r.push_back(actual);
        return r;
    }
};

// ----------------------------------------------------------------- textos --
struct Textos { const char *titulo, *version, *cuerpo, *requisito, *cargar, *salir, *cargando, *pie, *listo; };
inline const Textos& textos(const std::string& idioma) {
    static const Textos es{"Inazuma Eleven Recomp", "Versión 2.0.1  ·  Port para PC",
        "Para empezar, carga tu ROM de Inazuma Eleven. El juego no viene incluido: los gráficos, los textos y los sonidos se leen de tu propia copia.",
        "ROM europea en inglés  ·  código YEEP", "Cargar ROM", "Salir", "Comprobando y preparando tu ROM…",
        "Usa un volcado de tu propio cartucho. Los demás idiomas y la ROM japonesa se añaden después, desde Opciones.", "ROM cargada"};
    static const Textos en{"Inazuma Eleven Recomp", "Version 2.0.1  ·  PC port",
        "To get started, load your Inazuma Eleven ROM. The game is not included: graphics, text and sound are read from your own copy.",
        "European English ROM  ·  code YEEP", "Load ROM", "Quit", "Checking and preparing your ROM…",
        "Use a dump of your own cartridge. Other languages and the Japanese ROM can be added later, from Options.", "ROM loaded"};
    static const Textos fr{"Inazuma Eleven Recomp", "Version 2.0.1  ·  Portage PC",
        "Pour commencer, charge ta ROM d’Inazuma Eleven. Le jeu n’est pas inclus : les graphismes, les textes et les sons sont lus depuis ta propre copie.",
        "ROM européenne anglaise  ·  code YEEP", "Charger la ROM", "Quitter", "Vérification et préparation de ta ROM…",
        "Utilise une copie de ta propre cartouche. Les autres langues et la ROM japonaise s’ajoutent ensuite, depuis Options.", "ROM chargée"};
    static const Textos de{"Inazuma Eleven Recomp", "Version 2.0.1  ·  PC-Portierung",
        "Lade zuerst deine Inazuma-Eleven-ROM. Das Spiel ist nicht enthalten: Grafik, Texte und Ton werden aus deiner eigenen Kopie gelesen.",
        "Europäische englische ROM  ·  Code YEEP", "ROM laden", "Beenden", "ROM wird geprüft und vorbereitet…",
        "Verwende ein Abbild deines eigenen Moduls. Weitere Sprachen und die japanische ROM kannst du später unter Optionen hinzufügen.", "ROM geladen"};
    static const Textos it{"Inazuma Eleven Recomp", "Versione 2.0.1  ·  Port per PC",
        "Per iniziare, carica la tua ROM di Inazuma Eleven. Il gioco non è incluso: grafica, testi e suoni vengono letti dalla tua copia.",
        "ROM europea in inglese  ·  codice YEEP", "Carica ROM", "Esci", "Controllo e preparazione della ROM…",
        "Usa una copia della tua cartuccia. Le altre lingue e la ROM giapponese si aggiungono dopo, da Opzioni.", "ROM caricata"};
    if (idioma == "es") return es;
    if (idioma == "fr") return fr;
    if (idioma == "de") return de;
    if (idioma == "it") return it;
    return en;
}

// ------------------------------------------------------------- pantalla --
enum class Accion { Nada, Cargar, Salir };
enum class Tecla { Arriba, Abajo, Izquierda, Derecha, Aceptar, Atras };

class Bienvenida {
public:
    std::string idioma = "en";
    Bienvenida() {
        reg_.cargar(uif::Regular_glifos, uif::Regular_n, uif::Regular_kern, uif::Regular_nk, uif::Regular_datos, uif::Regular_asc, uif::Regular_size);
        sem_.cargar(uif::SemiBold_glifos, uif::SemiBold_n, uif::SemiBold_kern, uif::SemiBold_nk, uif::SemiBold_datos, uif::SemiBold_asc, uif::SemiBold_size);
    }
    void tamano(int w, int h) { if (w != lz_.w || h != lz_.h) { lz_.tamano(w, h); sucio_ = true; } }
    int ancho() const { return lz_.w; }
    int alto() const { return lz_.h; }
    void cargando(bool v) { if (cargando_ != v) { cargando_ = v; sucio_ = true; } if (v) error_.clear(); }
    bool esta_cargando() const { return cargando_; }
    void error(const std::string& m) { error_ = m; cargando_ = false; sucio_ = true; }
    void tiempo(double t) { if (cargando_) { t_ = t; sucio_ = true; } }
    void raton(int x, int y) { const int h = zona(x, y); if (h != hover_) { hover_ = h; sucio_ = true; } }
    Accion clic(int x, int y) {
        if (cargando_) return Accion::Nada;
        const int z = zona(x, y); if (z < 0) return Accion::Nada;
        foco_ = z; sucio_ = true; return z == 0 ? Accion::Cargar : Accion::Salir;
    }
    Accion tecla(Tecla k) {
        if (cargando_) return Accion::Nada;
        switch (k) {
            case Tecla::Arriba: case Tecla::Izquierda: case Tecla::Abajo: case Tecla::Derecha: foco_ = 1 - foco_; sucio_ = true; return Accion::Nada;
            case Tecla::Aceptar: return foco_ == 0 ? Accion::Cargar : Accion::Salir;
            case Tecla::Atras: return Accion::Salir;
        }
        return Accion::Nada;
    }
    bool sucio() const { return sucio_; }
    const uint32_t* dibujar() { if (sucio_) pintar(); sucio_ = false; return lz_.px.data(); }

private:
    Letra reg_, sem_; Lienzo lz_;
    bool sucio_ = true, cargando_ = false; int hover_ = -1, foco_ = 0; double t_ = 0; std::string error_;
    std::array<std::array<float, 4>, 2> botones_{};   // x, y, w, h

    float esc() const { return std::max(0.55f, std::min(lz_.w / 1200.f, lz_.h / 675.f)); }
    int zona(int x, int y) const {
        for (int i = 0; i < 2; ++i) { const auto& b = botones_[size_t(i)]; if (x >= b[0] && x < b[0] + b[2] && y >= b[1] && y < b[1] + b[3]) return i; }
        return -1;
    }
    void pintar() {
        auto& L = lz_; const float s = esc(); const Textos& T = textos(idioma);
        // Fondo: degradado oscuro y dos halos suaves (azul y ambar).
        for (int y = 0; y < L.h; ++y) {
            const float t = float(y) / std::max(1, L.h - 1);
            const uint32_t r = uint32_t(15 - 5 * t), g = uint32_t(17 - 5 * t), b = uint32_t(24 - 7 * t);
            const uint32_t c = 0xff000000u | r << 16 | g << 8 | b;
            std::fill(L.px.begin() + size_t(y) * L.w, L.px.begin() + size_t(y + 1) * L.w, c);
        }
        L.halo(L.w * 0.18f, L.h * 0.05f, 520 * s, 0x2f6bff, 0.13f);
        L.halo(L.w * 0.86f, L.h * 1.02f, 560 * s, 0xff8a3d, 0.09f);

        // Tarjeta central.
        const float cw = std::min(560 * s, L.w - 32.f), pad0 = 40 * s;
        const size_t n_par = L.lineas(reg_, T.cuerpo, 15.5f * s, cw - 2 * pad0).size();
        const size_t n_err = error_.empty() ? 1 : L.lineas(reg_, error_, 14 * s, cw - 2 * pad0 - 28 * s).size();
        const float ch = pad0 + 52 * s + 30 * s + n_par * 24 * s + 22 * s + 30 * s + 30 * s + 46 * s + 26 * s + 16 * s + (n_err - 1) * 20 * s + 30 * s;
        const float cx = (L.w - cw) / 2, cy = std::max(16.f, (L.h - ch) / 2 - 14 * s);
        L.sombra(cx, cy + 10 * s, cw, ch, 22 * s, 46 * s, 0.38f);
        L.rrect(cx, cy, cw, ch, 22 * s, 0x151922);
        L.rrect(cx, cy, cw, ch, 22 * s, 0x262c3b, 1, 1.0f);

        const float pad = 40 * s; float y = cy + pad;
        // Titulo (sin insignia ni icono).
        L.texto(sem_, T.titulo, cx + pad, y + 28 * s, 29 * s, 0xf2f4f8);
        L.texto(reg_, T.version, cx + pad, y + 52 * s, 14 * s, 0x8a93a6);
        y += 52 * s + 30 * s;

        // Parrafo.
        const float tam = 15.5f * s, interl = 24 * s;
        for (const auto& l : L.lineas(reg_, T.cuerpo, tam, cw - 2 * pad)) { y += interl; L.texto(reg_, l, cx + pad, y, tam, 0xc4cad6); }
        y += 22 * s;

        // Requisito en una pastilla.
        const float rt = 13 * s, rw = L.medir(reg_, T.requisito, rt) + 28 * s, rh = 30 * s;
        L.rrect(cx + pad, y, rw, rh, rh / 2, 0x1c2230);
        L.rrect(cx + pad, y, rw, rh, rh / 2, 0x2a3347, 1, 1.0f);
        L.texto(reg_, T.requisito, cx + pad + 14 * s, y + rh / 2 + 4.6f * s, rt, 0xa9bbdd);
        y += rh + 30 * s;

        // Botones.
        const float bh = 46 * s, bw = std::max(190 * s, L.medir(sem_, T.cargar, 15.5f * s) + 64 * s);
        const float bx = cx + pad, by = y;
        botones_[0] = {bx, by, bw, bh};
        const bool h0 = hover_ == 0 && !cargando_, f0 = foco_ == 0;
        if (f0) L.rrect(bx - 4 * s, by - 4 * s, bw + 8 * s, bh + 8 * s, 15 * s, 0x5b8cff, 0.35f, 2.0f * s);
        for (int i = 0; i < int(bh); ++i) {
            const float t = i / bh;
            uint32_t r = uint32_t(62 - 12 * t), g = uint32_t(124 - 22 * t), b = uint32_t(255 - 20 * t);
            if (h0) { r = std::min(255u, r + 18); g = std::min(255u, g + 18); b = std::min(255u, b + 0); }
            if (cargando_) { r = r * 6 / 10; g = g * 6 / 10; b = b * 6 / 10; }
            const float d0 = by + i;
            for (int xx = int(bx); xx < int(bx + bw) + 1; ++xx) {
                const float d = Lienzo::sdf_rrect(xx + .5f, d0 + .5f, bx, by, bw, bh, 12 * s);
                const float cov = std::clamp(.5f - d, 0.f, 1.f);
                if (cov > 0) L.punto(xx, int(d0), 0xff000000u | r << 16 | g << 8 | b, cov);
            }
        }
        const float lt = 15.5f * s, lw = L.medir(sem_, T.cargar, lt);
        L.texto(sem_, T.cargar, bx + (bw - lw) / 2, by + bh / 2 + 5.6f * s, lt, 0xffffff, cargando_ ? 0.6f : 1.f);

        const float sw = L.medir(reg_, T.salir, lt) + 40 * s, sx = bx + bw + 14 * s;
        botones_[1] = {sx, by, sw, bh};
        const bool h1 = hover_ == 1 && !cargando_, f1 = foco_ == 1;
        if (h1 || f1) L.rrect(sx, by, sw, bh, 12 * s, 0x222838, 1);
        if (f1) L.rrect(sx - 4 * s, by - 4 * s, sw + 8 * s, bh + 8 * s, 15 * s, 0x5b8cff, 0.35f, 2.0f * s);
        L.texto(reg_, T.salir, sx + 20 * s, by + bh / 2 + 5.6f * s, lt, (h1 || f1) ? 0xd9dee8 : 0x8a93a6, cargando_ ? 0.5f : 1.f);

        // Estado: cargando o error.
        y = by + bh + 26 * s;
        if (cargando_) {
            const float r = 7.5f * s;
            L.arco(cx + pad + r, y + r - 2 * s, r, 2.2f * s, float(t_ * 5.5), 4.4f, 0x7fa6ff, 1);
            L.texto(reg_, T.cargando, cx + pad + 2 * r + 12 * s, y + r + 3 * s, 14 * s, 0xaeb6c6);
        } else if (!error_.empty()) {
            const float r = 8 * s;
            L.rrect(cx + pad, y - 2 * s, 2 * r, 2 * r, r, 0xff6b6b, 0.95f);
            L.texto(sem_, "!", cx + pad + r - 2.2f * s, y + r + 3.6f * s, 12 * s, 0x151922);
            float yy = y + r + 3.6f * s;
            for (const auto& l : L.lineas(reg_, error_, 14 * s, cw - 2 * pad - 2 * r - 12 * s)) { L.texto(reg_, l, cx + pad + 2 * r + 12 * s, yy, 14 * s, 0xff9a9a); yy += 20 * s; }
        }

        // Pie.
        const float pt = 12.5f * s;
        auto pie = L.lineas(reg_, T.pie, pt, std::min(L.w - 48.f, 760 * s));
        float py = L.h - 22 * s - (pie.size() - 1) * 18 * s;
        for (const auto& l : pie) { L.texto(reg_, l, (L.w - L.medir(reg_, l, pt)) / 2, py, pt, 0x5d6578); py += 18 * s; }
    }
};

}  // namespace bienv
