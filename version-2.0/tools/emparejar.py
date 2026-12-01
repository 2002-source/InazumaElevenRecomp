#!/usr/bin/env python3
"""Find the IE3 (IE3 JP) named functions in IE1 (YEEP) by comparing their code.

  python3 -I tools/emparejar.py --ref-bin DIR_IE3 --dst-bin DIR_IE1 [--out config/yeep/names.tsv]

DIR_IE3 / DIR_IE1 are what "dsd rom extract" writes (arm9/arm9.bin, arm9/itcm.bin,
arm9_overlays/ovNNN.bin). The function boundaries come from config/ie3_base/dsd and
config/yeep/dsd; the names from config/ie3_base/names.tsv.

Both games use the same NitroSDK and Level-5 engine, so most named functions are the
same code at other addresses. Words that dsd marks as relocations (literal addresses,
bl/blx targets) are masked before comparing. A name is written only when:
  - exact: same mode, same size and the same masked code, and only one candidate
    (several identical candidates are resolved by the address shift of the nearest
    unique match), or
  - close: same mode and size, at least --close of the words equal, inside the address
    shift of its neighbours.
The output holds only addresses and names, no game code.
"""

import argparse
import bisect
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def parse_kv(line: str) -> tuple[str, dict]:
    parts = line.split()
    kv = {}
    for p in parts[1:]:
        if ":" in p:
            k, v = p.split(":", 1)
            kv[k] = v
    return parts[0], kv


class Module:
    def __init__(self, name: str, cfg: Path, data: bytes, base: int):
        self.name, self.data, self.base = name, data, base
        self.funcs: dict[int, tuple[str, int, str]] = {}  # addr -> (mode, size, dsd name)
        self.labels: dict[int, str] = {}
        for line in (cfg / "symbols.txt").read_text().splitlines():
            if not line.strip():
                continue
            name_, kv = parse_kv(line)
            kind = kv.get("kind", "")
            addr = int(kv["addr"], 16) if "addr" in kv else None
            if addr is None:
                continue
            if kind.startswith("function("):
                params = kind[len("function("):-1].split(",")
                size = next(int(p[5:], 16) for p in params if p.startswith("size="))
                self.funcs[addr] = (params[0], size, name_)
            elif kind.startswith("label("):
                self.labels[addr] = name_
        self.masked: set[int] = set()
        rel = cfg / "relocs.txt"
        if rel.exists():
            for line in rel.read_text().splitlines():
                if line.startswith("from:"):
                    _, kv = parse_kv("x " + line)
                    a = int(kv["from"], 16)
                    for i in range(4):
                        self.masked.add(a + i)
        self.sorted_funcs = sorted(self.funcs)

    def code(self, addr: int, size: int) -> bytes | None:
        off = addr - self.base
        if off < 0 or off + size > len(self.data):
            return None
        b = bytearray(self.data[off:off + size])
        for i in range(size):
            if addr + i in self.masked:
                b[i] = 0
        return bytes(b)

    def containing(self, addr: int) -> int | None:
        i = bisect.bisect_right(self.sorted_funcs, addr) - 1
        if i >= 0:
            f = self.sorted_funcs[i]
            if f <= addr < f + self.funcs[f][1]:
                return f
        return None


def load_modules(cfg_root: Path, bin_root: Path) -> dict[str, Module]:
    mods = {}
    a9 = cfg_root / "arm9"
    main = (bin_root / "arm9" / "arm9.bin").read_bytes()
    mods["main"] = Module("main", a9, main, 0x02000000)
    itcm = bin_root / "arm9" / "itcm.bin"
    if itcm.exists():
        mods["itcm"] = Module("itcm", a9 / "itcm", itcm.read_bytes(), 0x01FF8000)
    return mods


def words_equal(a: bytes, b: bytes) -> float:
    n = len(a) // 2  # halfwords: works for arm and thumb
    if n == 0:
        return 0.0
    same = sum(1 for i in range(n) if a[2 * i:2 * i + 2] == b[2 * i:2 * i + 2])
    return same / n


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ref-bin", type=Path, required=True, help="dsd rom extract of IE3 JP")
    ap.add_argument("--dst-bin", type=Path, required=True, help="dsd rom extract of IE1 YEEP")
    ap.add_argument("--ref-cfg", type=Path, default=ROOT / "config" / "ie3_base" / "dsd")
    ap.add_argument("--dst-cfg", type=Path, default=ROOT / "config" / "yeep" / "dsd")
    ap.add_argument("--names", type=Path, default=ROOT / "config" / "ie3_base" / "names.tsv")
    ap.add_argument("--manual", type=Path, default=ROOT / "config" / "yeep" / "names_manual.tsv")
    ap.add_argument("--out", type=Path, default=ROOT / "config" / "yeep" / "names.tsv")
    ap.add_argument("--report", type=Path, default=ROOT / "build" / "emparejar.txt")
    ap.add_argument("--close", type=float, default=0.85)
    args = ap.parse_args()

    ref = load_modules(args.ref_cfg, args.ref_bin)
    dst = load_modules(args.dst_cfg, args.dst_bin)

    # Index of the IE1 functions by (mode, size, masked code).
    index: dict[str, dict[tuple, list[int]]] = {}
    by_size: dict[str, dict[tuple, list[int]]] = {}
    for mname, m in dst.items():
        idx, bs = {}, {}
        for addr, (mode, size, _) in m.funcs.items():
            c = m.code(addr, size)
            if c is None:
                continue
            idx.setdefault((mode, size, hashlib.sha1(c).digest()), []).append(addr)
            bs.setdefault((mode, size), []).append(addr)
        index[mname], by_size[mname] = idx, bs

    wanted = []
    for line in args.names.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        module, addr, name, *rest = line.split("\t")
        if module in ref:
            wanted.append((module, int(addr, 16), name))

    report = []
    found: dict[str, dict[int, tuple[str, str]]] = {}  # module -> ie1 addr -> (name, evidence)
    pending = []
    unique_shift: dict[str, list[tuple[int, int]]] = {}  # module -> [(ie3 addr, shift)]

    # Pass 1: exact and unique.
    for module, addr, name in wanted:
        r = ref[module]
        if addr not in r.funcs:
            pending.append((module, addr, name, "label"))
            continue
        mode, size, _ = r.funcs[addr]
        c = r.code(addr, size)
        if c is None:
            report.append(f"SIN-DATOS {module} {addr:#010x} {name}")
            continue
        cands = index[module].get((mode, size, hashlib.sha1(c).digest()), [])
        if len(cands) == 1:
            found.setdefault(module, {})[cands[0]] = (name, f"exacta ie3 {addr:#010x}")
            unique_shift.setdefault(module, []).append((addr, cands[0] - addr))
        else:
            pending.append((module, addr, name, cands))
    for v in unique_shift.values():
        v.sort()

    def near_shift(module: str, addr: int) -> list[int]:
        v = unique_shift.get(module, [])
        if not v:
            return []
        i = bisect.bisect_left(v, (addr, -1 << 40))
        out = []
        for j in (i - 1, i, i - 2, i + 1):
            if 0 <= j < len(v):
                out.append(v[j][1])
        return out

    # Pass 2: several identical candidates, close matches and labels.
    for module, addr, name, cands in pending:
        r, d = ref[module], dst[module]
        shifts = near_shift(module, addr)
        if cands == "label":
            f = r.containing(addr)
            hit = None
            if f is not None:
                for ia, (n, _) in found.get(module, {}).items():
                    if n == _name_of(r, f, wanted):
                        hit = ia + (addr - f)
                        break
            if hit is not None and (hit in d.labels or hit in d.funcs):
                found.setdefault(module, {})[hit] = (name, f"etiqueta dentro de {f:#010x}")
            else:
                report.append(f"ETIQUETA-SIN {module} {addr:#010x} {name}")
            continue
        mode, size, _ = r.funcs[addr]
        if cands:
            pick = [a for a in cands if a - addr in shifts]
            if len(pick) == 1:
                found.setdefault(module, {})[pick[0]] = (name, f"exacta ie3 {addr:#010x} (vecinas)")
            else:
                report.append(f"AMBIGUA {module} {addr:#010x} {name}: " +
                              " ".join(f"{a:#010x}" for a in cands[:8]))
            continue
        c = r.code(addr, size)
        best, best_s = None, 0.0
        for a in by_size[module].get((mode, size), []):
            if shifts and not any(abs((a - addr) - s) <= 0x4000 for s in shifts):
                continue
            s = words_equal(c, d.code(a, size))
            if s > best_s:
                best, best_s = a, s
        if best is not None and best_s >= args.close:
            found.setdefault(module, {})[best] = (name, f"parecida {best_s:.2f} ie3 {addr:#010x}")
        else:
            report.append(f"NO-ENCONTRADA {module} {addr:#010x} {name}" +
                          (f" (mejor {best:#010x} {best_s:.2f})" if best is not None else ""))

    # Manual names (checked by hand) win over the automatic ones.
    if args.manual.exists():
        for line in args.manual.read_text().splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            module, a, name, *ev = line.split("\t")
            a = int(a, 16)
            tbl = found.setdefault(module, {})
            for k in [k for k, (n, _) in tbl.items() if n == name]:
                del tbl[k]
            tbl[a] = (name, "manual; " + (ev[0] if ev else ""))

    # No name twice.
    seen: dict[str, tuple[str, int]] = {}
    lines = ["# Function names for IE1 EU (YEEP), made by tools/emparejar.py from config/ie3_base/names.tsv",
             "# module\taddress\tname\tevidence"]
    dup = 0
    for module in sorted(found):
        for a in sorted(found[module]):
            name, ev = found[module][a]
            if name in seen:
                report.append(f"DUPLICADA {name}: {seen[name][0]} {seen[name][1]:#010x} y {module} {a:#010x}")
                dup += 1
                continue
            if a not in dst[module].funcs and a not in dst[module].labels:
                report.append(f"SIN-SIMBOLO {module} {a:#010x} {name}")
                continue
            seen[name] = (module, a)
            lines.append(f"{module}\t{a:#010x}\t{name}\t{ev}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(report) + "\n")

    total = len(wanted)
    print(f"nombres IE3: {total}; encontrados en IE1: {len(seen)}; sin encontrar: {len(report) - dup}")
    print(f"-> {args.out}")
    print(f"-> {args.report}")

    hle = ROOT / "config" / "yeep" / "hle.tsv"
    if hle.exists():
        missing = []
        for line in hle.read_text().splitlines():
            if line.strip() and not line.startswith("#"):
                n = line.split("\t")[0]
                if n not in seen:
                    missing.append(n)
        if missing:
            print("AVISO: funciones de hle.tsv sin nombre en IE1: " + ", ".join(missing))
        else:
            print("hle.tsv: todas las funciones tienen nombre en IE1")
        critical = {"OS_IrqHandler", "OS_SaveContext", "OS_LoadContext", "OS_InitContext",
                    "CARDi_ReadRomWithCPU", "CARDi_TryReadCardDma", "FS_StartOverlay",
                    "Task_RunAll", "Task_Yield", "Task_Exit"}
        bad = sorted(critical & set(missing))
        if bad:
            print("ERROR: sin estas el juego no arranca: " + ", ".join(bad))
            print(f"mándame {args.report} y {args.out}")
            return 3
    return 0


def _name_of(r: Module, addr: int, wanted) -> str | None:
    for module, a, n in wanted:
        if a == addr and module == r.name:
            return n
    return None


if __name__ == "__main__":
    sys.exit(main())
