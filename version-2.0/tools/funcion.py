#!/usr/bin/env python3
"""IE1-NTR: copia a un .txt las funciones generadas que contienen unas direcciones.

  python3 -I tools/funcion.py 020FE344 020FDE98 [--out build/funciones.txt]

Busca en build/recomp/gen/*.cpp la instrucción "/* 020fe344:" y escribe la función
entera (comentarios con la instrucción original + C++). Sirve para mandarlas y
analizar un fallo sin tener que pasar overlays ni la ROM.
"""

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("addrs", nargs="+")
    ap.add_argument("--gen", type=Path, default=ROOT / "build" / "recomp" / "gen")
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "funciones.txt")
    args = ap.parse_args()

    # "ov001:020FE344" limita al módulo; sin prefijo salen todos los que la tienen
    # (los overlays que comparten hueco tienen código distinto en la misma dirección).
    pedidas = []
    for a in args.addrs:
        mod, _, addr = a.rpartition(":")
        pedidas.append((mod.lower(), addr.lower().removeprefix("0x").zfill(8)))
    found: dict[tuple, list] = {p: [] for p in pedidas}
    for f in sorted(args.gen.glob("*.cpp")):
        text = f.read_text(errors="replace")
        for (mod, a) in pedidas:
            if mod and not f.name.startswith(mod + "_"):
                continue
            i = text.find(f"/* {a}:")
            if i < 0:
                continue
            start = text.rfind("\nvoid fn_", 0, i)
            start = text.rfind("\n//", 0, start) if start >= 0 else 0
            end = text.find("\n}\n", i)
            found[(mod, a)].append(f"// ===== {a} en {f.name}\n" + text[start:end + 3])
    out = []
    for p in pedidas:
        out.extend(found[p] or [f"// ===== {p[1]}: no encontrada en el código generado\n"])
    args.out.write_text("\n".join(out))
    print(f"-> {args.out} ({sum(1 for v in found.values() if v)} de {len(pedidas)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
