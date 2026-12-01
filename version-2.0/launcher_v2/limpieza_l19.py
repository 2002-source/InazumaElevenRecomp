"""IE1-NTR L19: quitar de la partida lo que puso un mod que ya no esta activo.

Cuando se desactiva (o se borra) un mod que hacia fichables jugadores que el juego original no
deja fichar (Byron, Poseidon, Layton, las gerentes...), al preparar el juego se quitan de la
partida guardada:
  - su ficha (registro de jugador fichado);
  - su sitio en el equipo: si era titular entra el primer suplente, los suplentes suben y al
    final entra un jugador de la reserva (los fichados que no estan en el equipo);
  - su sitio en el equipo de pachangas (entra otro de tus jugadores);
  - si estaba en los resultados de la busqueda de Celia o en un fichaje pendiente de Celia o
    de Nelly, ese encargo se anula.
Ademas, a los jugadores del juego a los que el mod cambio la ropa (uniforme de Raimon, uniforme
gris de las chicas) se les devuelve la ropa del juego original: algunas de esas ropas solo
existen con el mod.

Que jugadores pone cada mod se calcula de sus propios archivos: filas de usearch.dat que en el
juego original no se pueden fichar (+44 = FF) y que el mod si deja fichar. Se apunta en
ajustes/aportes_mods.json para poder limpiar tambien si la carpeta del mod se borra.

Antes de cambiar una partida se guarda una copia en saves/copias_limpieza/.

Formato (codigo del juego, version YEEP):
  - 0x020384E0 escribe la partida: cabecera de 0x40 (CRC-32 de los 60 bytes siguientes en +0),
    bloque en 0x40: +0 = CRC-32 de los bytes 4..0x7F del bloque, +4 = CRC-32 del cuerpo
    (0x7D44 bytes desde 0xC0), +8 = 0x19150A04, +0xC = tamano, +0x17 = miembros (resumen). CRC-32 = 0x020396F8 (polinomio 0x04C11DB7, reflejado, igual que zlib).
  - Cuerpo (desde 0xC0): 0x118C fichados (0x0206DB10: hasta 100 registros de 112 bytes =
    ficha + 96; +4 unidad, 0 = vacio; +0x0E ropa), 0x3D8C equipo (16 unidades u16, fila 0 =
    capitan), 0x3DCC equipo de pachangas (4 unidades u16), 0x094A numero de resultados de la
    busqueda de Celia (& 7) y 0x094C.. sus unidades (0x020CAFE0+0xF6.., hasta 5), variables de
    guion 0x10000+n en 0x55B8 + 4n (0x10011/0x10015 Celia, 0x10016/0x1001B Nelly).
"""
import json
import os
import shutil
import struct
import time
import zlib

VERSION = 1
USEARCH = "data_iz/logic/en/usearch.dat"
UNITBASE = "data_iz/logic/en/unitbase.dat"
FILA_US, FILA_UB = 56, 96
CUERPO, TAM_CUERPO = 0xC0, 0x7D44
FICHAS, N_FICHAS, TAM_FICHA = 0x118C, 100, 112
EQUIPO, PACHANGA = 0x3D8C, 0x3DCC
CELIA_N, CELIA_U = 0x094A, 0x094C
VARS = 0x55B8
TITULARES = 11


# --------------------------------------------------------------------------- que pone cada mod
def _archivo_mod(dmod, idioma, rel):
    for p in (os.path.join(dmod, "idioma", idioma, *rel.split("/")), os.path.join(dmod, *rel.split("/"))):
        if os.path.isfile(p):
            with open(p, "rb") as f:
                return f.read()
    return None


def _filas(d, tam):
    return [d[i:i + tam] for i in range(0, len(d) - tam + 1, tam)]


def aportes_de_mod(dmod, idiomas, base):
    """{'unidades': [...], 'ropa': {unidad: ropa}} o None si el mod no toca jugadores.
    base(idioma, rel) -> archivo original de ese idioma; idiomas = los que se pueden mirar."""
    for idioma in idiomas:
        us_b, us_m = base(idioma, USEARCH), _archivo_mod(dmod, idioma, USEARCH)
        ub_b, ub_m = base(idioma, UNITBASE), _archivo_mod(dmod, idioma, UNITBASE)
        if (us_m is None or us_b is None) and (ub_m is None or ub_b is None):
            continue
        unidades, ropa = set(), {}
        if us_m is not None and us_b is not None and len(us_m) == len(us_b):
            for x, y in zip(_filas(us_b, FILA_US), _filas(us_m, FILA_US)):
                if x[44] == 0xFF and y[44] != 0xFF:
                    unidades.add(struct.unpack_from("<H", y, 42)[0])
        if ub_m is not None and ub_b is not None and len(ub_m) == len(ub_b):
            for x, y in zip(_filas(ub_b, FILA_UB), _filas(ub_m, FILA_UB)):
                if x[0x50:0x52] != y[0x50:0x52]:
                    ropa[struct.unpack_from("<H", y, 0x42)[0]] = struct.unpack_from("<H", y, 0x50)[0]
        cfg = os.path.join(dmod, "fichajes.cfg")
        if os.path.isfile(cfg):
            with open(cfg, encoding="utf-8", errors="replace") as f:
                for linea in f:
                    p = linea.split()
                    if len(p) == 3 and p[0] == "ropa":
                        try:
                            ropa[int(p[1], 16)] = int(p[2], 16)
                        except ValueError:
                            pass
        if not unidades and not ropa:
            return None
        return {"unidades": sorted(unidades), "ropa": {str(u): r for u, r in sorted(ropa.items())}}
    return None


def apuntar_aportes(root, idiomas, base, log=print):
    """Mira todos los mods de ajustes/mods y actualiza ajustes/aportes_mods.json."""
    d = os.path.join(root, "ajustes")
    ruta = os.path.join(d, "aportes_mods.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            ap = json.load(f)
        if ap.get("version") != VERSION:
            ap = {"version": VERSION, "mods": {}}
    except (OSError, ValueError):
        ap = {"version": VERSION, "mods": {}}
    mods = os.path.join(d, "mods")
    cambio = False
    for m in sorted(os.listdir(mods)) if os.path.isdir(mods) else []:
        dm = os.path.join(mods, m)
        if not os.path.isdir(dm) or m.startswith("."):
            continue
        a = aportes_de_mod(dm, idiomas, base)
        if a is None:
            continue
        if ap["mods"].get(m) != a:
            ap["mods"][m] = a
            cambio = True
    if cambio:
        tmp = ruta + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(ap, f, indent=1)
        os.replace(tmp, ruta)
    return ap


# --------------------------------------------------------------------------- partida
def _u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def _u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def comprobar(d):
    if len(d) < 0x10000 or d[4:17] != b"INAZUMA_11_EU":
        return "no es una partida del Inazuma Eleven 1 europeo"
    if _u32(d, 0) != zlib.crc32(d[4:0x40]):
        return "la cabecera no cuadra (CRC)"
    # lo mismo que mira el juego al cargar (0x020395A8)
    if _u32(d, 0x48) != 0x19150A04 or _u32(d, 0x4C) != 0x7DC4 or _u32(d, 0x90) != 0x5210:
        return "el bloque de datos no cuadra"
    if _u32(d, 0x44) != zlib.crc32(d[CUERPO:CUERPO + TAM_CUERPO]):
        return "los datos no cuadran (CRC)"
    if _u32(d, 0x40) != zlib.crc32(d[0x44:CUERPO]):
        return "la cabecera del bloque no cuadra (CRC)"
    if _u32(d, 0x8C) and _u32(d, 0x8C) != zlib.crc32(d[0x7E04:0x7E04 + 0x5210]):
        return "la segunda parte no cuadra (CRC)"
    return None


def limpiar_partida(d, quitar, ropa_vieja):
    """d = bytes de la partida. quitar = set de unidades; ropa_vieja = {unidad: (ropas del mod, ropa del juego)}.
    Devuelve (bytes nuevos o None si no hay nada que cambiar, lista de cambios)."""
    s = bytearray(d)
    B = CUERPO
    cambios = []
    fichas = [bytes(s[B + FICHAS + TAM_FICHA * k:B + FICHAS + TAM_FICHA * (k + 1)]) for k in range(N_FICHAS)]
    tuyas = [_u16(f, 4) for f in fichas if _u16(f, 4)]
    quitadas = [u for u in tuyas if u in quitar]
    # ropa del juego para los que se quedan
    nuevas = []
    for f in fichas:
        u = _u16(f, 4)
        if not u:
            continue
        if u in quitar:
            continue
        if u in ropa_vieja:
            del_mod, del_juego = ropa_vieja[u]
            r = _u16(f, 0x0E)
            if r in del_mod and r != del_juego:
                f = bytearray(f)
                struct.pack_into("<H", f, 0x0E, del_juego)
                f = bytes(f)
                cambios.append(f"jugador {u:#x}: ropa {r:#x} -> {del_juego:#x} (la del juego)")
        nuevas.append(f)
    for u in quitadas:
        cambios.append(f"jugador {u:#x}: quitado de la partida")
    for k in range(N_FICHAS):
        s[B + FICHAS + TAM_FICHA * k:B + FICHAS + TAM_FICHA * (k + 1)] = nuevas[k] if k < len(nuevas) else bytes(TAM_FICHA)
    quedan = [_u16(f, 4) for f in nuevas]
    # equipo: titulares, suplentes y reserva
    eq = [_u16(s, B + EQUIPO + 2 * i) for i in range(16)]
    if any(u in quitar for u in eq):
        antes = list(eq)
        reserva = [u for u in quedan if u not in eq]
        suplentes = [u for u in eq[TITULARES:] if u and u not in quitar]
        nuevo = []
        for u in eq[:TITULARES]:
            if u and u in quitar:
                u = suplentes.pop(0) if suplentes else (reserva.pop(0) if reserva else 0)
            nuevo.append(u)
        while len(suplentes) < 16 - TITULARES and reserva:
            suplentes.append(reserva.pop(0))
        nuevo += suplentes + [0] * (16 - TITULARES - len(suplentes))
        for i, u in enumerate(nuevo):
            struct.pack_into("<H", s, B + EQUIPO + 2 * i, u)
        cambios.append("equipo: " + " ".join(f"{u:#x}" for u in antes) + " -> " + " ".join(f"{u:#x}" for u in nuevo))
    # equipo de pachangas (4)
    pa = [_u16(s, B + PACHANGA + 2 * i) for i in range(4)]
    if any(u in quitar for u in pa):
        eq = [_u16(s, B + EQUIPO + 2 * i) for i in range(16)]
        libres = [u for u in eq + quedan if u and u not in pa]
        nuevo = []
        for u in pa:
            if u in quitar:
                u = libres.pop(0) if libres else 0
                while u and u in nuevo:
                    u = libres.pop(0) if libres else 0
            nuevo.append(u)
        for i, u in enumerate(nuevo):
            struct.pack_into("<H", s, B + PACHANGA + 2 * i, u)
        cambios.append("pachangas: " + " ".join(f"{u:#x}" for u in pa) + " -> " + " ".join(f"{u:#x}" for u in nuevo))
    # resultados de la busqueda de Celia
    n = _u16(s, B + CELIA_N)
    cuantos = min(n & 7, 5)
    res = [_u16(s, B + CELIA_U + 2 * i) for i in range(cuantos)]
    if any(u in quitar for u in res):
        res2 = [u for u in res if u not in quitar]
        for i in range(5):
            struct.pack_into("<H", s, B + CELIA_U + 2 * i, res2[i] if i < len(res2) else 0)
        struct.pack_into("<H", s, B + CELIA_N, (n & ~7) | len(res2))
        cambios.append(f"busqueda de Celia: {len(res)} -> {len(res2)} resultados")

    def var(i):
        return _u32(s, B + VARS + 4 * (i - 0x10000))

    def poner(i, v):
        struct.pack_into("<I", s, B + VARS + 4 * (i - 0x10000), v)
    if var(0x10011) in quitar and var(0x10015) in (2, 3, 4):
        cambios.append(f"encargo de Celia anulado (jugador {var(0x10011):#x}, estado {var(0x10015)})")
        poner(0x10015, 1)
        poner(0x10011, 0)
    elif var(0x10015) == 2 and any(u in quitar for u in res) and not any(u not in quitar for u in res):
        poner(0x10015, 1)
    if var(0x10016) in quitar and var(0x1001B) == 3:
        cambios.append(f"fichaje pendiente de Nelly anulado (jugador {var(0x10016):#x})")
        poner(0x1001B, 1)
        poner(0x10016, 0)
    if not cambios:
        return None, []
    if s[0x57] == len(tuyas):                    # resumen de la pantalla de cargar: "Miembros"
        s[0x57] = len(quedan)
    # sumas de control: cuerpo (bloque +4) y despues la cabecera del bloque (bloque +0 = CRC de
    # los bytes 4..0x7F del bloque, que incluyen la del cuerpo; 0x0203841C / 0x02038E80)
    struct.pack_into("<I", s, 0x44, zlib.crc32(bytes(s[CUERPO:CUERPO + TAM_CUERPO])))
    struct.pack_into("<I", s, 0x40, zlib.crc32(bytes(s[0x44:CUERPO])))
    return bytes(s), cambios


def ropa_del_juego(ub):
    """{unidad: ropa} de unitbase.dat original."""
    r = {}
    if ub:
        for f in _filas(ub, FILA_UB):
            r.setdefault(struct.unpack_from("<H", f, 0x42)[0], struct.unpack_from("<H", f, 0x50)[0])
    return r


def limpiar(saves_dir, activos, aportes, ub_original, log=print):
    """Limpia las partidas de saves_dir de lo que pusieron los mods que no estan activos."""
    activos = set(activos)
    quitar, ropa = set(), {}
    siguen, ropa_activa = set(), set()
    for m, a in aportes.get("mods", {}).items():
        if m in activos:
            siguen.update(a.get("unidades", []))
            ropa_activa.update(int(u) for u in a.get("ropa", {}))
    for m, a in aportes.get("mods", {}).items():
        if m in activos:
            continue
        quitar.update(u for u in a.get("unidades", []) if u not in siguen)
        for u, r in a.get("ropa", {}).items():
            u = int(u)
            if u not in ropa_activa:
                ropa.setdefault(u, set()).add(r)
    if not quitar and not ropa:
        return {}
    juego = ropa_del_juego(ub_original)
    ropa_vieja = {u: (rs, juego[u]) for u, rs in ropa.items() if u in juego}
    hecho = {}
    if not os.path.isdir(saves_dir):
        return hecho
    for nom in sorted(os.listdir(saves_dir)):
        p = os.path.join(saves_dir, nom)
        if not nom.lower().endswith(".sav") or not os.path.isfile(p):
            continue
        with open(p, "rb") as f:
            d = f.read()
        mal = comprobar(d)
        if mal:
            log(f"[limpieza] {nom}: no se toca ({mal})")
            continue
        nueva, cambios = limpiar_partida(d, quitar, ropa_vieja)
        if nueva is None:
            continue
        if comprobar(nueva):
            log(f"[limpieza] {nom}: no se toca (el resultado no cuadra)")
            continue
        copias = os.path.join(saves_dir, "copias_limpieza")
        os.makedirs(copias, exist_ok=True)
        copia = os.path.join(copias, f"{nom[:-4]}_{time.strftime('%Y%m%d_%H%M%S')}.sav")
        shutil.copy2(p, copia)
        tmp = p + ".tmp"
        with open(tmp, "wb") as f:
            f.write(nueva)
        os.replace(tmp, p)
        log(f"[limpieza] {nom}: copia en saves/copias_limpieza/{os.path.basename(copia)}")
        for c in cambios:
            log(f"[limpieza] {nom}: {c}")
        hecho[nom] = cambios
    return hecho


def carpeta_partidas(root):
    """La misma que usa el lanzador: carpeta 'saves' junto al ejecutable del juego (lanzador.ini 'runner')."""
    runner = "../build/cmake-rel/game/Inazuma Eleven Recomp.exe"
    ini = os.path.join(root, "lanzador.ini")
    if os.path.isfile(ini):
        with open(ini, encoding="utf-8-sig", errors="replace") as f:
            for linea in f:
                if "=" in linea and not linea.lstrip().startswith(("#", ";", "[")):
                    k, v = linea.split("=", 1)
                    if k.strip() == "runner" and v.strip():
                        runner = v.strip()
    p = runner if os.path.isabs(runner) else os.path.join(root, runner)
    return os.path.join(os.path.dirname(os.path.normpath(p)), "saves")


def preparar(root, activos, texto, base_texto, base_en, log=print):
    """Lo llama el lanzador (roms_l6 prepare). Nunca para el arranque: si algo falla, lo dice y sigue."""
    try:
        def base(idioma, rel):
            return base_texto(rel) if idioma == texto else (base_en(rel) if idioma == "en" else None)
        aportes = apuntar_aportes(root, [texto] + (["en"] if texto != "en" else []), base, log)
        return limpiar(carpeta_partidas(root), activos, aportes, base_texto(UNITBASE), log)
    except Exception as e:                       # noqa: BLE001
        log(f"[limpieza] no se pudo revisar la partida ({type(e).__name__}: {e}); no se ha tocado")
        return {}
