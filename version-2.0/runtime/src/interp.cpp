// ARMv5TE interpreter (ARM state) for code the static recompiler cannot express: hand-
// written assembly that jumps through computed addresses and "calls" by setting lr to a
// point further ahead before jumping. The recompiled model (bx lr = return from the host
// function) does not hold there, so such code runs instruction by instruction until it
// returns to the address that was in lr on entry.
#include "runtime.h"
#include <ntr/ie1_patch.h>
#include <algorithm>
#include <array>
#include <cstring>

namespace ntr {

namespace {

bool cond_pass(const Cpu& c, uint32_t cond) {
    switch (cond) {
        case 0x0: return c.z;
        case 0x1: return !c.z;
        case 0x2: return c.c;
        case 0x3: return !c.c;
        case 0x4: return c.n;
        case 0x5: return !c.n;
        case 0x6: return c.v;
        case 0x7: return !c.v;
        case 0x8: return c.c && !c.z;
        case 0x9: return !c.c || c.z;
        case 0xA: return c.n == c.v;
        case 0xB: return c.n != c.v;
        case 0xC: return !c.z && c.n == c.v;
        case 0xD: return c.z || c.n != c.v;
        default: return true;
    }
}

// Barrel shifter for register operands. `carry` receives the shifter carry-out.
uint32_t shift_imm(uint32_t v, uint32_t type, uint32_t amount, uint32_t& carry) {
    switch (type) {
        case 0:  // LSL
            if (amount == 0) return v;
            carry = (v >> (32 - amount)) & 1;
            return v << amount;
        case 1:  // LSR (#0 means #32)
            if (amount == 0) { carry = v >> 31; return 0; }
            carry = (v >> (amount - 1)) & 1;
            return v >> amount;
        case 2:  // ASR (#0 means #32)
            if (amount == 0) { carry = v >> 31; return uint32_t(int32_t(v) >> 31); }
            carry = (v >> (amount - 1)) & 1;
            return uint32_t(int32_t(v) >> amount);
        default:  // ROR (#0 means RRX)
            if (amount == 0) {
                uint32_t out = (carry << 31) | (v >> 1);
                carry = v & 1;
                return out;
            }
            carry = (v >> (amount - 1)) & 1;
            return ror32(v, amount);
    }
}

uint32_t shift_reg(uint32_t v, uint32_t type, uint32_t s, uint32_t& carry) {
    s &= 0xFF;
    if (s == 0) return v;
    switch (type) {
        case 0:
            if (s < 32) { carry = (v >> (32 - s)) & 1; return v << s; }
            carry = s == 32 ? (v & 1) : 0;
            return 0;
        case 1:
            if (s < 32) { carry = (v >> (s - 1)) & 1; return v >> s; }
            carry = s == 32 ? (v >> 31) : 0;
            return 0;
        case 2:
            if (s < 32) { carry = (v >> (s - 1)) & 1; return uint32_t(int32_t(v) >> s); }
            carry = v >> 31;
            return uint32_t(int32_t(v) >> 31);
        default:
            s &= 31;
            if (s == 0) { carry = v >> 31; return v; }
            carry = (v >> (s - 1)) & 1;
            return ror32(v, s);
    }
}

struct Interp {
    Cpu& c;
    uint32_t pc = 0;     // address of the instruction being executed
    uint32_t next = 0;   // where execution continues
    bool exit = false;
    bool mod = false;
    uint32_t rd32(uint32_t a){return mod?ie1_patch::read(a&~3u,4):ntr::rd32(a);}
    uint16_t rd16(uint32_t a){return mod?uint16_t(ie1_patch::read(a&~1u,2)):ntr::rd16(a);}
    uint8_t rd8(uint32_t a){return mod?uint8_t(ie1_patch::read(a,1)):ntr::rd8(a);}
    uint32_t ldr32(uint32_t a){return mod?ror32(rd32(a),8*(a&3)):ntr::ldr32(a);}
    void wr32(uint32_t a,uint32_t v){if(mod)ie1_patch::write(a&~3u,v,4);else ntr::wr32(a,v);}
    void wr16(uint32_t a,uint16_t v){if(mod)ie1_patch::write(a&~1u,v,2);else ntr::wr16(a,v);}
    void wr8(uint32_t a,uint8_t v){if(mod)ie1_patch::write(a,v,1);else ntr::wr8(a,v);}


    uint32_t reg(uint32_t n) const { return n == 15 ? pc + 8 : c.r[n]; }

    // Writes to pc branch; `interwork` lets bit 0 select Thumb (LDR/LDM/BX on ARMv5).
    void set_reg(uint32_t n, uint32_t v, bool interwork = false) {
        if (n != 15) {
            c.r[n] = v;
            return;
        }
        if (interwork && (v & 1)) { if(mod){next=v;return;} unhandled(c, pc, "interpreter: switch to Thumb"); }
        next = v & ~3u;
    }

    void data_processing(uint32_t op) {
        uint32_t opcode = (op >> 21) & 0xF, s = (op >> 20) & 1;
        uint32_t rn = (op >> 16) & 0xF, rd = (op >> 12) & 0xF;
        uint32_t carry = c.c;
        uint32_t b;
        uint32_t a;
        if (op & (1u << 25)) {
            uint32_t rot = ((op >> 8) & 0xF) * 2;
            b = ror32(op & 0xFF, rot);
            if (rot) carry = b >> 31;
            a = reg(rn);
        } else if (op & 0x10) {
            // Register-specified shift: pc reads as +12.
            uint32_t rm = op & 0xF;
            uint32_t vm = rm == 15 ? pc + 12 : c.r[rm];
            b = shift_reg(vm, (op >> 5) & 3, c.r[(op >> 8) & 0xF], carry);
            a = rn == 15 ? pc + 12 : c.r[rn];
        } else {
            b = shift_imm(reg(op & 0xF), (op >> 5) & 3, (op >> 7) & 0x1F, carry);
            a = reg(rn);
        }
        uint32_t res = 0;
        bool logical = false, write = true;
        switch (opcode) {
            case 0x0: res = a & b; logical = true; break;
            case 0x1: res = a ^ b; logical = true; break;
            case 0x2: res = s ? sub_flags(c, a, b) : a - b; break;
            case 0x3: res = s ? sub_flags(c, b, a) : b - a; break;
            case 0x4: res = s ? add_flags(c, a, b) : a + b; break;
            case 0x5: res = s ? add_flags(c, a, b, c.c) : a + b + c.c; break;
            case 0x6: res = s ? sub_flags(c, a, b, c.c) : a - b - (1 - c.c); break;
            case 0x7: res = s ? sub_flags(c, b, a, c.c) : b - a - (1 - c.c); break;
            case 0x8: res = a & b; logical = true; write = false; break;
            case 0x9: res = a ^ b; logical = true; write = false; break;
            case 0xA: sub_flags(c, a, b); write = false; break;
            case 0xB: add_flags(c, a, b); write = false; break;
            case 0xC: res = a | b; logical = true; break;
            case 0xD: res = b; logical = true; break;
            case 0xE: res = a & ~b; logical = true; break;
            case 0xF: res = ~b; logical = true; break;
        }
        if (s && logical) {
            set_nz(c, res);
            c.c = carry;
        }
        if (!write) return;
        if (rd == 15 && s) {
            // MOVS/SUBS pc: exception return.
            exception_return(c);
            if (c.thumb) unhandled(c, pc, "interpreter: exception return to Thumb");
            next = res & ~3u;
            return;
        }
        set_reg(rd, res);
    }

    void psr_transfer(uint32_t op) {
        bool spsr = op & (1u << 22);
        if (!(op & (1u << 21))) {  // MRS
            c.r[(op >> 12) & 0xF] = spsr ? spsr_read(c) : cpsr_read(c);
            return;
        }
        uint32_t v = (op & (1u << 25)) ? ror32(op & 0xFF, ((op >> 8) & 0xF) * 2) : c.r[op & 0xF];
        uint32_t mask = 0;
        for (int f = 0; f < 4; f++) {
            if (op & (1u << (16 + f))) mask |= 0xFFu << (f * 8);
        }
        if (spsr) spsr_write(c, v, mask);
        else cpsr_write(c, v, mask);
    }

    void multiply(uint32_t op) {
        uint32_t rd = (op >> 16) & 0xF, rn = (op >> 12) & 0xF, rs = (op >> 8) & 0xF, rm = op & 0xF;
        bool s = op & (1u << 20);
        switch ((op >> 21) & 0xF) {
            case 0x0:  // MUL
            case 0x1: {  // MLA
                uint32_t res = c.r[rm] * c.r[rs] + ((op >> 21) & 1 ? c.r[rn] : 0);
                c.r[rd] = res;
                if (s) set_nz(c, res);
                return;
            }
            case 0x4: case 0x5: case 0x6: case 0x7: {  // UMULL, UMLAL, SMULL, SMLAL
                bool sign = op & (1u << 22), acc = op & (1u << 21);
                uint64_t res = sign ? uint64_t(int64_t(int32_t(c.r[rm])) * int32_t(c.r[rs]))
                                    : uint64_t(c.r[rm]) * c.r[rs];
                if (acc) res += uint64_t(c.r[rd]) << 32 | c.r[rn];
                c.r[rn] = uint32_t(res);
                c.r[rd] = uint32_t(res >> 32);
                if (s) {
                    c.n = uint32_t(res >> 63);
                    c.z = res == 0;
                }
                return;
            }
        }
        unhandled(c, pc, "interpreter: multiply form");
    }

    // SMLAxy, SMLAWy, SMULWy, SMLALxy, SMULxy.
    void dsp_multiply(uint32_t op) {
        uint32_t rd = (op >> 16) & 0xF, rn = (op >> 12) & 0xF, rs = (op >> 8) & 0xF, rm = op & 0xF;
        bool x = op & 0x20, y = op & 0x40;
        auto half = [](uint32_t v, bool top) { return int32_t(int16_t(top ? v >> 16 : v)); };
        switch ((op >> 21) & 3) {
            case 0: {  // SMLAxy
                int32_t p = half(c.r[rm], x) * half(c.r[rs], y);
                c.r[rd] = qadd_flag(uint32_t(p), c.r[rn]);
                return;
            }
            case 1: {  // SMLAWy / SMULWy
                int64_t p = int64_t(int32_t(c.r[rm])) * half(c.r[rs], y);
                uint32_t res = uint32_t(p >> 16);
                c.r[rd] = x ? res : qadd_flag(res, c.r[rn]);
                return;
            }
            case 2: {  // SMLALxy
                int64_t p = int64_t(half(c.r[rm], x)) * half(c.r[rs], y);
                uint64_t acc = (uint64_t(c.r[rd]) << 32 | c.r[rn]) + uint64_t(p);
                c.r[rn] = uint32_t(acc);
                c.r[rd] = uint32_t(acc >> 32);
                return;
            }
            default:  // SMULxy
                c.r[rd] = uint32_t(half(c.r[rm], x) * half(c.r[rs], y));
                return;
        }
    }

    // Addition that sets Q on signed overflow without saturating (SMLA*).
    uint32_t qadd_flag(uint32_t a, uint32_t b) {
        uint32_t res = a + b;
        if ((~(a ^ b) & (a ^ res)) >> 31) c.q = 1;
        return res;
    }

    void saturating(uint32_t op) {
        uint32_t rn = (op >> 16) & 0xF, rd = (op >> 12) & 0xF, rm = op & 0xF;
        uint32_t b = c.r[rn];
        if (op & (1u << 22)) b = qadd(c, b, b);  // QDADD/QDSUB double rn first
        c.r[rd] = (op & (1u << 21)) ? qsub(c, c.r[rm], b) : qadd(c, c.r[rm], b);
    }

    void single_transfer(uint32_t op) {
        uint32_t rn = (op >> 16) & 0xF, rd = (op >> 12) & 0xF;
        bool p = op & (1u << 24), u = op & (1u << 23), byte = op & (1u << 22), w = op & (1u << 21),
             load = op & (1u << 20);
        uint32_t off;
        if (op & (1u << 25)) {
            uint32_t carry = c.c;
            off = shift_imm(c.r[op & 0xF], (op >> 5) & 3, (op >> 7) & 0x1F, carry);
        } else {
            off = op & 0xFFF;
        }
        uint32_t base = reg(rn);
        uint32_t addr = p ? (u ? base + off : base - off) : base;
        uint32_t wb = u ? base + off : base - off;
        if (load) {
            uint32_t v = byte ? rd8(addr) : ldr32(addr);
            if (!p || w) c.r[rn] = wb;
            set_reg(rd, v, true);
        } else {
            uint32_t v = rd == 15 ? pc + 12 : c.r[rd];
            if (byte) wr8(addr, uint8_t(v));
            else wr32(addr, v);
            if (!p || w) c.r[rn] = wb;
        }
    }

    // LDRH/STRH/LDRSB/LDRSH/LDRD/STRD.
    void halfword_transfer(uint32_t op) {
        uint32_t rn = (op >> 16) & 0xF, rd = (op >> 12) & 0xF;
        bool p = op & (1u << 24), u = op & (1u << 23), w = op & (1u << 21), load = op & (1u << 20);
        uint32_t off = (op & (1u << 22)) ? ((op >> 4) & 0xF0) | (op & 0xF) : c.r[op & 0xF];
        uint32_t base = reg(rn);
        uint32_t addr = p ? (u ? base + off : base - off) : base;
        uint32_t wb = u ? base + off : base - off;
        uint32_t sh = (op >> 5) & 3;
        if (load) {
            uint32_t v = sh == 1 ? rd16(addr) : sh == 2 ? uint32_t(int32_t(int8_t(rd8(addr))))
                                                         : uint32_t(int32_t(int16_t(rd16(addr))));
            if (!p || w) c.r[rn] = wb;
            set_reg(rd, v);
            return;
        }
        if (sh == 1) {
            wr16(addr, uint16_t(c.r[rd]));
        } else if (sh == 2) {  // LDRD
            uint32_t lo = rd32(addr), hi = rd32(addr + 4);
            if (!p || w) c.r[rn] = wb;
            c.r[rd] = lo;
            c.r[rd + 1] = hi;
            return;
        } else {  // STRD
            wr32(addr, c.r[rd]);
            wr32(addr + 4, c.r[rd + 1]);
        }
        if (!p || w) c.r[rn] = wb;
    }

    void block_transfer(uint32_t op) {
        uint32_t rn = (op >> 16) & 0xF, list = op & 0xFFFF;
        bool p = op & (1u << 24), u = op & (1u << 23), s = op & (1u << 22), w = op & (1u << 21),
             load = op & (1u << 20);
        if (s && !(load && (list & 0x8000))) unhandled(c, pc, "interpreter: user-bank LDM/STM");
        uint32_t count = __builtin_popcount(list);
        if (count == 0) unhandled(c, pc, "interpreter: empty register list");
        uint32_t base = c.r[rn];
        uint32_t start = u ? base + (p ? 4 : 0) : base - count * 4 + (p ? 0 : 4);
        uint32_t end_base = u ? base + count * 4 : base - count * 4;
        uint32_t addr = start;
        if (load) {
            uint32_t pc_value = 0;
            for (uint32_t i = 0; i < 16; i++) {
                if (!(list & (1u << i))) continue;
                uint32_t v = rd32(addr);
                addr += 4;
                if (i == 15) pc_value = v;
                else c.r[i] = v;
            }
            // ARMv5: writeback unless rn is in the list (then the loaded value wins).
            if (w && !(list & (1u << rn))) c.r[rn] = end_base;
            if (list & 0x8000) {
                if (s) {
                    exception_return(c);
                    if (c.thumb) unhandled(c, pc, "interpreter: exception return to Thumb");
                    next = pc_value & ~3u;
                } else {
                    set_reg(15, pc_value, true);
                }
            }
        } else {
            for (uint32_t i = 0; i < 16; i++) {
                if (!(list & (1u << i))) continue;
                wr32(addr, i == 15 ? pc + 12 : c.r[i]);
                addr += 4;
            }
            if (w) c.r[rn] = end_base;
        }
    }

    void coprocessor(uint32_t op) {
        if ((op & 0x0F000010) != 0x0E000010) unhandled(c, pc, "interpreter: coprocessor data/transfer");
        uint32_t cp = (op >> 8) & 0xF, op1 = (op >> 21) & 7, crn = (op >> 16) & 0xF, rd = (op >> 12) & 0xF,
                 crm = op & 0xF, op2 = (op >> 5) & 7;
        if (op & (1u << 20)) {
            uint32_t v = mrc(c, cp, op1, crn, crm, op2);
            if (rd == 15) {
                c.n = v >> 31;
                c.z = (v >> 30) & 1;
                c.c = (v >> 29) & 1;
                c.v = (v >> 28) & 1;
            } else {
                c.r[rd] = v;
            }
        } else {
            mcr(c, cp, op1, reg(rd), crn, crm, op2);
        }
    }

    void step(uint32_t op) {
        uint32_t cond = op >> 28;
        if (cond == 0xF) {
            if ((op & 0x0E000000) == 0x0A000000) {  // BLX imm
                c.r[14] = pc + 4;
                if(mod){next=(pc+8+uint32_t(int32_t(op<<8)>>6)+((op>>23)&2))|1u;return;}
                unhandled(c, pc, "interpreter: BLX to Thumb");
            }
            if ((op & 0x0D70F000) == 0x0550F000) return;  // PLD
            unhandled(c, pc, "interpreter: unconditional instruction");
        }
        if (!cond_pass(c, cond)) return;
        switch ((op >> 25) & 7) {
            case 0:
                if ((op & 0x0FFFFFD0) == 0x012FFF10) {  // BX / BLX reg
                    uint32_t target = c.r[op & 0xF];
                    if (op & 0x20) c.r[14] = pc + 4;
                    set_reg(15, target, true);
                    return;
                }
                if ((op & 0x0FFF0FF0) == 0x016F0F10) {  // CLZ
                    c.r[(op >> 12) & 0xF] = clz32(c.r[op & 0xF]);
                    return;
                }
                if ((op & 0x0F9000F0) == 0x01000050) return saturating(op);
                if ((op & 0x0F900090) == 0x01000080) return dsp_multiply(op);
                if ((op & 0x0FC000F0) == 0x00000090 || (op & 0x0F8000F0) == 0x00800090) return multiply(op);
                if ((op & 0x0FB00FF0) == 0x01000090) {  // SWP/SWPB
                    uint32_t addr = c.r[(op >> 16) & 0xF], rm = c.r[op & 0xF];
                    uint32_t v;
                    if (op & (1u << 22)) { v = rd8(addr); wr8(addr, uint8_t(rm)); }
                    else { v = ldr32(addr); wr32(addr, rm); }
                    c.r[(op >> 12) & 0xF] = v;
                    return;
                }
                if ((op & 0x90) == 0x90) return halfword_transfer(op);
                if ((op & 0x0F900000) == 0x01000000) return psr_transfer(op);
                return data_processing(op);
            case 1:
                if ((op & 0x0FB00000) == 0x03200000) return psr_transfer(op);
                return data_processing(op);
            case 2:
                return single_transfer(op);
            case 3:
                if (op & 0x10) unhandled(c, pc, "interpreter: undefined instruction");
                return single_transfer(op);
            case 4:
                return block_transfer(op);
            case 5: {
                int32_t off = int32_t(op << 8) >> 6;
                if (op & (1u << 24)) c.r[14] = pc + 4;
                next = pc + 8 + uint32_t(off);
                return;
            }
            case 6:
                unhandled(c, pc, "interpreter: coprocessor transfer");
            default:
                if (op & (1u << 24)) return swi(c, (op >> 16) & 0xFF);
                return coprocessor(op);
        }
    }
};

}  // namespace

void interpret_arm(Cpu& c, uint32_t entry) {
    if (entry & 1) unhandled(c, entry, "interpreter: Thumb entry");
    uint32_t ret = c.r[14];
    Interp it{c};
    it.pc = entry & ~3u;
    while (it.pc != (ret & ~1u)) {
        it.next = it.pc + 4;
        it.step(rd32(it.pc));
        it.pc = it.next;
    }
}


namespace ie1_patch {
uint32_t mask=0;
namespace {
struct Virtual { bool present=false; uint32_t original=0; };
std::array<Virtual,std::size(sites)> live{};
constexpr uint32_t base=0x023FA000u, end=0x02400000u;
std::array<uint8_t,end-base> buf{};
std::array<uint8_t,end-base> initialized{};
bool owner(const Site& s){return (mask&s.bit)&&(s.ov<0||overlay_active_at(uint32_t(s.ov),s.addr));}
bool valid(size_t i){return live[i].present&&owner(sites[i])&&ntr::rd32(sites[i].addr)==live[i].original;}
}
bool scratch(uint32_t a,uint32_t n){if(!mask||!n)return false;
    const uint64_t z=uint64_t(a)+n;
    auto in=[&](uint32_t x,uint32_t y){return a>=x&&z<=y;};
    return ((mask&1)&&(in(0x023FA800u,0x023FA8A0u)||in(0x023FCE00u,0x023FCE84u)||in(0x023FB400u,0x023FBC00u)))||((mask&2)&&in(0x023FCD80u,0x023FCD94u))||
      ((mask&4)&&(in(0x023FA200u,0x023FA28Cu)||in(0x023FA400u,0x023FA450u)||in(0x023FA600u,0x023FA634u)||in(0x023FB0E0u,0x023FB0F0u)||in(0x023FCD00u,0x023FCD44u)||in(0x023FE000u,0x023FF300u)))||
      ((mask&8)&&(in(0x023FCC00u,0x023FCC20u)||in(0x023FCC40u,0x023FCC7Cu)))||
      ((mask&16)&&in(0x023FC000u,0x023FCA0Cu))||((mask&32)&&(in(0x023FA300u,0x023FA3D4u)||in(0x023FD000u,0x023FD808u)));}
bool is_site(uint32_t a){if(!mask)return false;for(const auto& s:sites)if(a==s.addr&&owner(s))return true;return false;}
void reset_overlay(int ov){if(!mask)return;for(size_t i=0;i<std::size(sites);++i)if(sites[i].ov==ov)live[i]={};}
bool write_code(uint32_t a,uint32_t v){for(size_t i=0;i<std::size(sites);++i){const auto& s=sites[i];if(a!=s.addr||!owner(s))continue;
    const uint32_t orig=ntr::rd32(a);if(s.original!=0xffffffffu&&orig!=s.original&&!(s.addr==0x0216f090u&&orig==s.replacement))return false;
    if(v==s.original){live[i]={};if(a==0x0216f090u)ntr::wr32(a,v);return true;}
    if(v!=s.replacement)return false;
    if(a==0x0216f090u){ntr::wr32(a,v);return true;} // actual indirect dispatch pointer, not instruction
    live[i]={true,orig};return true;
}return false;}
bool code_at(uint32_t a){if(!mask)return false;for(size_t i=0;i<std::size(sites);++i)if(sites[i].addr==a&&valid(i))return true;return false;}
uint32_t read_code(uint32_t a){for(size_t i=0;i<std::size(sites);++i)if(sites[i].addr==a&&valid(i))return sites[i].replacement;return ntr::rd32(a);}
uint32_t read(uint32_t a,uint32_t n){if(scratch(a,n)){uint32_t v=0;for(uint32_t i=0;i<n;++i)v|=uint32_t(buf[a-base+i])<<(8*i);return v;}
    if(code_at(a&~3u)){uint32_t v=read_code(a&~3u)>>((a&3u)*8);return n==4?v:n==2?v&0xffffu:v&255u;}
    return n==4?ntr::rd32(a):n==2?ntr::rd16(a):ntr::rd8(a);
}
void write(uint32_t a,uint32_t v,uint32_t n){if(scratch(a,n)){for(uint32_t i=0;i<n;++i){buf[a-base+i]=uint8_t(v>>(8*i));initialized[a-base+i]=1;}if(a>=0x023FA400u&&a<0x023FA450u)g_read_pages[0x0F1E0]=buf.data();return;}
    // The interpreted original instructions have the same memory semantics as AOT.
    if(n==4)ntr::wr32(a,v);else if(n==2)ntr::wr16(a,uint16_t(v));else ntr::wr8(a,uint8_t(v));
}
bool check(int ov,uint32_t a,uint32_t original){if(!mask)return false;for(size_t i=0;i<std::size(sites);++i){const auto& s=sites[i];if(s.ov==ov&&s.addr==a&&valid(i)&&live[i].original==original){static std::array<bool,std::size(sites)> logged{};if(!logged[i]){logged[i]=true;NTR_LOG("[mods L12] site %d:%08X executed\n",ov,a);}return true;}}return false;}
namespace {
bool executable_scratch(uint32_t a){if(a&3||!scratch(a,4))return false;
    // Exact executable windows; table and literal areas are not entry points except reached by original branch.
    bool ok=((mask&1)&&((a>=0x023FA800u&&a<0x023FA880u)||(a>=0x023FCE00u&&a<0x023FCE60u)||(a>=0x023FB400u&&a<0x023FB540u)||(a>=0x023FBA00u&&a<0x023FBAE0u)||(a>=0x023FBB00u&&a<0x023FBBC0u)))||((mask&2)&&a>=0x023FCD80u&&a<0x023FCD94u)||
    ((mask&4)&&((a>=0x023FA200u&&a<0x023FA280u)||(a>=0x023FA600u&&a<0x023FA634u)||(a>=0x023FCD00u&&a<0x023FCD18u)))||
    ((mask&8)&&((a>=0x023FCC00u&&a<0x023FCC20u)||(a>=0x023FCC40u&&a<0x023FCC7Cu)))||
    ((mask&16)&&((a>=0x023FC800u&&a<0x023FC8E0u)||(a>=0x023FC900u&&a<0x023FC94Cu)))||
    ((mask&32)&&((a>=0x023FA300u&&a<0x023FA3A0u)||(a>=0x023FA3A0u&&a<0x023FA3B0u)||(a>=0x023FA3C0u&&a<0x023FA3D0u)));
    return ok&&initialized[a-base]&&initialized[a-base+1]&&initialized[a-base+2]&&initialized[a-base+3];
}
}
// IE1_ALBUM_3L begin: exact native equivalent of the six existing filter stubs.
// Other L12 code, different stub bytes and pending scheduler polls use the interpreter.
static uint32_t rapido_album_3l(Cpu& c,uint32_t pc,const uint32_t* local,size_t n,int ov){
    if(ov!=0 || !(mask&1u) || c.budget<2 || !local || !n)return 0;
    unsigned i;
    switch(pc){case 0x02114444u:i=0;break;case 0x021145ACu:i=1;break;
    case 0x021146FCu:i=2;break;case 0x0211494Cu:i=3;break;
    case 0x02114B28u:i=4;break;case 0x02114CC0u:i=5;break;default:return 0;}
    const uint32_t next=pc+12u;
    if(!std::binary_search(local,local+n,next))return 0;
    static constexpr uint32_t jumps[]={0xEA0B9BEDu,0xEA0B9B9Bu,0xEA0B9B4Fu,0xEA0B9AC3u,0xEA0B9A54u,0xEA0B99F6u};
    static constexpr uint32_t original[]={0xE92D4006u,0xE1A01005u,0xEB00002Cu,0xE8BD4006u,0xE3100002u,0x03A00001u,0x13A00000u,0xEAF4640Bu,0xE92D4006u,0xE1A01005u,0xEB000024u,0xE8BD4006u,0xE3100002u,0x03A00001u,0x13A00000u,0xEAF4645Du,0xE92D4006u,0xE1A01004u,0xEB00001Cu,0xE8BD4006u,0xE3100002u,0x03A00001u,0x13A00000u,0xEAF464A9u,0xE92D4006u,0xE1A01004u,0xEB000014u,0xE8BD4006u,0xE3100002u,0x03A00001u,0x13A00000u,0xEAF46535u,0xE92D4006u,0xE1A01004u,0xEB00000Cu,0xE8BD4006u,0xE3100002u,0x03A00001u,0x13A00000u,0xEAF465A4u,0xE92D4006u,0xE1A01004u,0xEB000004u,0xE8BD4006u,0xE3100002u,0x03A00001u,0x13A00000u,0xEAF46602u,0xE59F2068u,0xE5922000u,0xE3520000u,0x012FFF1Eu,0xE1D112BAu,0xE3510A02u,0x2A000005u,0xE59F2050u,0xE7D221A1u,0xE2011007u,0xE1A02132u,0xE3120001u,0x112FFF1Eu,0xE3C00002u,0xE59F1038u,0xE5912000u,0xE2822001u,0xE5812000u,0xE12FFF1Eu,0xE59FC028u,0xE59C4000u,0xE2844001u,0xE58C4000u,0xE59F001Cu,0xE3A01009u,0xE59FC018u,0xE12FFF3Cu,0xE8BD8070u,0x023FB5C0u,0x023FB600u,0x023FB5C8u,0x023FB5CCu,0x020C5E40u,0x0203B33Cu};
    static const auto valid_bytes=[](){std::array<uint8_t,sizeof original> a{};a.fill(1);return a;}();
    constexpr auto off=0x023FB400u-base;
    if(read_code(pc)!=jumps[i] || std::memcmp(buf.data()+off,original,sizeof original) ||
       std::memcmp(initialized.data()+off,valid_bytes.data(),sizeof original))return 0;
    const uint32_t row=c.r[i<2?5:4],sp=c.r[13];
    if(row<0x02000000u||row>0x023f9fffu-0x2bu||(row&1u)||sp<0x0200000cu||sp>0x023FA000u||(sp&3u))return 0;
    // Preserve even the three words pushed by the ARM stub, plus condition flags and budget.
    wr32(sp-12u,c.r[1]);wr32(sp-8u,c.r[2]);wr32(sp-4u,c.r[14]);
    const uint32_t flag=read(0x023FB5C0u,4);
    c.c=1;c.v=0;
    if(flag){
        const uint32_t id=rd16(row+0x2au);c.c=id>=8192u;
        if(id>=8192u || !(read(0x023FB600u+(id>>3),1)&(1u<<(id&7u)))){
            c.r[0]&=~2u;write(0x023FB5C8u,read(0x023FB5C8u,4)+1u,4);
        }
    }
    set_nz(c,c.r[0]&2u);c.r[0]=c.z?1u:0u;c.budget-=2;
    return next;
}
// IE1_ALBUM_3L end
uint32_t run(Cpu& c,uint32_t pc,uint32_t ret,const uint32_t* local,size_t n,int ov){
    if(const uint32_t next=rapido_album_3l(c,pc,local,n,ov))return next;
    Interp it{c};it.mod=true;it.pc=pc;
    // BL to uncompiled internal entry in CWF is explicitly allowed only in ov14.
    uint32_t nested_ret[32]{};size_t depth=0;
    for(uint32_t count=0;count<250000;++count){
        const uint32_t a=it.pc;
        if(count){
            if(depth&&a==nested_ret[depth-1])--depth;
            if(!depth&&(a&~1u)==(ret&~1u))return 0;
            if(!depth&&n&&std::binary_search(local,local+n,a))return a;
            if(!(executable_scratch(a)||code_at(a)||((mask&128)&&overlay_active_at(14,a)&&((a>=0x02108838u&&a<0x02108854u)||a==0x020FCB60u)))){
                if(!depth&&known_call(c,a))return 0;
                unhandled(c,a,"L12 patch: unsupported continuation");
            }
        }
        if(a&3u)unhandled(c,a,"L12 patch: unexpected Thumb instruction");
        const uint32_t op=read(a,4);it.next=a+4;
        const bool passes=cond_pass(c,op>>28);
        const bool link=passes&&(((op&0x0f000000u)==0x0b000000u)||((op&0x0ffffff0u)==0x012fff30u)||((op&0xfe000000u)==0xfa000000u));
        it.step(op);
        if(link){const uint32_t target=it.next;
            if(!executable_scratch(target)&&known_call(c,target))it.next=a+4;
            else {if(depth>=32)unhandled(c,a,"L12 patch: nesting limit");nested_ret[depth++]=a+4;}
        }
        if(it.next<=a&&--c.budget<0)poll_at(c,a);
        it.pc=it.next;
    }
    unhandled(c,pc,"L12 patch: instruction limit");
}
// IE1-NTR arreglo 2: the private L12 state (scratch memory of the code mods and which
// patched sites are live) goes into savestates and rewind, so they work with code mods.
void state(StateIo& io){
    uint32_t saved=mask;io.value(saved);
    if(io.loading()&&io.ok()&&saved!=mask)return io.fail("saved with other code mods");
    if(!mask)return;
    io.bytes(buf.data(),buf.size());io.bytes(initialized.data(),initialized.size());
    for(auto& v:live){io.value(v.present);io.value(v.original);}
    if(io.loading()&&io.ok())g_read_pages[0x0F1E0]=buf.data();
}
bool dispatch(Cpu& c,uint32_t target){if(!(mask&16)||target!=0x023FC900u||!overlay_active_at(48,0x0216F090u))return false;if(!executable_scratch(target))unhandled(c,target,"L12 filter stub missing");run(c,target,c.r[14],nullptr,0,48);return true;}
} // namespace ie1_patch

}  // namespace ntr
