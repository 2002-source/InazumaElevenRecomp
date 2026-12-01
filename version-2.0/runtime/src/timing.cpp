#include <chrono>
#include <vector>
#include <unordered_map>
#include <string>
#include <cstdlib>
#include <cstdio>
#include <algorithm>
// Emulated time: ARM9 bus cycles (33.514 MHz), the LCD scanline counter and the four
// hardware timers. Generated code only advances time through poll() and HLE waits, so
// these values are approximate but monotonic. Line starts drive the 2D engines
// (gpu2d.cpp), and the start of VBlank presents the frame and runs the ARM7 per-frame work.
#include "pxi.h"
#include "runtime.h"

namespace ntr {

void gpu3d_vblank();   // IE1-NTR G2 (gpu3d.cpp): SWAP_BUFFERS taken at VBlank, as on the hardware
void io_dma_vblank();  // IE1-NTR G2 (io.cpp): VBlank DMAs, only with IE1_DMA_VBLANK=1

namespace {

constexpr uint32_t kCyclesPerLine = 2130;  // 355 dots * 6 cycles
constexpr uint32_t kLines = 263;
constexpr uint32_t kHDrawCycles = 1536;    // 256 dots * 6 cycles
constexpr int32_t kPollBudget = 64;        // backward branches between polls
// Emulated cycles charged per poll (64 backward branches). IE1-NTR: IE1_CICLOS_POLL changes it.
uint32_t cycles_per_poll() {
    static const uint32_t v = [] {
        const char* e = std::getenv("IE1_CICLOS_POLL");
        long n = e ? std::strtol(e, nullptr, 10) : 0;
        return n >= 16 && n <= 4096 ? uint32_t(n) : 512u;
    }();
    return v;
}

// IE1-NTR: frames where the game was still busy when VBlank came (it never halted to
// wait for it since the previous one). Logged with the loops it spent that frame in.
struct Ritmo {
    bool idle = false;
    uint64_t frames = 0, overruns = 0, window = 0, streak = 0, logged = 0;
    std::unordered_map<uint32_t, uint32_t> pcs;
};
Ritmo g_ritmo;

void ritmo_vblank() {
    Ritmo& r = g_ritmo;
    r.frames++;
    if (!r.idle) {
        r.overruns++;
        r.window++;
        r.streak++;
        if (r.logged < 3000) {
            r.logged++;
            std::vector<std::pair<uint32_t, uint32_t>> v;
            for (auto& [a, n] : r.pcs) v.push_back({n, a});
            std::sort(v.rbegin(), v.rend());
            std::string line;
            for (size_t i = 0; i < v.size() && i < 4; i++) {
                char buf[32];
                std::snprintf(buf, sizeof buf, " %08X:%u", v[i].second, v[i].first);
                line += buf;
            }
            NTR_LOG("[ritmo] VBlank %llu: el juego no llego a esperar (%llu seguidas); bucles:%s\n",
                    (unsigned long long)r.frames, (unsigned long long)r.streak, line.c_str());
        }
    } else {
        r.streak = 0;
    }
    if (r.frames % 600 == 0) {
        NTR_LOG("[ritmo] ultimas 600 VBlank: %llu sin espera (ciclos por bucle %u)\n",
                (unsigned long long)r.window, cycles_per_poll());
        r.window = 0;
    }
    r.idle = false;
    r.pcs.clear();
}

constexpr uint32_t IRQ_VBLANK = 1u << 0, IRQ_HBLANK = 1u << 1, IRQ_VCOUNT = 1u << 2, IRQ_TIMER0 = 1u << 3;

uint64_t g_cycles = 0;

struct Timer {
    uint16_t reload = 0;
    uint16_t ctrl = 0;
    uint64_t start = 0;     // cycle when the counter last held `base`
    uint32_t base = 0;
};
Timer g_timers[4];

uint32_t io16(uint32_t addr) {
    uint32_t off = addr - 0x04000000;
    return memory().io[off] | memory().io[off + 1] << 8;
}

uint32_t prescale(uint16_t ctrl) {
    static const uint32_t kShift[4] = {0, 6, 8, 10};
    return kShift[ctrl & 3];
}

// Ticks of timer i since `start`, ignoring count-up (cascade) timers.
uint64_t timer_ticks(const Timer& t, uint64_t now) { return (now - t.start) >> prescale(t.ctrl); }

void advance_timers(uint64_t now) {
    for (int i = 0; i < 4; i++) {
        Timer& t = g_timers[i];
        if (!(t.ctrl & 0x80) || (t.ctrl & 0x04)) continue;
        uint64_t total = t.base + timer_ticks(t, now);
        if (total < 0x10000) continue;
        uint32_t period = 0x10000 - t.reload;
        uint64_t over = total - 0x10000;
        t.base = t.reload + uint32_t(over % period);
        t.start = now - ((now - t.start) & ((1u << prescale(t.ctrl)) - 1));
        if (t.ctrl & 0x40) raise_irq(IRQ_TIMER0 << i);
    }
}

}  // namespace

uint64_t now_cycles() { return g_cycles; }

uint32_t current_vcount() { return uint32_t((g_cycles / kCyclesPerLine) % kLines); }

bool in_hblank() { return g_cycles % kCyclesPerLine >= kHDrawCycles; }

void raise_irq(uint32_t bits) {
    uint8_t* p = memory().io.data() + 0x214;
    store32(p, load32(p) | bits);
}

// IE1-NTR: where the time of each frame goes (IE1_PERF=1 logs it every second).
namespace {
struct Perf {
    uint64_t d3 = 0, d2 = 0, vb = 0, sleep = 0, start = 0, frames = 0;
};
Perf g_perf;
uint64_t perf_now() {
    return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(
                        std::chrono::steady_clock::now().time_since_epoch()).count());
}
}  // namespace

void perf_add_sleep(uint64_t ns) { g_perf.sleep += ns; }

void perf_frame() {
    static const bool on = std::getenv("IE1_PERF") != nullptr;
    if (!on) return;
    uint64_t now = perf_now();
    if (!g_perf.start) {
        g_perf = Perf{};
        g_perf.start = now;
        return;
    }
    g_perf.frames++;
    uint64_t wall = now - g_perf.start;
    if (wall < 1000000000ull) return;
    double f = double(g_perf.frames);
    double total = wall / 1e6 / f;
    double sleep = g_perf.sleep / 1e6 / f;
    double d3 = g_perf.d3 / 1e6 / f, d2 = g_perf.d2 / 1e6 / f;
    double vb = g_perf.vb / 1e6 / f - sleep;  // composition + window, without the wait
    double game = total - sleep - d3 - d2 - vb;
    NTR_LOG("[ie1perf] %.0f fps | por fotograma: juego %.1f ms, 3D %.1f ms, 2D %.1f ms, "
            "composicion+ventana %.1f ms, espera %.1f ms\n",
            f * 1e9 / wall, game, d3, d2, vb, sleep);
    g_perf = Perf{};
    g_perf.start = now;
}

void advance_time(uint64_t cycles) {
    uint64_t start = g_cycles;
    uint64_t end = g_cycles + cycles;
    uint32_t dispstat = io16(0x04000004);
    uint32_t vmatch = ((dispstat >> 8) & 0xFF) | ((dispstat & 0x80) << 1);
    // Edges crossed in (start, end]: line starts (VBlank, VCount match) and HBlank starts.
    for (uint64_t line = start / kCyclesPerLine; line * kCyclesPerLine <= end; line++) {
        uint64_t line_start = line * kCyclesPerLine;
        uint32_t v = uint32_t(line % kLines);
        if (line_start > start) {
            if (v == 0) {
                uint64_t t = perf_now();
                gpu3d_frame_start();  // the 3D frame drawn as the hardware does, for this frame
                g_perf.d3 += perf_now() - t;
            }
            if (v < 192) {
                uint64_t t = perf_now();
                gpu_render_line(v);
                g_perf.d2 += perf_now() - t;
            }
            gpu3d_irq_check();
            if (v == 192) {
                ritmo_vblank();
                gpu3d_vblank();  // IE1-NTR G2
                uint64_t t = perf_now();
                gpu_vblank();
                arm7_vblank();
                sound_vblank();
                io_dma_vblank();  // IE1-NTR G2: before the VBlank IRQ, as DMA has the bus first
                g_perf.vb += perf_now() - t;
                if (dispstat & 0x08) raise_irq(IRQ_VBLANK);
            }
            if (v == vmatch && (dispstat & 0x20)) raise_irq(IRQ_VCOUNT);
        }
        uint64_t hblank = line_start + kHDrawCycles;
        if (hblank > start && hblank <= end && (dispstat & 0x10)) raise_irq(IRQ_HBLANK);
    }
    g_cycles = end;
    advance_timers(end);
    sound_advance();
}

uint64_t cycles_to_next_line() { return kCyclesPerLine - g_cycles % kCyclesPerLine; }

uint16_t timer_read_counter(int i) {
    advance_timers(g_cycles);
    const Timer& t = g_timers[i];
    if (!(t.ctrl & 0x80) || (t.ctrl & 0x04)) return uint16_t(t.base);
    return uint16_t(t.base + timer_ticks(t, g_cycles));
}

void timer_write(int i, uint16_t reload, uint16_t ctrl) {
    Timer& t = g_timers[i];
    advance_timers(g_cycles);
    bool was_running = t.ctrl & 0x80;
    if (was_running) t.base = timer_read_counter(i);
    t.reload = reload;
    if (!was_running && (ctrl & 0x80)) t.base = reload;  // starting reloads the counter
    t.ctrl = ctrl;
    t.start = g_cycles;
}

void timing_state(StateIo& io) {
    io.section("TIME");
    io.value(g_cycles);
    io.value(g_timers);
}

namespace {
// IE1-NTR: where the game spends its polls (loops). Logged every ~3 s with IE1_DONDE=1.
struct Donde {
    bool on = std::getenv("IE1_DONDE") != nullptr;
    std::unordered_map<uint32_t, uint64_t> count;
    uint64_t total = 0;
};
Donde& donde() {
    static Donde d;
    return d;
}
}  // namespace

namespace {
constexpr uint32_t kPollRing = 16;
uint32_t g_poll_ring[kPollRing];
uint32_t g_poll_count = 0;
}  // namespace

void dump_recent_polls() {
    uint32_t n = g_poll_count < kPollRing ? g_poll_count : kPollRing;
    std::string line;
    for (uint32_t i = g_poll_count - n; i < g_poll_count; i++) {
        char buf[16];
        std::snprintf(buf, sizeof buf, " %08X", g_poll_ring[i % kPollRing]);
        line += buf;
    }
    NTR_LOG("[ie1] últimos bucles:%s\n", line.c_str());
}

void ritmo_idle() { g_ritmo.idle = true; }

void poll_at(Cpu& c, uint32_t pc) {
    g_poll_ring[g_poll_count++ % kPollRing] = pc;
    g_ritmo.pcs[pc]++;
    Donde& d = donde();
    if (d.on) {
        d.count[pc]++;
        if (++d.total >= 200000) {
            std::vector<std::pair<uint64_t, uint32_t>> v;
            for (auto& [a, n] : d.count) v.push_back({n, a});
            std::sort(v.rbegin(), v.rend());
            std::string line;
            for (size_t i = 0; i < v.size() && i < 8; i++) {
                char buf[48];
                std::snprintf(buf, sizeof buf, " %08X:%llu", v[i].second, (unsigned long long)v[i].first);
                line += buf;
            }
            NTR_LOG("[donde] bucles:%s\n", line.c_str());
            d.count.clear();
            d.total = 0;
        }
    }
    poll(c);
}

void poll(Cpu& c) {
    c.budget = kPollBudget;
    advance_time(cycles_per_poll());
    check_interrupts(c);
    if (g_savestate_pending) savestate_poll();
}

}  // namespace ntr
