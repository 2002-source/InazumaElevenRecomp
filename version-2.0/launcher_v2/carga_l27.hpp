// ============================================================================
//  IE1-NTR L27: pantalla de carga con barra (descargas, instalacion, compilacion).
//  Mismo estilo que la bienvenida (L17). Sin SDL: lanzador.cpp sube el bufer.
//  frac < 0 = barra indeterminada (no se conoce el total).
// ============================================================================
#pragma once
#include "bienvenida.hpp"

namespace bienv {

struct EstadoCarga {
    std::string titulo;    // "Preparando el juego"
    std::string paso;      // "Paso 4 de 5 · Compilando"
    std::string detalle;   // "132 / 190 MB"
    float frac = -1.f;     // 0..1, o -1 si no se sabe
};

class Carga {
public:
    Carga() {
        reg_.cargar(uif::Regular_glifos, uif::Regular_n, uif::Regular_kern, uif::Regular_nk, uif::Regular_datos, uif::Regular_asc, uif::Regular_size);
        sem_.cargar(uif::SemiBold_glifos, uif::SemiBold_n, uif::SemiBold_kern, uif::SemiBold_nk, uif::SemiBold_datos, uif::SemiBold_asc, uif::SemiBold_size);
    }
    std::string pie = "No cierres esta ventana.";
    void tamano(int w, int h) { if (w != lz_.w || h != lz_.h) lz_.tamano(w, h); }
    int ancho() const { return lz_.w; }
    int alto() const { return lz_.h; }
    // Dibuja siempre (hay spinner): t = segundos desde el inicio.
    const uint32_t* dibujar(const EstadoCarga& e, double t) { pintar(e, t); return lz_.px.data(); }

private:
    Letra reg_, sem_; Lienzo lz_;
    float esc() const { return std::max(0.55f, std::min(lz_.w / 1200.f, lz_.h / 675.f)); }
    static std::string porcentaje(float f) { return std::to_string(int(std::clamp(f, 0.f, 1.f) * 100.f + 0.5f)) + " %"; }

    void pintar(const EstadoCarga& e, double t) {
        auto& L = lz_; const float s = esc();
        for (int y = 0; y < L.h; ++y) {
            const float k = float(y) / std::max(1, L.h - 1);
            const uint32_t r = uint32_t(15 - 5 * k), g = uint32_t(17 - 5 * k), b = uint32_t(24 - 7 * k);
            std::fill(L.px.begin() + size_t(y) * L.w, L.px.begin() + size_t(y + 1) * L.w, 0xff000000u | r << 16 | g << 8 | b);
        }
        L.halo(L.w * 0.18f, L.h * 0.05f, 520 * s, 0x2f6bff, 0.13f);
        L.halo(L.w * 0.86f, L.h * 1.02f, 560 * s, 0xff8a3d, 0.09f);

        const float cw = std::min(560 * s, L.w - 32.f), pad = 40 * s;
        const float ch = pad + 34 * s + 30 * s + 24 * s + 26 * s + 14 * s + 24 * s + 30 * s;
        const float cx = (L.w - cw) / 2, cy = std::max(16.f, (L.h - ch) / 2 - 14 * s);
        L.sombra(cx, cy + 10 * s, cw, ch, 22 * s, 46 * s, 0.38f);
        L.rrect(cx, cy, cw, ch, 22 * s, 0x151922);
        L.rrect(cx, cy, cw, ch, 22 * s, 0x262c3b, 1, 1.0f);

        float y = cy + pad;
        L.texto(sem_, e.titulo, cx + pad, y + 24 * s, 26 * s, 0xf2f4f8);
        y += 34 * s + 12 * s;
        // Spinner + paso.
        const float r = 7.5f * s;
        L.arco(cx + pad + r, y + r + 2 * s, r, 2.2f * s, float(t * 5.5), 4.4f, 0x7fa6ff, 1);
        L.texto(reg_, e.paso, cx + pad + 2 * r + 12 * s, y + r + 7 * s, 15 * s, 0xc4cad6);
        y += 24 * s + 18 * s;
        // Barra.
        const float bw = cw - 2 * pad, bh = 10 * s, bx = cx + pad;
        L.rrect(bx, y, bw, bh, bh / 2, 0x222838);
        if (e.frac >= 0) {
            const float f = std::clamp(e.frac, 0.f, 1.f), fw = std::max(bh, bw * f);
            if (f > 0) L.rrect(bx, y, fw, bh, bh / 2, 0x5b8cff);
        } else {
            const float seg = bw * 0.28f, ciclo = bw + seg, p = std::fmod(float(t) * bw * 0.55f, ciclo) - seg;
            const float x0 = std::max(0.f, p), x1 = std::min(bw, p + seg);
            if (x1 - x0 > bh) L.rrect(bx + x0, y, x1 - x0, bh, bh / 2, 0x5b8cff);
        }
        y += bh + 20 * s;
        // Detalle (izquierda) y porcentaje (derecha).
        const float dt = 13.5f * s;
        L.texto(reg_, e.detalle, bx, y, dt, 0x8a93a6);
        if (e.frac >= 0) { const std::string p = porcentaje(e.frac); L.texto(sem_, p, bx + bw - L.medir(sem_, p, dt), y, dt, 0xaeb6c6); }

        const float pt = 12.5f * s;
        L.texto(reg_, pie, (L.w - L.medir(reg_, pie, pt)) / 2, L.h - 22 * s, pt, 0x5d6578);
    }
};

}  // namespace bienv
