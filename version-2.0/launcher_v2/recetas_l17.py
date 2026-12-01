"""IE1-NTR L17: recetas de mods (mods independientes).

Un mod ya no trae copias enteras de las tablas compartidas: trae recetas (lo que cambia),
y el lanzador las aplica, mod tras mod, encima de la tabla original del idioma elegido.
Asi cualquier combinacion de mods funciona sin versiones combinadas ("archivo+otro_mod").

  mods/<mod>/recetas/<idioma>/data_iz/<ruta>.json     (tablas que dependen del idioma)
  mods/<mod>/recetas/todos/data_iz/<ruta>.json        (las demas)

Formatos de receta:
  {"formato": "bytes", "tam": N, "cambios": [[desplazamiento, "hex"], ...]}
      mismo tamano que el original; se ponen esos bytes.
  {"formato": "packnum", "registro": R, "registros": {"id": "hex", ...}}
      team.pkh/.pkb: indice "PackNum" (ids u32 ordenados) + registros de R bytes; se pone
      o se anade el registro de cada id.

convertir(): pasa a recetas las tablas compartidas que aun traiga un mod como archivo entero
(tambien las que traiga cuando se vuelve a generar), comparandolas con la original de su
idioma, y guarda el archivo entero en ajustes/mods_originales. Las versiones combinadas
"archivo+otro_mod" se comprueban (deben ser la suma de las dos recetas) y se apartan igual.
aplicar(): pone las recetas de los mods activos encima de lo ya compuesto.
"""
import json
import os
import shutil
import struct

VERSION = 1
# tablas compartidas que se pasan a recetas (rutas dentro de data_iz, como en la ROM)
TABLAS = {
    "data_iz/logic/en/usearch.dat": ("bytes", 56),
    "data_iz/logic/en/unitbase.dat": ("bytes", 96),
    "data_iz/logic/en/games.dat": ("bytes", 48),
    "data_iz/logic/en/team.pkh": ("packnum", None),
    "data_iz/logic/en/team.pkb": ("packnum", None),
    "data_iz/logic/ScoutData.dat": ("bytes", 4),
    "data_iz/face2d/ppu.pkh": ("packnum", None),     # paletas de los cuerpos de retrato
    "data_iz/face2d/ppu.pkb": ("packnum", None),
    "data_iz/spr/char/ppb.pkh": ("packnum", None),   # paletas de los cuerpos del mapa
    "data_iz/spr/char/ppb.pkb": ("packnum", None),
}
IDIOMAS = ("en", "es", "fr", "de", "it")


# --------------------------------------------------------------------------- formatos
def packnum_leer(h, b):
    if h[:7] != b"PackNum":
        raise ValueError("PackNum: formato inesperado")
    reg = struct.unpack_from("<H", h, 0x1C)[0]
    n = struct.unpack_from("<H", h, 0x16)[0]
    ids = [struct.unpack_from("<I", h, 0x30 + 4 * k)[0] for k in range(n)]
    if len(b) < n * reg:
        raise ValueError("PackNum: datos mas cortos que su indice")
    return h[:0x30], reg, {i: bytes(b[k * reg:(k + 1) * reg]) for k, i in enumerate(ids)}


def packnum_escribir(cab, reg, regs):
    h = bytearray(cab)
    ids = sorted(regs)
    for i in ids:
        h += struct.pack("<I", i)
    h += b"\xff\xff\xff\xff"
    struct.pack_into("<H", h, 0x16, len(ids))
    struct.pack_into("<H", h, 0x10, len(h))
    return bytes(h), b"".join(regs[i] for i in ids)


def diff_bytes(a, b):
    """[(desplazamiento, bytes)] donde b difiere de a (mismo tamano); junta huecos de < 4."""
    if len(a) != len(b):
        raise ValueError(f"tamano distinto ({len(a)} y {len(b)})")
    r, i, n = [], 0, len(a)
    while i < n:
        if a[i] == b[i]:
            i += 1
            continue
        j = i + 1
        while j < n:
            if a[j] != b[j]:
                j += 1
                continue
            k = j
            while k < n and k - j < 4 and a[k] == b[k]:
                k += 1
            if k < n and k - j < 4:
                j = k
                continue
            break
        r.append((i, bytes(b[i:j])))
        i = j
    return r


# --------------------------------------------------------------------------- recetas
def receta_de(ruta, base, mod, base_pkb=None, mod_pkb=None):
    formato = TABLAS[ruta][0]
    if formato == "bytes":
        return {"version": VERSION, "formato": "bytes", "tam": len(base),
                "cambios": [[o, d.hex()] for o, d in diff_bytes(base, mod)]}
    cab0, reg0, r0 = packnum_leer(base, base_pkb)
    _, reg1, r1 = packnum_leer(mod, mod_pkb)
    if reg0 != reg1:
        raise ValueError("team: tamano de registro distinto")
    quitados = set(r0) - set(r1)
    if quitados:
        raise ValueError(f"team: el mod quita equipos {sorted(quitados)}")
    return {"version": VERSION, "formato": "packnum", "registro": reg0,
            "registros": {str(i): d.hex() for i, d in sorted(r1.items()) if r0.get(i) != d}}


def aplicar_receta(rec, actual, actual_pkb=None, dueno=None, mod="?", avisos=None, ruta=""):
    """Devuelve el archivo (o (pkh, pkb)) con la receta puesta. dueno: dict de quien puso que."""
    if rec["formato"] == "bytes":
        if len(actual) != rec["tam"]:
            raise ValueError(f"{ruta}: la receta de '{mod}' es para {rec['tam']} bytes y el archivo tiene {len(actual)}")
        out = bytearray(actual)
        for o, h in rec["cambios"]:
            d = bytes.fromhex(h)
            if dueno is not None:
                for p in range(o, o + len(d)):
                    otro = dueno.get(p)
                    if otro and otro != mod and out[p] != d[p - o] and avisos is not None:
                        avisos.add(f"{ruta}: '{otro}' y '{mod}' cambian el byte {p:#x} (fila {p // TABLAS[ruta][1] if TABLAS[ruta][1] else '-'}); gana '{mod}'")
                    dueno[p] = mod
            out[o:o + len(d)] = d
        return bytes(out)
    cab, reg, regs = packnum_leer(actual, actual_pkb)
    if reg != rec["registro"]:
        raise ValueError(f"{ruta}: registro de {rec['registro']} bytes en la receta de '{mod}' y {reg} en el archivo")
    for i, h in rec["registros"].items():
        i = int(i)
        if dueno is not None:
            otro = dueno.get(i)
            if otro and otro != mod and regs.get(i) != bytes.fromhex(h) and avisos is not None:
                avisos.add(f"{ruta}: '{otro}' y '{mod}' cambian el equipo {i}; gana '{mod}'")
            dueno[i] = mod
        regs[i] = bytes.fromhex(h)
    return packnum_escribir(cab, reg, regs)


# --------------------------------------------------------------------------- archivos de un mod
def _rel(raiz, p):
    return os.path.relpath(p, raiz).replace("\\", "/")


def tablas_del_mod(dmod):
    """{(idioma o 'todos', ruta data_iz, combinado con o ''): archivo} de las tablas que trae."""
    r = {}
    for carpeta, _, nombres in os.walk(dmod):
        for nom in nombres:
            rel = _rel(dmod, os.path.join(carpeta, nom))
            idioma = "todos"
            if rel.startswith("idioma/"):
                partes = rel.split("/", 2)
                if len(partes) < 3:
                    continue
                idioma, rel = partes[1], partes[2]
            con = ""
            base, _, ult = rel.rpartition("/")
            if "+" in ult:
                ult, con = ult.split("+", 1)
                rel = base + "/" + ult
            if rel in TABLAS:
                r[(idioma, rel, con)] = os.path.join(carpeta, nom)
    return r


def ruta_receta(dmod, idioma, rel, con=""):
    nombre = rel + (("+" + con) if con else "") + ".json"
    return os.path.join(dmod, "recetas", idioma, nombre)


def _escribir(p, datos):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "wb") as f:
        f.write(datos)
    os.replace(tmp, p)


def convertir(mods_dir, originales_dir, base, log=print):
    """Pasa a recetas las tablas compartidas y los guiones que traen varios mods.
    base(idioma, ruta) -> bytes del archivo original de ese idioma (ruta: 'data_iz/...')."""
    return convertir_tablas(mods_dir, originales_dir, base, log) + convertir_guiones(mods_dir, originales_dir, base, log)


def convertir_tablas(mods_dir, originales_dir, base, log=print):
    hechos = 0
    if not os.path.isdir(mods_dir):
        return 0
    for mod in sorted(os.listdir(mods_dir)):
        dmod = os.path.join(mods_dir, mod)
        if not os.path.isdir(dmod) or mod.startswith("."):
            continue
        t = tablas_del_mod(dmod)
        if not t:
            continue
        # primero los sueltos, despues los combinados (se comprueban con las recetas sueltas)
        claves = sorted(t, key=lambda k: (k[2] != "", k))
        hechas = {}
        for idioma, rel, con in claves:
            if rel.endswith(".pkb"):
                continue                                   # va con su .pkh
            p = t[(idioma, rel, con)]
            lang = "en" if idioma == "todos" else idioma
            b0 = base(lang, rel)
            if b0 is None:
                log(f"[recetas] {mod}: no tengo la tabla original {rel} ({idioma}); se deja el archivo")
                continue
            try:
                if TABLAS[rel][0] == "packnum":
                    rel_b = rel[:-1] + "b"
                    pb = t.get((idioma, rel_b, con))
                    if pb is None:
                        log(f"[recetas] {mod}: {rel} sin su .pkb; se deja el archivo")
                        continue
                    rec = receta_de(rel, b0, open(p, "rb").read(), base(lang, rel_b), open(pb, "rb").read())
                    mover = [p, pb]
                else:
                    rec = receta_de(rel, b0, open(p, "rb").read())
                    mover = [p]
            except ValueError as e:
                log(f"[recetas] {mod}: {rel} ({idioma}) no se puede pasar a receta: {e}; se deja el archivo")
                continue
            if con:
                # combinado: tiene que ser la suma de las dos recetas sueltas
                otro = os.path.join(mods_dir, con)
                r_otro = hechas.get((con, idioma, rel)) or _leer_json(ruta_receta(otro, idioma, rel))
                r_este = hechas.get((mod, idioma, rel)) or _leer_json(ruta_receta(dmod, idioma, rel))
                ok = False
                if r_otro and r_este:
                    try:
                        if TABLAS[rel][0] == "packnum":
                            rel_b = rel[:-1] + "b"
                            x = (b0, base(lang, rel_b))
                            for r in (r_otro, r_este):
                                x = aplicar_receta(r, x[0], x[1], ruta=rel)
                            y = (open(p, "rb").read(), open(t[(idioma, rel_b, con)], "rb").read())
                            ok = packnum_leer(*x)[2] == packnum_leer(*y)[2]
                        else:
                            x = b0
                            for r in (r_otro, r_este):
                                x = aplicar_receta(r, x, ruta=rel)
                            ok = x == open(p, "rb").read()
                    except ValueError:
                        ok = False
                if not ok:
                    log(f"[recetas] {mod}: {rel}+{con} ({idioma}) NO es la suma de las dos recetas; se deja el archivo")
                    continue
            else:
                _escribir(ruta_receta(dmod, idioma, rel), json.dumps(rec, separators=(",", ":")).encode())
                hechas[(mod, idioma, rel)] = rec
            for q in mover:
                dest = os.path.join(originales_dir, mod, _rel(dmod, q))
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.move(q, dest)
            hechos += 1
            if con:
                log(f"[recetas] {mod}: {rel}+{con} ({idioma}) es la suma de las dos recetas: apartado")
            else:
                n = len(rec.get("cambios", rec.get("registros", [])))
                log(f"[recetas] {mod}: {rel} ({idioma}) -> receta ({n} cambios)")
    return hechos


def _leer_json(p):
    try:
        with open(p, "rb") as f:
            return json.loads(f.read())
    except (OSError, ValueError):
        return None


def aplicar(mods_dir, activos, texto, actual, log=print):
    """Recetas de los mods activos, en su orden, encima de lo ya compuesto.
    actual(ruta) -> bytes del archivo tal como va (ruta 'data_iz/...'). Devuelve ({ruta: bytes}, avisos)."""
    salida, duenos, avisos = {}, {}, set()

    def leer(rel):
        return salida[rel] if rel in salida else actual(rel)
    for mod in activos:
        dr = os.path.join(mods_dir, mod, "recetas")
        if not os.path.isdir(dr):
            continue
        for idioma in ("todos", texto):
            di = os.path.join(dr, idioma)
            if not os.path.isdir(di):
                continue
            for carpeta, _, nombres in os.walk(di):
                for nom in sorted(nombres):
                    if not nom.endswith(".json") or "+" in nom:
                        continue
                    rel = _rel(di, os.path.join(carpeta, nom))[:-5]
                    if rel not in TABLAS:
                        log(f"[recetas] {mod}: receta de una tabla desconocida ({rel}); se ignora")
                        continue
                    rec = _leer_json(os.path.join(carpeta, nom))
                    if not rec or rec.get("version") != VERSION:
                        raise ValueError(f"receta ilegible: {mod}/{rel}")
                    d = duenos.setdefault(rel, {})
                    if rec["formato"] == "packnum":
                        rel_b = rel[:-1] + "b"
                        h, b = aplicar_receta(rec, leer(rel), leer(rel_b), d, mod, avisos, rel)
                        salida[rel], salida[rel_b] = h, b
                    else:
                        salida[rel] = aplicar_receta(rec, leer(rel), None, d, mod, avisos, rel)
    for a in sorted(avisos):
        log("[recetas] aviso: " + a)
    g, av_g = aplicar_guiones(mods_dir, activos, texto, leer, log)
    salida.update(g)
    return salida, sorted(avisos) + av_g


# =========================================================================== guiones (eve)
# Un guion que traen dos o mas mods pasa a "cambios" (guiones_l17.py): cada mod dice que quita,
# que cambia y que mete respecto al guion original, con sus textos de cada idioma.
#   mods/<mod>/recetas/guiones/<id>.json   (+ el original del mod en ajustes/mods_originales)
EVE = "data_iz/script/eve"
EVET = "data_iz/script/en/evet"


def _herr():
    import sys as _s
    aqui = os.path.dirname(os.path.abspath(__file__))
    g = os.path.join(aqui, "generadores_l13")
    if g not in _s.path:
        _s.path.insert(0, g)
    if aqui not in _s.path:
        _s.path.insert(0, aqui)
    import crear_npc_entrenador as C   # noqa: E402
    import guiones_l17 as G            # noqa: E402
    return C, G


def _piezas(C, h, b):
    return dict(C.pk_leer(h, b))


def _guiones_del_mod(dmod):
    """{(id, con): archivo} de los guiones eve que trae el mod (pk/eve/<id>[+otro].lz)."""
    r = {}
    d = os.path.join(dmod, "pk", "eve")
    if os.path.isdir(d):
        for nom in os.listdir(d):
            if not nom.endswith(".lz"):
                continue
            n = nom[:-3]
            con = ""
            if "+" in n:
                n, con = n.split("+", 1)
            if n.isdigit():
                r[(int(n), con)] = os.path.join(d, nom)
    return r


def _textos_mod(dmod, gid, con, idiomas, C, banco):
    """{idioma: evet sin comprimir} del guion de ese mod (si no trae, los del juego)."""
    r = {}
    nom = f"{gid}{'+' + con if con else ''}.lz"
    for l in idiomas:
        p = os.path.join(dmod, "pk", "evet", l, nom)
        r[l] = C.lz10_des(open(p, "rb").read()) if os.path.isfile(p) else C.lz10_des(banco[l][gid])
    return r


def convertir_guiones(mods_dir, originales_dir, base, log=print):
    """Pasa a cambios los guiones que traen dos o mas mods. base(idioma, ruta) como en convertir()."""
    if not os.path.isdir(mods_dir):
        return 0
    mods = [m for m in sorted(os.listdir(mods_dir)) if os.path.isdir(os.path.join(mods_dir, m)) and not m.startswith(".")]
    por_mod = {m: _guiones_del_mod(os.path.join(mods_dir, m)) for m in mods}
    cuantos = {}
    for m, g in por_mod.items():
        for (gid, con) in g:
            cuantos.setdefault(gid, set()).add(m)
            if con:
                cuantos[gid].add(con)
    compartidos = sorted(gid for gid, ms in cuantos.items() if len(ms) > 1)
    hay_recetas = any(os.path.isdir(os.path.join(mods_dir, m, "recetas", "guiones")) for m in mods)
    if not compartidos and not hay_recetas:
        return 0
    C, G = _herr()
    eh, eb = base("en", EVE + ".pkh"), base("en", EVE + ".pkb")
    if eh is None or eb is None:
        log("[recetas] no tengo el paquete de guiones original; los guiones se dejan como estan")
        return 0
    E = _piezas(C, eh, eb)
    idiomas, banco = [], {}
    en_b = base("en", EVET + ".pkb")
    for l in IDIOMAS:
        h, b = base(l, EVET + ".pkh"), base(l, EVET + ".pkb")
        if h is not None and b is not None and (l == "en" or b != en_b):
            idiomas.append(l)
            banco[l] = _piezas(C, h, b)
    # cambios hechos con menos idiomas de los que hay ahora: se vuelven a hacer desde el original
    for m in mods:
        dg = os.path.join(mods_dir, m, "recetas", "guiones")
        if not os.path.isdir(dg):
            continue
        for nom in os.listdir(dg):
            rec = _leer_json(os.path.join(dg, nom)) if nom.endswith(".json") else None
            if rec is None or set(idiomas) <= set(rec.get("idiomas", [])):
                continue
            gid = nom[:-5]
            do = os.path.join(originales_dir, m)
            for carpeta, _, nombres in os.walk(do):
                for n2 in nombres:
                    if n2.split("+")[0].split(".")[0] == gid and ("/pk/eve" in carpeta.replace("\\", "/") or "/pk/evet" in carpeta.replace("\\", "/")):
                        q = os.path.join(carpeta, n2)
                        dest = os.path.join(mods_dir, m, _rel(do, q))
                        os.makedirs(os.path.dirname(dest), exist_ok=True)
                        shutil.move(q, dest)
            os.remove(os.path.join(dg, nom))
            log(f"[recetas] guion {gid} de '{m}': hay idiomas nuevos; se rehace el cambio")
    por_mod = {m: _guiones_del_mod(os.path.join(mods_dir, m)) for m in mods}
    cuantos = {}
    for m, g in por_mod.items():
        for (gid, con) in g:
            cuantos.setdefault(gid, set()).add(m)
            if con:
                cuantos[gid].add(con)
    for m in mods:                                  # los que ya tienen el cambio hecho tambien cuentan
        dg = os.path.join(mods_dir, m, "recetas", "guiones")
        if os.path.isdir(dg):
            for nom in os.listdir(dg):
                if nom.endswith(".json") and nom[:-5].isdigit():
                    cuantos.setdefault(int(nom[:-5]), set()).add(m)
    compartidos = sorted(gid for gid, ms in cuantos.items() if len(ms) > 1 and any(gid == g for g2 in por_mod.values() for (g, _) in g2))
    hechos = 0
    for gid in compartidos:
        if gid not in E:
            log(f"[recetas] guion {gid}: no esta en el juego; se deja como esta")
            continue
        try:
            B = G.leer(C.lz10_des(E[gid]), {l: C.lz10_des(banco[l][gid]) for l in idiomas})
            sueltos, combinados = {}, []
            for m in mods:
                for (g, con), p in por_mod[m].items():
                    if g != gid:
                        continue
                    M = G.leer(C.lz10_des(open(p, "rb").read()), _textos_mod(os.path.join(mods_dir, m), gid, con, idiomas, C, banco))
                    if con:
                        combinados.append((m, con, p, M))
                    else:
                        sueltos[m] = (p, M, G.cambio(B, M, idiomas))
            # cada cambio suelto tiene que reproducir el guion de su mod
            for m, (p, M, c) in sueltos.items():
                eve, evs = G.juntar(B, [(m, c)], idiomas, [], gid)
                dif = G.igual(G.leer(eve, evs), M, idiomas)
                if dif:
                    raise ValueError(f"el cambio de '{m}' no reproduce su guion ({dif})")
            # y los combinados tienen que ser la suma de los sueltos
            for m, con, p, M in combinados:
                if con not in sueltos or m not in sueltos:
                    raise ValueError(f"'{m}' trae {gid}+{con} pero falta la version suelta de alguno")
                av = []
                eve, evs = G.juntar(B, [(con, sueltos[con][2]), (m, sueltos[m][2])], idiomas, av, gid)
                dif = G.igual(G.leer(eve, evs), M, idiomas)
                if dif:
                    raise ValueError(f"{gid}+{con} de '{m}' no es la suma de los dos cambios ({dif})")
        except (ValueError, KeyError, AssertionError) as e:
            log(f"[recetas] guion {gid}: no se puede pasar a cambios: {e}; se deja como esta")
            continue
        # todo bien: se guardan los cambios y se apartan los guiones enteros y sus textos
        for m, (p, M, c) in sueltos.items():
            c["idiomas"] = idiomas
            dmod = os.path.join(mods_dir, m)
            _escribir(os.path.join(dmod, "recetas", "guiones", f"{gid}.json"), json.dumps(c, separators=(",", ":")).encode())
        for m in set(sueltos) | {x[0] for x in combinados}:
            dmod = os.path.join(mods_dir, m)
            for (g, con), p in por_mod[m].items():
                if g != gid:
                    continue
                nom = os.path.basename(p)
                for q in [p] + [os.path.join(dmod, "pk", "evet", l, nom) for l in IDIOMAS]:
                    if os.path.isfile(q):
                        dest = os.path.join(originales_dir, m, _rel(dmod, q))
                        os.makedirs(os.path.dirname(dest), exist_ok=True)
                        shutil.move(q, dest)
        hechos += 1
        log(f"[recetas] guion {gid}: {', '.join(sorted(sueltos))} -> cambios"
            + (f" (combinados comprobados: {len(combinados)})" if combinados else ""))
    return hechos


def aplicar_guiones(mods_dir, activos, texto, leer, log=print):
    """Pone los cambios de guion de los mods activos. leer(ruta) -> archivo ya compuesto.
    Devuelve {ruta: bytes} (eve.pkh/.pkb y evet.pkh/.pkb del idioma) y avisos."""
    cambios = {}
    for m in activos:
        d = os.path.join(mods_dir, m, "recetas", "guiones")
        if os.path.isdir(d):
            for nom in sorted(os.listdir(d)):
                if nom.endswith(".json") and nom[:-5].isdigit():
                    rec = _leer_json(os.path.join(d, nom))
                    if not rec or rec.get("version") != 1:
                        raise ValueError(f"cambio de guion ilegible: {m}/{nom}")
                    cambios.setdefault(int(nom[:-5]), []).append((m, rec))
    if not cambios:
        return {}, []
    C, G = _herr()
    eh, eb = leer(EVE + ".pkh"), leer(EVE + ".pkb")
    th, tb = leer(EVET + ".pkh"), leer(EVET + ".pkb")
    E = C.pk_leer(eh, eb)
    T = C.pk_leer(th, tb)
    Ed, Td = dict(E), dict(T)
    avisos = []
    for gid, lista in sorted(cambios.items()):
        if any(texto not in rec.get("idiomas", []) for _, rec in lista):
            avisos.append(f"guion {gid}: algun cambio no tiene textos en '{texto}'; se deja el guion original "
                          f"(vuelve a generar el mod con ese idioma)")
            continue
        try:
            B = G.leer(C.lz10_des(Ed[gid]), {texto: C.lz10_des(Td[gid])})
            eve, evs = G.juntar(B, lista, [texto], avisos, gid)
        except (ValueError, KeyError) as e:
            avisos.append(f"guion {gid}: no se pudieron poner los cambios: {e}")
            continue
        Ed[gid] = C.lz10_com(eve)
        Td[gid] = C.lz10_com(evs[texto])
        log(f"[recetas] guion {gid}: cambios de {', '.join(m for m, _ in lista)}")
    E = [[i, Ed[i]] for i, _ in E]
    T = [[i, Td[i]] for i, _ in T]
    h2, b2 = C.pk_escribir(eh, E)
    h3, b3 = C.pk_escribir(th, T)
    for a in avisos:
        log("[recetas] aviso: " + a)
    return {EVE + ".pkh": h2, EVE + ".pkb": b2, EVET + ".pkh": h3, EVET + ".pkb": b3}, avisos
