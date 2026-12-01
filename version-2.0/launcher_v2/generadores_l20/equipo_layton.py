"""Equipo Layton en Fichajes imposibles (lo llama crear_fichajes_imposibles.py).

Solo con la ROM japonesa: sus retratos (face2d/fac 28100-28600) y los datos de graficos de
unitbase (+0x40..+0x5D de las filas 228-233) solo estan en la japonesa. Sin ella el mod se
genera sin el Equipo Layton (siguen sin poder ficharse, como en el juego). Todo lo demas se
saca de la ROM europea de cada persona al generar (nada del cartucho va en este archivo):
  - unitbase.dat (cada idioma): apodo, datos japoneses, cuerpo de retrato y 3D propios
    (+0x46/+0x4E = 40), ropa de NPC 0x3D (la japonesa), Flora chica, colegio propio (+0x41).
  - usearch.dat: apodo, rango 96 (tras el final, nivel 10 como las gerentes), su guion de
    ojeo, posicion, marca de album (+0x31 |= 2), elemento (unitbase +0x5A) y grupo de Shadow.
  - unitstat.dat: estadisticas y supertecnicas del catalogo (MOD_LAYTON_CONFIG160).
  - unitbase.STR: descripciones; uschool/schinfo: colegio "Trotamundos dimensional" (hueco 15,
    +0x27 = 1); clubinfo (es/fr/it): club en una linea en el ojeo.
  - pic3d/ih: iconos de las listas (cabeza del mapa + paleta pph, ver icono()).
  - face2d/fab y model/char pbb/psb: variante 40 = cuerpo de retrato vacio (copia de 99990000)
    y cuerpo 3D minimo (copia de 120000/120200) para todas las ropas del juego.
  - layton_guiones.py: guiones de ojeo con Celia, pachangas, Centro Centella y bloqueo.
  - fichajes.cfg: "ropa" (en tu equipo, uniforme de Raimon; Flora el gris) y "nombre 259/260".
"""
import struct, sys
import layton_guiones
from layton_dialogos_es import D as D_ES, PISTA as P_ES
from layton_dialogos_tr import T as T_TR

JUG = [(228, 0x119, "Layton"), (229, 0x11A, "Luke"), (230, 0x11B, "Anthony"),
       (231, 0x11C, "Don Paolo"), (232, 0x11D, "Flora"), (233, 0x11E, "Chelmey")]
FILAS_JP = range(228, 234)
STATS = {281: ((31, 185), (49, 185), [(13, 60), (9, 62), (12, 70), (16, 68), (14, 61), (11, 75), (11, 64)], 480, [(167, 1), (139, 16), (177, 36), (208, 58)]), 282: ((28, 170), (43, 160), [(11, 53), (10, 64), (9, 56), (16, 70), (17, 77), (9, 65), (10, 62)], 467, [(213, 1), (175, 12), (127, 24), (194, 36)]), 283: ((30, 180), (47, 175), [(16, 74), (11, 72), (9, 54), (14, 60), (13, 60), (9, 64), (10, 61)], 465, [(214, 1), (101, 18), (200, 36), (139, 44)]), 284: ((34, 205), (53, 200), [(12, 57), (10, 65), (11, 65), (13, 56), (11, 49), (11, 76), (13, 77)], 460, [(136, 1), (112, 12), (217, 30), (196, 42)]), 285: ((27, 165), (45, 170), [(11, 52), (8, 54), (11, 69), (18, 78), (16, 72), (8, 58), (10, 59)], 462, [(232, 1), (214, 12), (137, 32), (209, 50)]), 286: ((32, 195), (41, 155), [(11, 52), (10, 69), (11, 67), (13, 56), (11, 51), (8, 60), (12, 70)], 440, [(134, 1), (113, 10), (157, 24), (155, 42)])}
DESC = {281: {'es': 'Profesor de arqueología y genio de los\nenigmas. Todo un caballero inglés.', 'en': 'An archaeology professor and brilliant\npuzzle solver. A true English gentleman.', 'fr': "Professeur d'archéologie et génie des\nénigmes. Un vrai gentleman anglais.", 'de': 'Archäologieprofessor und genialer\nRätsellöser. Ein wahrer Gentleman.', 'it': 'Professore di archeologia e genio degli\nenigmi. Un vero gentiluomo inglese.'}, 282: {'es': 'Aprendiz del profesor Layton. Tiene el\ndon de hablar con los animales.', 'en': "Professor Layton's apprentice. He can\ncommunicate with animals.", 'fr': 'Apprenti du professeur Layton. Il sait\nparler aux animaux.', 'de': 'Professor Laytons Assistent. Er kann mit\nTieren sprechen.', 'it': 'Apprendista del professor Layton. Sa\nparlare con gli animali.'}, 283: {'es': 'Antiguo duque de Folsense. Esconde un\npasado triste tras su elegancia.', 'en': 'The former Duke of Folsense. A sad past\nlies behind his elegance.', 'fr': 'Ancien duc de Folsense. Son élégance\ncache un passé bien triste.', 'de': 'Einstiger Herzog von Folsense. Hinter\nseiner Eleganz liegt Trauer.', 'it': 'Ex duca di Folsense. Dietro la sua\neleganza si cela un passato triste.'}, 284: {'es': 'Científico e inventor, eterno rival de\nLayton. Un maestro del disfraz.', 'en': "A scientist and inventor, Layton's eternal\nrival. A master of disguise.", 'fr': 'Savant et inventeur, éternel rival de\nLayton. Un maître du déguisement.', 'de': 'Forscher und Erfinder, Laytons ewiger\nRivale. Ein Meister der Verkleidung.', 'it': 'Scienziato e inventore, eterno rivale di\nLayton. Maestro del travestimento.'}, 285: {'es': 'Hija del barón Reinhold. Creció en un\npueblo habitado por autómatas.', 'en': "Baron Reinhold's daughter. She grew up\nin a village of automatons.", 'fr': "Fille du baron Reinhold. Elle a grandi dans\nun village d'automates.", 'de': 'Tochter von Baron Reinhold. Sie wuchs in\neinem Dorf voller Automaten auf.', 'it': 'Figlia del barone Reinhold. È cresciuta in\nun villaggio di automi.'}, 286: {'es': 'Estricto inspector de Scotland Yard.\nSiempre saca conclusiones precipitadas.', 'en': 'A stern Scotland Yard inspector, always\njumping to conclusions.', 'fr': 'Inspecteur strict de Scotland Yard. Il tire\ntoujours des conclusions hâtives.', 'de': 'Strenger Inspektor von Scotland Yard.\nEr zieht stets voreilige Schlüsse.', 'it': 'Severo ispettore di Scotland Yard. Trae\nsempre conclusioni affrettate.'}}
POS = {0x119: 2, 0x11A: 3, 0x11B: 4, 0x11C: 2, 0x11D: 3, 0x11E: 2}   # 1 portero, 2 defensa, 3 medio, 4 delantero (como en la japonesa)
TAM = {0x119: 0, 0x11A: 2, 0x11B: 0, 0x11C: 0, 0x11D: 0, 0x11E: 0}   # tamano (+0x54 de los datos japoneses): se comprueba
ROPA_MAPA = {0x119: 0x191, 0x11A: 0x191, 0x11B: 0x191, 0x11C: 0x191, 0x11D: 0x195, 0x11E: 0x191}   # en tu equipo (fichajes.cfg "ropa")
ROPA_NPC = 0x3D
GUIONES_OJEO = {0x119: 10050008, 0x11A: 90000005, 0x11B: 90000006, 0x11C: 90000007, 0x11D: 63000380, 0x11E: 63000450}
CLUB = 15                                     # hueco libre de schinfo.dat
CLUB_NOMBRE = {"es": "Trotamundos dimensional", "en": "Dimensional Traveller", "fr": "Voyageur du multivers", "de": "Wandrer der Dimensionen", "it": "Viaggiatore tra i mondi"}   # espacio en la posicion 11 (el ojeo parte el nombre en rec[0:11] / rec[12:23])
GRUPO_SHADOW = (30, 0)                        # usearch +0x2E/+0x2F de Shadow (club "volver a casa")
RANGO = 96
FLORA = 0x11D
V_RETRATO = V_3D = 40
CURVA = 1
TABLA = {'È': 0xd8, 'â': 0xb3, 'ä': 0xb5, 'é': 0xba, 'í': 0xbe, 'î': 0xbf, 'ó': 0xc4, 'ö': 0xc7, 'ü': 0xcc}

def a_juego(t):
    o = bytearray()
    for ch in t:
        if ch in TABLA: o.append(TABLA[ch])
        elif ord(ch) < 0x80: o.append(ord(ch))
        else: raise ValueError(f"letra no admitida {ch!r}")
    return bytes(o)


def _px(buf, w, x, y):
    b = buf[(y * w + x) // 2]
    return (b >> 4) if x & 1 else (b & 15)

def icono(N, pch_pieza, paleta, plantilla):
    """Icono de las listas (pic3d/ih: PAC tipo 3 de 592 bytes, 32 x 32 a 4 bpp en +0x20,
    paleta en +0x220) a partir de la cabeza del mapa, como los del juego: el fotograma 0 de
    la pieza pch (cabecera +0xC = inicio de los pixeles; su registro 0x10, 0x1F, ancho, alto
    da el tamano: 32 x 16 o 16 x 16), centrado a lo ancho y con la ultima fila en la 23, con
    la paleta pph de la unidad. 'plantilla' = un icono del juego descomprimido (cabecera y
    cola del PAC, iguales en todos)."""
    d = N.lz10_des(pch_pieza)
    ini = struct.unpack_from("<I", d, 0xC)[0]
    i = d.find(b"\x10\x00\x1f\x00", 0x20, ini)
    if i < 0: raise ValueError("cabeza sin registro de fotograma")
    w, h = struct.unpack_from("<HH", d, i + 4)
    if w not in (16, 32) or h not in (16, 32): raise ValueError(f"fotograma de {w}x{h}")
    img = d[ini:ini + w * h // 2]
    pts = [(x, y) for y in range(h) for x in range(w) if _px(img, w, x, y)]
    if not pts: raise ValueError("cabeza vacia")
    mn = min(x for x, _ in pts); mx = max(x for x, _ in pts); ab = max(y for _, y in pts)
    dx, dy = (33 - (mx - mn + 1)) // 2 - mn, 23 - ab
    px = bytearray(0x200)
    for x, y in pts:
        X, Y = x + dx, y + dy
        if 0 <= X < 32 and 0 <= Y < 32:
            v = _px(img, w, x, y); o = Y * 16 + X // 2
            px[o] = (px[o] & 0x0F) | (v << 4) if X & 1 else (px[o] & 0xF0) | v
    if len(plantilla) != 592 or len(paleta) != 32: raise ValueError("icono o paleta con tamano raro")
    return bytes(plantilla[:0x20]) + bytes(px) + bytes(paleta) + bytes(plantilla[0x240:])

def arreglar_clubes(d, lang, en):
    """clubinfo.dat (32 clubes de 32 bytes): el ojeo parte el nombre del club en len-4 (regla
    del ingles; el recomp corre con el idioma 0, codigo 0x0209D668) y en espanol, frances e
    italiano salia "Club de fu / tbol". Con 4 espacios al final cabe en una linea. No se
    tocan los que acaban en una palabra de 4 letras (ya salen bien), los que no estan
    traducidos (relleno japones) ni nada con \\n (la lista de Celia lo pinta encima).
    it 11 "Club di ginnastica ritmica" -> "Club di ginnastica r." como el espanol."""
    if lang not in ("es", "fr", "it"): return d
    d = bytearray(d)
    for i in range(32):
        nom_en = bytes(en[i * 32:i * 32 + 31]).split(b"\0")[0]
        nom = bytes(d[i * 32:i * 32 + 31]).split(b"\0")[0]
        if not (len(nom_en) >= 4 and 65 <= nom_en[0] <= 90): continue      # sin traducir: relleno japones
        if not (len(nom) >= 4 and 65 <= nom[0] <= 90): continue
        if nom.endswith(b"    "): continue
        if lang == "it" and nom == b"Club di ginnastica ritmica": nom = b"Club di ginnastica r."
        if len(nom) >= 5 and nom[-5:-4] == b" " and nom[-4:].isalpha(): continue   # ultima palabra de 4 letras
        nuevo = nom + b"    "
        if len(nuevo) > 31: continue
        d[i * 32:i * 32 + 31] = nuevo.ljust(31, b"\0")
    return bytes(d)


# ----------------------------------------------------------------------- datos de la japonesa
def datos_jp_de_rom(N, rom_jp):
    """{"fac": {28100: pieza, ...}, "unitbase": {228: 30 bytes, ...}} de la ROM japonesa."""
    if rom_jp[12:16] != b"YEEJ": raise ValueError("no es la ROM japonesa del Inazuma Eleven 1 (YEEJ)")
    fac = dict(N.pk_leer(N.archivo_rom(rom_jp, "/data_iz/face2d/fac.pkh"), N.archivo_rom(rom_jp, "/data_iz/face2d/fac.pkb")))
    ub = N.archivo_rom(rom_jp, "/data_iz/logic/unitbase.dat")
    r = {"fac": {}, "unitbase": {}}
    for fila, u, nom in JUG:
        if struct.unpack_from("<H", ub, fila * 96 + 0x42)[0] != u: raise ValueError(f"la japonesa no tiene a {nom} en la fila {fila}")
        r["unitbase"][fila] = bytes(ub[fila * 96 + 0x40:fila * 96 + 0x5E])
        cara = u * 100
        if cara not in fac: raise ValueError(f"la japonesa no trae el retrato {cara}")
        r["fac"][cara] = fac[cara]
    return r

def datos_jp_de_carpeta(carpeta):
    """Lo mismo, de la carpeta que deja el lanzador al importar la japonesa (layton_jp_l20.py)."""
    import json, os, hashlib
    m = json.load(open(os.path.join(carpeta, "manifest.json"), encoding="utf-8"))
    leer = {}
    for k, h in m["files"].items():
        d = open(os.path.join(carpeta, *k.split("/")), "rb").read()
        if hashlib.sha256(d).hexdigest() != h: raise ValueError(f"{k}: no cuadra con el manifiesto")
        leer[k] = d
    ub = leer["unitbase_228_233.bin"]
    return {"fac": {u * 100: leer[f"fac/{u * 100}.lz"] for _, u, _ in JUG},
            "unitbase": {fila: ub[30 * k:30 * (k + 1)] for k, (fila, _, _) in enumerate(JUG)}}


# ----------------------------------------------------------------------- todo en el mod
def aplicar(N, G, rom, de_idioma, idiomas, salida, jp, log=print):
    """Anade el Equipo Layton a la salida de construir() ({ruta del mod: datos})."""
    base = lambda rel: N.archivo_rom(rom, "/" + rel)
    idioma = lambda l, rel: de_idioma(l, "/" + rel)
    def actual(rel, si_no):
        return bytearray(salida[rel] if rel in salida else si_no())
    ub_por_idioma = {}
    for l in idiomas:
        rel = f"idioma/{l}/data_iz/logic/en/unitbase.dat"
        d = actual(rel, lambda: idioma(l, "data_iz/logic/en/unitbase.dat"))
        if len(d) != 230400: raise ValueError(f"[{l}] unitbase.dat con un tamano raro")
        for fila, u, nom in JUG:
            o = fila * 96
            if struct.unpack_from("<H", d, o + 0x42)[0] != u: raise ValueError(f"[{l}] unitbase: la fila {fila} no es {nom}")
            d[o + 0x20:o + 0x40] = nom.encode().ljust(32, b"\0")
            d[o + 0x40:o + 0x5E] = jp["unitbase"][fila]
            if d[o + 0x54] != TAM[u]: raise ValueError(f"tamano de {nom} inesperado")
            d[o + 0x46] = V_RETRATO                     # cuerpo del retrato (vacio: su cara trae la ropa)
            d[o + 0x4E] = V_3D                          # cuerpo 3D (el minimo de los trajes)
            struct.pack_into("<H", d, o + 0x50, ROPA_NPC)   # ropa de NPC de la japonesa
            if u == FLORA: d[o + 0x52] = 2             # chica
            d[o + 0x41] = CLUB                          # colegio (= uschool.dat)
        salida[rel] = bytes(d); ub_por_idioma[l] = d
    for l in idiomas:
        rel = f"idioma/{l}/data_iz/logic/en/usearch.dat"
        d = actual(rel, lambda: idioma(l, "data_iz/logic/en/usearch.dat"))
        ub = ub_por_idioma[l]
        for fila, u, nom in JUG:
            filas = [k for k in range(len(d) // 56) if struct.unpack_from("<H", d, k * 56 + 0x2A)[0] == u]
            if len(filas) != 1: raise ValueError(f"[{l}] usearch: {len(filas)} filas de {nom}")
            o = filas[0] * 56
            d[o:o + 16] = nom.encode().ljust(16, b"\0")
            d[o + 0x2C] = RANGO
            d[o + 0x30] = 1
            struct.pack_into("<I", d, o + 0x34, GUIONES_OJEO[u])
            d[o + 0x2D] = POS[u]                        # album: posicion, marca, elemento y grupo
            d[o + 0x31] |= 2
            struct.pack_into("<H", d, o + 0x28, ub[fila * 96 + 0x5A])
            d[o + 0x2E], d[o + 0x2F] = GRUPO_SHADOW
        salida[rel] = bytes(d)
    # estadisticas y supertecnicas (igual en todos los idiomas)
    rel = "data_iz/logic/en/unitstat.dat"
    d = actual(rel, lambda: base(rel))
    if len(d) != 192000: raise ValueError("unitstat.dat con un tamano raro")
    for fila, u, nom in JUG:
        o = fila * 80; pe, pt, st, tope, tec = STATS[u]
        struct.pack_into("<HHB", d, o + 0, pe[0], pe[1], CURVA)
        struct.pack_into("<HHB", d, o + 8, pt[0], pt[1], CURVA)
        for k, (a, b) in enumerate(st): d[o + 0x10 + 4 * k:o + 0x14 + 4 * k] = bytes((a, b, CURVA, 0))
        for k, (t, n) in enumerate(tec): struct.pack_into("<HBB", d, o + 0x2C + 4 * k, t, n, 0)
        struct.pack_into("<H", d, o + 0x3C, tope)
    salida[rel] = bytes(d)
    en_club = base("data_iz/logic/en/clubinfo.dat")
    for l in idiomas:
        rel = f"idioma/{l}/data_iz/logic/en/unitbase.STR"
        d = actual(rel, lambda: idioma(l, "data_iz/logic/en/unitbase.STR"))
        if len(d) != 307200: raise ValueError(f"[{l}] unitbase.STR con un tamano raro")
        for fila, u, nom in JUG:
            t = a_juego(DESC[u][l])
            if len(t) > 127: raise ValueError("descripcion larga")
            d[fila * 128:(fila + 1) * 128] = t.ljust(128, b"\0")
        salida[rel] = bytes(d)
        rel = f"idioma/{l}/data_iz/logic/en/uschool.dat"
        d = actual(rel, lambda: idioma(l, "data_iz/logic/en/uschool.dat"))
        if len(d) != 2400: raise ValueError(f"[{l}] uschool.dat con un tamano raro")
        for fila, u, nom in JUG: d[fila] = CLUB
        salida[rel] = bytes(d)
        rel = f"idioma/{l}/data_iz/logic/en/schinfo.dat"
        d = actual(rel, lambda: idioma(l, "data_iz/logic/en/schinfo.dat"))
        if len(d) != 3072: raise ValueError(f"[{l}] schinfo.dat con un tamano raro")
        o = CLUB * 48
        nombre = a_juego(CLUB_NOMBRE[l])
        if any(d[o:o + 48]) and bytes(d[o:o + 0x27]).rstrip(b"\0") != nombre:
            raise ValueError(f"[{l}] schinfo: el hueco {CLUB} de los colegios ya esta ocupado")
        d[o:o + 48] = nombre.ljust(0x27, b"\0") + b"\x01" + bytes(8)   # +0x27 = 1: el album lo mira
        salida[rel] = bytes(d)
        if l in ("es", "fr", "it"):
            rel = f"idioma/{l}/data_iz/logic/en/clubinfo.dat"
            d = actual(rel, lambda: idioma(l, "data_iz/logic/en/clubinfo.dat"))
            if len(d) != 1024: raise ValueError(f"[{l}] clubinfo.dat con un tamano raro")
            nuevo = arreglar_clubes(bytes(d), l, en_club)
            if nuevo != bytes(d): salida[rel] = nuevo
    # iconos de las listas
    ih, ib = base("data_iz/pic3d/ih.pkh"), base("data_iz/pic3d/ih.pkb")
    n = struct.unpack_from("<H", ih, 0x16)[0]; hueco = struct.unpack_from("<I", ih, 0x1C)[0]
    if ih[:7] != b"PackNum" or ih[0x12] != 2 or hueco != 608 or len(ib) != n * hueco: raise ValueError("ih.pkh con un formato raro")
    ent = {}
    for k in range(n):
        i, t = struct.unpack_from("<II", ih, 0x30 + 8 * k); ent[i] = (t, bytes(ib[k * hueco:(k + 1) * hueco]))
    cierre = bytes(ih[0x30 + 8 * n:])
    plantilla = N.lz10_des(ent[min(ent)][1][:ent[min(ent)][0]])
    pch = dict(N.pk_leer(base("data_iz/spr/char/pch.pkh"), base("data_iz/spr/char/pch.pkb")))
    ph, pb = base("data_iz/spr/char/pph.pkh"), base("data_iz/spr/char/pph.pkb")
    if ph[0x12] != 3: raise ValueError("pph.pkh con un formato raro")
    pid = [struct.unpack_from("<I", ph, 0x30 + 4 * k)[0] for k in range(struct.unpack_from("<H", ph, 0x16)[0])]
    tam_pal = struct.unpack_from("<I", ph, 0x1C)[0]
    ub_en = ub_por_idioma["en"]
    for fila, u, nom in JUG:
        clave = struct.unpack_from("<H", ub_en, fila * 96 + 0x44)[0]
        cabeza = struct.unpack_from("<H", ub_en, fila * 96 + 0x48)[0] * 100
        if u not in pid or cabeza not in pch: raise ValueError(f"falta la cabeza o la paleta de {nom}")
        k = pid.index(u)
        z = N.lz10_com(icono(N, pch[cabeza], pb[k * tam_pal:k * tam_pal + 32], plantilla))
        if len(z) > hueco: raise ValueError("icono demasiado grande")
        ent[clave] = (len(z), z.ljust(hueco, b"\xff"))
    h2 = bytearray(ih[:0x30]); b2 = bytearray()
    for i in sorted(ent):
        h2 += struct.pack("<II", i, ent[i][0]); b2 += ent[i][1]
    h2 += cierre
    struct.pack_into("<H", h2, 0x10, len(h2)); struct.pack_into("<H", h2, 0x16, len(ent))   # u16: +0x12 (tipo 2) se queda
    salida["data_iz/pic3d/ih.pkh"] = bytes(h2); salida["data_iz/pic3d/ih.pkb"] = bytes(b2)
    # retratos (japonesa), cuerpo de retrato vacio y cuerpo 3D minimo para todas las ropas
    for cara, pieza in jp["fac"].items():
        salida[f"pk/face2d/fac/{cara}.lz"] = pieza
    ws = base("data_iz/logic/wearset.dat")
    bases = sorted({ws[i * 12] * 1000000 + ws[i * 12 + 1] * 10000 for i in range(len(ws) // 12)})
    cuerpos = sorted({ws[i * 12 + 8] for i in range(len(ws) // 12)})
    tams = sorted(set(TAM.values()))
    fab = dict(N.pk_leer(base("data_iz/face2d/fab.pkh"), base("data_iz/face2d/fab.pkb")))
    for b in bases:
        for t in tams: salida[f"pk/face2d/fab/{b + t * 100 + V_RETRATO}.lz"] = fab[99990000]
    for p in ("pbb", "psb"):
        mod3d = dict(N.pk_leer(base(f"data_iz/model/char/{p}.pkh"), base(f"data_iz/model/char/{p}.pkb")))
        for c in cuerpos:
            for t in tams: salida[f"pk/model/char/{p}/{c * 10000 + t * 100 + V_3D}.lz"] = mod3d[120000 + t * 100]
    # guiones de ojeo, pachangas, Centro Centella y bloqueo
    nuevos, cfg_g = layton_guiones.generar(G, N, base, idioma, idiomas, lambda rel: salida.get(rel),
                                           layton_guiones.entradas(D_ES, P_ES, T_TR))
    salida.update(nuevos)
    cfg = [x for x in salida.get("fichajes.cfg", b"").decode("utf-8").splitlines()
           if not x.startswith(("nombre 259 ", "nombre 260 ")) and not any(x.split()[:2] == ["ropa", f"{u:x}"] for u in ROPA_MAPA)]
    cfg.append("# equipo layton: en tu equipo con el uniforme; nombre del rival en sus pachangas")
    cfg += [f"ropa {u:x} {r:x}" for u, r in ROPA_MAPA.items()] + cfg_g
    salida["fichajes.cfg"] = ("\n".join(cfg) + "\n").encode()
    log(f"Equipo Layton: {len(JUG)} jugadores, retratos de la japonesa, {len(bases) * len(tams)} cuerpos de retrato "
        f"y {2 * len(cuerpos) * len(tams)} cuerpos 3D")
