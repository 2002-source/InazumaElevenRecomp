// IE1-NTR: 3D on the GPU with melonDS's ComputeRenderer. See gpu3d_gl.h.
//
// This file links the IE3 engine (MIT) with the vendored melonDS renderer
// (GPL-3.0-or-later, runtime/vendor/melonds, taken from the ndsrecomp runner of the IE1
// project with its patches); the combined program is distributed under the GPL-3.0.
// The melonDS::NDS / GPU / Platform shims below supply what the vendored units consume.
#include "gpu3d_gl.h"

#include <SDL3/SDL.h>

#include <algorithm>
#include <cmath>
#include <condition_variable>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <memory>
#include <mutex>
#include <thread>

#include "GPU.h"
#include "GPU3D.h"
#include "GPU3D_Compute.h"
#include "NDS.h"
#include "Platform.h"
#include "runtime.h"

// --- melonDS shims ---------------------------------------------------------------------
namespace {
const uint8_t* g_frame_tex = nullptr;  // VRAM of the frame being rendered (GlFrame)
const uint8_t* g_frame_pal = nullptr;
}  // namespace

namespace melonDS {

// The geometry engine of the vendored GPU3D is not used (the IE3 engine's one is): these
// are only here because GPU3D.cpp is linked for the render state it holds.
void NDS::SetIRQ(u32, u32) {}
void NDS::ClearIRQ(u32, u32) {}
void NDS::CheckDMAs(u32, u32) {}
void NDS::GXFIFOStall() {}
void NDS::GXFIFOUnstall() {}
void NDS::RegisterEventFuncs(u32, void*, const std::initializer_list<EventFunc>&) {}
void NDS::UnregisterEventFuncs(u32) {}
void NDS::ScheduleEvent(u32, bool, s32, u32, u32) {}
void NDS::CancelEvent(u32) {}

// The texture cache asks for the texture VRAM: the copy taken when the frame started
// rendering. Chunks that changed are reported, as melonDS's dirty tracking would.
template <size_t N>
static bool coherent(u8* flat, const uint8_t* fresh, NonStupidBitField<N / VRAMDirtyGranularity>& dirty) {
    if (!fresh) return false;
    bool changed = false;
    for (size_t off = 0; off < N; off += VRAMDirtyGranularity) {
        if (std::memcmp(fresh + off, flat + off, VRAMDirtyGranularity) == 0) continue;
        dirty[u32(off / VRAMDirtyGranularity)] = true;
        std::memcpy(flat + off, fresh + off, VRAMDirtyGranularity);
        changed = true;
    }
    return changed;
}

bool GPU::MakeVRAMFlat_TextureCoherent(NonStupidBitField<512 * 1024 / VRAMDirtyGranularity>& dirty) noexcept {
    return coherent<512 * 1024>(VRAMFlat_Texture, g_frame_tex, dirty);
}

bool GPU::MakeVRAMFlat_TexPalCoherent(NonStupidBitField<128 * 1024 / VRAMDirtyGranularity>& dirty) noexcept {
    return coherent<128 * 1024>(VRAMFlat_TexPal, g_frame_pal, dirty);
}

namespace Platform {

void Log(LogLevel level, const char* fmt, ...) {
    if (level == Debug) return;
    char buf[1024];
    va_list ap;
    va_start(ap, fmt);
    std::vsnprintf(buf, sizeof buf, fmt, ap);
    va_end(ap);
    NTR_LOG("[gl3d] melonDS: %s%s", buf, buf[0] && buf[std::strlen(buf) - 1] == '\n' ? "" : "\n");
}

struct Thread {
    std::thread t;
};
Thread* Thread_Create(std::function<void()> func) { return new Thread{std::thread(std::move(func))}; }
void Thread_Wait(Thread* t) {
    if (t && t->t.joinable()) t->t.join();
}
void Thread_Free(Thread* t) {
    if (t && t->t.joinable()) t->t.detach();
    delete t;
}

struct Semaphore {
    std::mutex m;
    std::condition_variable cv;
    int count = 0;
};
Semaphore* Semaphore_Create() { return new Semaphore; }
void Semaphore_Free(Semaphore* s) { delete s; }
void Semaphore_Reset(Semaphore* s) {
    std::lock_guard lock(s->m);
    s->count = 0;
}
void Semaphore_Wait(Semaphore* s) {
    std::unique_lock lock(s->m);
    s->cv.wait(lock, [s] { return s->count > 0; });
    s->count--;
}
void Semaphore_Post(Semaphore* s, int count) {
    {
        std::lock_guard lock(s->m);
        s->count += count;
    }
    s->cv.notify_all();
}

}  // namespace Platform
}  // namespace melonDS

// --- the GPU path ----------------------------------------------------------------------
namespace ntr {

namespace {

SDL_Window* g_window = nullptr;
SDL_GLContext g_context = nullptr;
std::unique_ptr<melonDS::NDS> g_nds;
std::unique_ptr<melonDS::ComputeRenderer> g_renderer;
int g_scale = 0;
std::vector<melonDS::Vertex> g_vertices;
std::vector<melonDS::Polygon> g_polygons;
std::vector<uint8_t> g_readback;

uint16_t r16(const uint8_t* io, uint32_t a) { return uint16_t(io[a] | io[a + 1] << 8); }
uint32_t r32(const uint8_t* io, uint32_t a) { return uint32_t(r16(io, a)) | uint32_t(r16(io, a + 2)) << 16; }

// melonDS GPU3D::ProjectVertex for a 256-wide render, from the VIEWPORT of the polygon.
void project(const uint8_t* vp, melonDS::Vertex& v) {
    using melonDS::u32;
    using melonDS::s32;
    using melonDS::s64;
    u32 v0 = vp[0], v1 = (191 - vp[1]) & 0xFF, v2 = vp[2], v3 = (191 - vp[3]) & 0xFF;
    u32 vw = (v2 - v0 + 1) & 0x1FF, vh = (v1 - v3 + 1) & 0xFF;
    v.Position[3] &= 0x00FFFFFF;
    u32 w = u32(v.Position[3]);
    u32 posX = 0, posY = 0;
    if (w != 0) {
        posX = u32(v.Position[0]) + w;
        posY = u32(-v.Position[1]) + w;
        u32 den = w;
        if (w > 0xFFFF) {
            posX >>= 1;
            posY >>= 1;
            den >>= 1;
        }
        den <<= 1;
        posX = ((posX * vw) / den) + v0;
        posY = ((posY * vh) / den) + v3;
    }
    v.FinalPosition[0] = s32(posX & 0x1FF);
    v.FinalPosition[1] = s32(posY & 0xFF);
    v.HiresPosition[0] = v.HiresPosition[1] = 0;
    if (w != 0) {
        s64 hx = ((((s64)(v.Position[0] + s32(w)) * vw) << 4) / (((s64)w) << 1)) + (s64(v0) << 4);
        s64 hy = ((((s64)(-v.Position[1] + s32(w)) * vh) << 4) / (((s64)w) << 1)) + (s64(v3) << 4);
        v.HiresPosition[0] = s32(hx & 0x1FFF);
        v.HiresPosition[1] = s32(hy & 0xFFF);
    }
}

// melonDS GPU3D::SubmitPolygon, from the vertices the IE3 geometry engine clipped.
void build_polygon(const GlPoly& p, melonDS::Vertex* verts, melonDS::Polygon& poly) {
    using namespace melonDS;
    int n = std::clamp(p.count, 0, 10);
    poly = Polygon{};
    poly.NumVertices = u32(n);
    poly.Attr = p.attr;
    poly.TexParam = p.tex;
    poly.TexPalette = p.pal;
    poly.Translucent = p.translucent;
    poly.IsShadowMask = (p.attr & 0x3F000030) == 0x00000030;
    poly.IsShadow = (p.attr & 0x30) == 0x30 && !poly.IsShadowMask;
    poly.WBuffer = p.wbuffer;
    poly.Type = 0;
    for (int i = 0; i < n; i++) {
        const GlVertex& g = p.v[i];
        Vertex& v = verts[i];
        v = Vertex{};
        for (int k = 0; k < 4; k++) v.Position[k] = g.clip[k];
        for (int k = 0; k < 3; k++) {
            s32 c5 = std::clamp(s32(g.color[k]), 0, 31);
            v.Color[k] = c5 << 12;
            v.FinalColor[k] = c5 ? (c5 << 4) + 0xF : 0;
        }
        v.TexCoords[0] = s16(std::lround(g.s * 16.0f));
        v.TexCoords[1] = s16(std::lround(g.t * 16.0f));
        project(p.vp, v);
        poly.Vertices[i] = &v;
    }
    // Facing: the sign of the homogeneous determinant of three vertices (clipping keeps the
    // polygon in its plane, so any three non-collinear ones give the IE3 engine's answer).
    poly.FacingView = true;
    for (int i = 0; i + 2 < n; i++) {
        const int32_t *a = p.v[i].clip, *b = p.v[i + 1].clip, *c = p.v[i + 2].clip;
        double ax = double(a[0]) - b[0], ay = double(a[1]) - b[1], aw = double(a[3]) - b[3];
        double bx = double(c[0]) - b[0], by = double(c[1]) - b[1], bw = double(c[3]) - b[3];
        double nx = ay * bw - aw * by, ny = aw * bx - ax * bw, nw = ax * by - ay * bx;
        double dot = b[0] * nx + b[1] * ny + b[3] * nw;
        if (dot != 0) {
            poly.FacingView = dot <= 0;
            break;
        }
    }
    u32 vtop = 0, vbot = 0, wsize = 0;
    s32 ytop = 192, ybot = 0, xtop = 256, xbot = 0;
    for (int i = 0; i < n; i++) {
        const Vertex* v = poly.Vertices[i];
        if (v->FinalPosition[1] < ytop) {
            xtop = v->FinalPosition[0];
            ytop = v->FinalPosition[1];
            vtop = u32(i);
        }
        if (v->FinalPosition[1] > ybot || (v->FinalPosition[1] == ybot && v->FinalPosition[0] > xbot)) {
            xbot = v->FinalPosition[0];
            ybot = v->FinalPosition[1];
            vbot = u32(i);
        }
        u32 w = u32(v->Position[3]);
        if (w == 0) poly.Degenerate = true;
        while ((w >> wsize) && wsize < 32) wsize += 4;
    }
    poly.VTop = vtop;
    poly.VBottom = vbot;
    poly.YTop = ytop;
    poly.YBottom = ybot;
    poly.XTop = xtop;
    poly.XBottom = xbot;
    if (ybot > 192) poly.Degenerate = true;
    poly.SortKey = u32(ybot << 8 | ytop) | (poly.Translucent ? 0x10000 : 0);
    for (int i = 0; i < n; i++) {
        const Vertex* v = poly.Vertices[i];
        s32 w, wshifted;
        if (wsize < 16) {
            w = v->Position[3] << (16 - wsize);
            wshifted = w >> (16 - wsize);
        } else {
            w = v->Position[3] >> (wsize - 16);
            wshifted = w << (wsize - 16);
        }
        s32 z;
        if (p.wbuffer) z = wshifted;
        else if (v->Position[3]) z = s32(((((s64)v->Position[2] * 0x4000) / v->Position[3]) + 0x3FFF) * 0x200);
        else z = 0x7FFE00;
        poly.FinalZ[i] = std::clamp(z, 0, 0xFFFFFF);
        poly.FinalW[i] = w;
    }
}

void set_render_state(const uint8_t* io, melonDS::GPU3D& g) {
    uint32_t dispcnt = r16(io, 0x60) & 0x4FFF;
    g.RenderDispCnt = dispcnt;
    g.RenderAlphaRef = (dispcnt & 4) ? (io[0x340] & 0x1F) : 0;
    for (int i = 0; i < 8; i++) g.RenderEdgeTable[i] = r16(io, 0x330 + i * 2);
    for (int i = 0; i < 32; i++) g.RenderToonTable[i] = r16(io, 0x380 + i * 2);
    g.RenderFogColor = r32(io, 0x358);
    g.RenderFogOffset = (r16(io, 0x35C) & 0x7FFF) * 0x200;
    g.RenderFogShift = (dispcnt >> 8) & 0xF;
    uint8_t fog[32];
    for (int i = 0; i < 32; i++) fog[i] = io[0x360 + i] & 0x7F;
    g.RenderFogDensityTable[0] = fog[0];
    std::memcpy(&g.RenderFogDensityTable[1], fog, 32);
    g.RenderFogDensityTable[33] = fog[31];
    g.RenderClearAttr1 = r32(io, 0x350);
    g.RenderClearAttr2 = r32(io, 0x354);
    g.RenderFrameIdentical = false;
}

void* gl_proc(const char* name) { return reinterpret_cast<void*>(SDL_GL_GetProcAddress(name)); }

// The scale is baked into the shaders: changing it recompiles them (a second or two).
bool set_scale(int scale) {
    uint64_t t0 = SDL_GetTicks();
    while (glGetError() != GL_NO_ERROR) {
    }
    g_renderer->SetRenderSettings(scale, true);
    int current = 0, count = 0;
    while (g_renderer->NeedsShaderCompile()) g_renderer->ShaderCompileStep(current, count);
    if (GLenum e = glGetError(); e != GL_NO_ERROR) {
        NTR_LOG("[gl3d] OpenGL error %04X preparing the renderer at %dx\n", e, scale);
        return false;
    }
    g_scale = scale;
    NTR_LOG("[gl3d] compute renderer at %dx (%dx%d), %d shaders in %llu ms\n", scale, 256 * scale, 192 * scale, count,
            (unsigned long long)(SDL_GetTicks() - t0));
    return true;
}

}  // namespace

bool gl3d_create() {
    if (g_window) return true;
    SDL_GL_ResetAttributes();
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 4);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 3);
    SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_CORE);
    g_window = SDL_CreateWindow("IE1-NTR 3D", 64, 64, SDL_WINDOW_OPENGL | SDL_WINDOW_HIDDEN);
    if (!g_window) {
        NTR_LOG("[gl3d] no window for OpenGL: %s; the 3D stays on the CPU\n", SDL_GetError());
        SDL_GL_ResetAttributes();
        return false;
    }
    g_context = SDL_GL_CreateContext(g_window);
    SDL_GL_ResetAttributes();
    if (!g_context) {
        NTR_LOG("[gl3d] no OpenGL 4.3 context: %s; the 3D stays on the CPU\n", SDL_GetError());
        SDL_DestroyWindow(g_window);
        g_window = nullptr;
        return false;
    }
    SDL_GL_MakeCurrent(g_window, nullptr);  // the render thread takes it
    return true;
}

bool gl3d_start_on_this_thread() {
    if (!g_window || !g_context) return false;
    if (!SDL_GL_MakeCurrent(g_window, g_context)) {
        NTR_LOG("[gl3d] OpenGL context not usable on the render thread: %s\n", SDL_GetError());
        return false;
    }
    if (!gladLoadGLLoader(gl_proc)) {
        NTR_LOG("[gl3d] could not load the OpenGL functions\n");
        return false;
    }
    NTR_LOG("[gl3d] OpenGL %s, %s\n", reinterpret_cast<const char*>(glGetString(GL_VERSION)),
            reinterpret_cast<const char*>(glGetString(GL_RENDERER)));
    g_nds = std::make_unique<melonDS::NDS>();
    g_renderer = melonDS::ComputeRenderer::New();
    if (!g_renderer) {
        NTR_LOG("[gl3d] the compute renderer did not start (OpenGL 4.3 with compute shaders needed)\n");
        g_nds.reset();
        return false;
    }
    // As the ndsrecomp runner does: the width first (a shader constant), then the scale.
    g_renderer->SetRenderWidth(256);
    g_renderer->Reset(g_nds->GPU);
    if (!set_scale(2)) {
        g_renderer.reset();
        g_nds.reset();
        return false;
    }
    return true;
}

bool gl3d_render(const GlFrame& f, uint16_t* color, uint8_t* alpha) {
    if (!g_renderer) return false;
    int scale = std::clamp(f.scale, 1, kGl3dMaxScale);
    if (scale != g_scale && !set_scale(scale)) return false;
    melonDS::GPU3D& g3 = g_nds->GPU.GPU3D;

    size_t n = std::min<size_t>(f.polys.size(), 2048);
    if (g_vertices.size() < n * 10) g_vertices.resize(n * 10);
    if (g_polygons.size() < n) g_polygons.resize(n);
    for (size_t i = 0; i < n; i++) {
        build_polygon(f.polys[i], &g_vertices[i * 10], g_polygons[i]);
        g3.RenderPolygonRAM[i] = &g_polygons[i];
    }
    g3.RenderNumPolygons = melonDS::u32(n);
    set_render_state(f.io, g3);

    g_frame_tex = f.tex.size() >= 512 * 1024 ? f.tex.data() : nullptr;
    g_frame_pal = f.pal.size() >= 128 * 1024 ? f.pal.data() : nullptr;
    while (glGetError() != GL_NO_ERROR) {
    }
    g_renderer->RenderFrame(g_nds->GPU);
    g_frame_tex = g_frame_pal = nullptr;
    if (GLenum e = glGetError(); e != GL_NO_ERROR) {
        static int logged = 0;
        if (logged++ < 5) NTR_LOG("[gl3d] OpenGL error %04X drawing the 3D frame\n", e);
        while (glGetError() != GL_NO_ERROR) {
        }
    }

    // FinalFB: RGBA8 holding (blue6, green6, red6) / 63 and alpha5 / 31 (melonDS order).
    // The renderer leaves its own pixel-pack buffer bound: with it bound, glGetTexImage
    // would write into that buffer (too small: GL_INVALID_OPERATION) instead of memory.
    int w = 256 * scale, h = 192 * scale;
    g_readback.resize(size_t(w) * h * 4);
    glBindBuffer(GL_PIXEL_PACK_BUFFER, 0);
    glBindTexture(GL_TEXTURE_2D, g_renderer->GetHiResTexture());
    glPixelStorei(GL_PACK_ALIGNMENT, 4);
    glGetTexImage(GL_TEXTURE_2D, 0, GL_RGBA, GL_UNSIGNED_BYTE, g_readback.data());
    if (GLenum e = glGetError(); e != GL_NO_ERROR) {
        static int logged = 0;
        if (logged++ < 5) NTR_LOG("[gl3d] OpenGL error %04X reading the 3D frame back\n", e);
        return false;
    }
    const uint8_t* src = g_readback.data();
    for (size_t i = 0, total = size_t(w) * h; i < total; i++, src += 4) {
        uint32_t b6 = (uint32_t(src[0]) * 63 + 127) / 255;
        uint32_t g6 = (uint32_t(src[1]) * 63 + 127) / 255;
        uint32_t r6 = (uint32_t(src[2]) * 63 + 127) / 255;
        color[i] = uint16_t((r6 >> 1) | (g6 >> 1) << 5 | (b6 >> 1) << 10);
        alpha[i] = uint8_t((uint32_t(src[3]) * 31 + 127) / 255);
    }
    return true;
}

}  // namespace ntr
