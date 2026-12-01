// IE1-NTR: the 3D drawn on the GPU by melonDS's ComputeRenderer (runtime/vendor/melonds,
// GPL-3.0-or-later). gpu3d.cpp hands over the polygons of a frame as the geometry engine
// left them (clip-space positions, colors, texture coordinates, attributes) together with
// the 3D registers and texture VRAM of that frame; this module projects them the way melonDS
// does, renders them with compute shaders at the chosen scale and reads the picture back
// into the same color/alpha planes the CPU rasterizer fills.
#pragma once

#include <cstdint>
#include <vector>

namespace ntr {

struct GlVertex {
    int32_t clip[4];  // x, y, z, w in clip space (20.12), after clipping
    float color[3];   // 0..31
    float s, t;       // texel units
};

struct GlPoly {
    GlVertex v[10];
    int count = 0;
    uint32_t attr = 0, tex = 0, pal = 0;
    bool translucent = false;
    bool wbuffer = false;
    uint8_t vp[4] = {0, 0, 255, 191};  // VIEWPORT x1, y1, x2, y2 when the polygon was submitted
};

struct GlFrame {
    std::vector<GlPoly> polys;   // in drawing order (opaque, then translucent; sorted)
    uint8_t io[0x400] = {};      // 0x04000000-0x040003FF as the frame started rendering
    std::vector<uint8_t> tex;    // texture VRAM, 512 KiB
    std::vector<uint8_t> pal;    // texture palette VRAM, 128 KiB
    int scale = 1;
};

// Main thread, once: hidden window and OpenGL 4.3 context. False: no GPU 3D on this PC.
bool gl3d_create();
// Render thread, once, before the first frame: makes the context current there, loads
// OpenGL and compiles the shaders. False: no GPU 3D (the reason is in the log).
bool gl3d_start_on_this_thread();
// Render thread: draws `f` and writes 256*scale x 192*scale pixels (BGR555, alpha 0-31).
bool gl3d_render(const GlFrame& f, uint16_t* color, uint8_t* alpha);
// Largest scale the GPU path draws (the CPU rasterizer goes further, slowly).
constexpr int kGl3dMaxScale = 8;

}  // namespace ntr
