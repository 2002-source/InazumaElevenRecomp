"""Fase 2 del Equipo Layton: guiones de ojeo de Celia con su pista y su sitio, pachangas con
los equipos japoneses (259/260) y guiones de partido. Usa las funciones del generador
crear_fichajes_imposibles (G) y crear_npc_entrenador (N)."""
import struct, sys

# ---- fase 3: Centro Centella y bloqueo
# Variable de guion que pone el guion de partido 94200259/94200260 al acabar la pachanga del
# Centro Centella (se gane o se pierda). Ningun guion del juego ni de los otros mods la usa
# (0x10036 es la del generador); las variables 0x10000-0x100FF van en la partida guardada.
VAR_JUGADO = 0x10037
# Partidos 259 y 260 como en la japonesa (YEEJ, logic/games.dat), en el formato europeo: la
# regla japonesa + 0x0B (0x0E -> 0x19, gana por 2 goles), +12/+13 = 1/1 y +16 + 0x80, como
# cambian todos los del Centro Centella (271 JP 0f..00 00..21 01 -> EU 1a..01 01..a1 01).
# El texto de la condicion (+46) ya esta en cada idioma.
PARTIDOS_CC = {
    259: dict(equipo=259, nivel=0x28, campo=0x11, ropa=0x3D, regla=0x19, b11=0x44, b16=0x1A1, musica=6,
              mch=94200259, b26=0x68, b28=2),
    260: dict(equipo=260, nivel=0x28, campo=0x12, ropa=0x3D, regla=0x19, b11=0x45, b16=0x1A1, musica=6,
              mch=94200260, b26=0x69, b28=2),
}
# script/dgnmatch.dat: 16 tablas de 256 bytes, 32 entradas [peso, unidad que reta, partido, 0].
# La tabla 10 es la del nivel 11 (el ultimo; dgncrs +16 = 11 en los recorridos 70-76). El juego
# (ov15 0x0213E198) baraja las entradas 1-31 por peso y juega la primera valida (0x0206CFC8:
# que el rival tenga bastantes jugadores que no son tuyos): la probabilidad de una entrada es
# su peso / la suma de pesos (90 de las nueve de 10). En la japonesa las entradas 10 y 11 eran
# (4, 0x119, 259) y (4, 0x119, 260): 4/98 = 4 % cada una; la europea las cambio por
# (4, 0x6DC, 280). Con peso 5: 5/100 = 5 % cada una.
TABLA_CC, ENTRADAS_CC, PESO_CC = 10, (10, 11), 5
# Nota de Celia detras de la pista (pagina nueva): mientras no se ha jugado contra ellos en el
# Centro Centella no salen en su sitio (las funciones 5 y 6 del guion de ojeo, las que lo ponen
# en el mapa, piden VAR_JUGADO == 1).
NOTA_CC = {
    "es": {"m": "Eso sí, dicen que solo se deja\\nver si antes has jugado contra\\nél en el Centro Centella.",
           "f": "Eso sí, dicen que solo se deja\\nver si antes has jugado contra\\nella en el Centro Centella."},
    "en": {"m": "But they say he only shows up\\nonce you've played against him\\nat the Flash Training Facility.",
           "f": "But they say she only shows up\\nonce you've played against her\\nat the Flash Training Facility."},
    "fr": {"m": "Mais on dit qu'il ne se montre\\nqu'après un match contre lui\\nau centre d'entraînement Inabikari.",
           "f": "Mais on dit qu'elle ne se montre\\nqu'après un match contre elle\\nau centre d'entraînement Inabikari."},
    "de": {"m": "Aber angeblich zeigt er sich erst,\\nwenn du gegen ihn im Inazuma-\\nTrainingszentrum gespielt hast.",
           "f": "Aber angeblich zeigt sie sich erst,\\nwenn du gegen sie im Inazuma-\\nTrainingszentrum gespielt hast."},
    "it": {"m": "Però dicono che si fa vedere\\nsolo dopo averci giocato contro\\nalla palestra Inabikari.",
           "f": "Però dicono che si fa vedere\\nsolo dopo averci giocato contro\\nalla palestra Inabikari."},
}
CHICAS = {"Flora"}
# Ropa de NPC: la de la japonesa (unitbase +0x50 = 0x3D en los seis; wearset 0x3D: cuerpo de
# mapa 1 = pcb 150, cuerpo 3D 12, retrato 99990000 vacio; su cabeza ya lleva la ropa). Cuando
# son tuyos, fichajes.cfg "ropa" los viste de Raimon (Flora el gris) como a los demas fichajes.
ROPA_NPC = 0x3D
# Ojeo tras el final, como las gerentes: la historia sube el nivel de ojeo (0x020CA6E0+0x4D9,
# instruccion 0x405A) de 10 en 10 hasta 91 y pone 101 tras el final; la lista de Celia solo
# ensena filas con rango <= ese nivel. Las gerentes usan 97-100; el 96 no lo usa nadie (ni el
# juego ni los otros mods). logic/ScoutData.dat[rango - 1] = (nivel, coste) que se ve en la
# lista: (10, 34) como las gerentes (el original del 96 es (35, 105)).
RANGO_OJEO, SCOUT_OJEO = 96, (10, 34)

def entradas(D, PISTA, T):
    L = lambda p, k: {"es": D[p][k], **{l: T[l][p][k] for l in T}}
    P = lambda p: {"es": PISTA[p], **{l: T[l]["PISTA"][p] for l in T}}
    pregunta = {"es": "¿Así que quieres que me\nuna a tu equipo?",
                "en": "So you want me to\njoin your team?",
                "fr": "Alors tu veux que je\nrejoigne ton équipe ?",
                "de": "Du willst also, dass ich\nin dein Team komme?",
                "it": "Quindi vuoi che entri\nnella tua squadra?"}
    # unidad, guion reusado, mapa, x, y, z, angulo, ropa, equipo, regla, partido de referencia (texto y +11), campo, partido, mch
    datos = [
        ("Layton",    0x119, 10050008, "mr01i04", -11.12, 0.10,   9.06,  90, 0x191, 259, 0x19,  24, 23, 81, 94200081),
        ("Luke",      0x11A, 90000005, "mr02b03", -20.25, 0.21,  26.67,   0, 0x191, 260, 0x16, 102, 26, 82, 94200082),
        ("Anthony",   0x11B, 90000006, "mr02b13",  -1.66, 7.98,   0.44, 270, 0x191, 260, 0x1A, 134, 28, 83, 94200083),
        ("Don Paolo", 0x11C, 90000007, "mr03i01", -15.11, 0.07,   5.40,   0, 0x191, 259, 0x1A, 134, 27, 84, 94200084),
        ("Flora",     0x11D, 63000380, "mr02b05",  20.10, 0.21, -17.34,  90, 0x195, 259, 0x17, 111, 29, 85, 94200085),
        ("Chelmey",   0x11E, 63000450, "mr02b10",   4.85, 1.25, -12.80, 270, 0x191, 260, 0x18,  23, 43, 86, 94200086),
    ]
    out = []
    for nom, u, g, mapa, x, y, z, ang, ropa, eq, regla, ref, campo, part, mch in datos:
        conv = lambda d: {l: t.replace("\n", "\\n") for l, t in d.items()}
        out.append({
            "nombre": nom, "unidad": u, "nivel": 10, "guion_base": 10070014, "guion": g,
            "mapa_viejo": "mr01i03", "mapa": mapa, "x": x, "y": y, "z": z, "angulo": ang,
            "sitio": {l: t + "\\f" + NOTA_CC[l]["f" if nom in CHICAS else "m"] for l, t in conv(P(nom)).items()},
            "sitio_repetido": True, "ropa_mapa": ROPA_NPC,
            "pachanga": {"partido": part, "equipo": eq, "guion": mch, "capitan": u,
                         "regla": regla, "partido_regla": ref, "nivel": 50, "musica": 7,
                         "premio": 0x0A, "campo": campo},
            "textos": {"previas": [conv(L(nom, "saludo")), conv(pregunta)],
                       "reto": conv(L(nom, "reto")), "derrota": conv(L(nom, "derrota")),
                       "victoria": conv(L(nom, "victoria")), "partido": conv(L(nom, "partido"))},
        })
    return out

def pedir_jugado(N, ins, ents_por_idioma):
    """Funciones 5 y 6 del guion de ojeo (0x3001 [n, 0x1017], al entrar en el mapa, las que
    ponen al jugador en su sitio): a su guarda 0x6012 [condicion] se le anade una segunda
    condicion 0x7003 [VAR_JUGADO, 1], como las guardas de dos condiciones del mismo guion
    (funcion 3: 0x6012 [4:.., 4:..], hablar con Celia y 0x10015 == 3). La condicion nueva va
    detras de las partes de la primera (el juego pone cada expresion delante de sus partes).
    Los textos de las instrucciones que se mueven se renumeran en cada idioma."""
    hechas = 0
    for n in (5, 6):
        k = next(k for k, x in enumerate(ins) if not x.etiqueta and x.op == 0x3001 and x.argc == 2
                 and x.arg(0) == n and x.arg(1) == 0x1017)
        g = ins[k + 1]
        if g.op != 0x6012 or g.argc != 1 or g.tipo(0) != 4:
            sys.exit(f"la funcion {n} del guion de ojeo no empieza como se esperaba")
        kb = next(j for j in range(k + 2, len(ins)) if not ins[j].etiqueta and ins[j].op == 0x6001)
        cond = N.nueva(ins, 0x7003, [5, 1], [VAR_JUGADO, 1])
        detras = ins[kb - 1].idx
        nuevo = N.ssd_insertar(ins, detras, [cond])
        for ents in ents_por_idioma.values():
            for e in ents:
                if e[0] >= nuevo: e[0] += 1
        g2 = N.plantilla(ins, 0x6012, [4, 4])
        g2.idx = g.idx; g2.set(0, g.arg(0)); g2.set(1, nuevo)
        ins[k + 1] = g2
        hechas += 1
    return hechas

def solo_en_su_mapa(N, ins, ents_por_idioma):
    """Funcion 7 (0x1014, hablar con la unidad 0x20006): en el juego solo pide hablar con esa
    unidad, en cualquier mapa. Con su busqueda de Celia activa, el guion sigue cargado y en el
    Centro Centella esa misma unidad es el rival que reta (dgnmatch): la funcion 7 se metia
    antes de la pachanga del Centro Centella. Se le anade la misma condicion de mapa que las
    funciones 5 y 6 (0x7011 [0x4027, "<su mapa>"]): solo en el mapa donde lo pone el ojeo."""
    k5 = next(k for k, x in enumerate(ins) if not x.etiqueta and x.op == 0x3001 and x.argc == 2
              and x.arg(0) == 5 and x.arg(1) == 0x1017)
    m = next(x for x in ins if x.idx == ins[k5 + 1].arg(0))
    m2 = next(x for x in ins if x.idx == m.arg(0))
    if m.op != 0x7011 or m2.op != 0x4027: sys.exit("la condicion de mapa de la funcion 5 no es la esperada")
    k = next(k for k, x in enumerate(ins) if not x.etiqueta and x.op == 0x3001 and x.argc == 2
             and x.arg(0) == 7 and x.arg(1) == 0x1014)
    g = ins[k + 1]
    if g.op != 0x6012 or g.argc != 1 or g.tipo(0) != 4:
        sys.exit("la funcion 7 del guion de ojeo no empieza como se esperaba")
    kb = next(j for j in range(k + 2, len(ins)) if not ins[j].etiqueta and ins[j].op == 0x6001)
    a, b = m.copia(), m2.copia()
    nuevo = N.ssd_insertar(ins, ins[kb - 1].idx, [a, b])
    a.set(0, nuevo + 1)
    for ents in ents_por_idioma.values():
        texto = [e for e in ents if e[0] == m.idx]
        if len(texto) != 1: sys.exit("no encuentro el texto del mapa de la funcion 5")
        for e in ents:
            if e[0] >= nuevo: e[0] += 2
        ents.append([nuevo, texto[0][1], texto[0][2]])
        ents.sort(key=lambda e: (e[0], e[1]))
    g2 = N.plantilla(ins, 0x6012, [4, 4])
    g2.idx = g.idx; g2.set(0, g.arg(0)); g2.set(1, nuevo)
    ins[k + 1] = g2

def jugado_en_partido(N, ins, ents_por_idioma):
    """Guion de partido del Centro Centella (copia del de la pachanga, resultado en 0x10009):
    al empezar la funcion 0x1005 (resultado) se pone VAR_JUGADO = 1, se gane o se pierda."""
    k = next(k for k, x in enumerate(ins) if not x.etiqueta and x.op == 0x3001 and x.argc == 2 and x.arg(1) == 0x1005)
    if ins[k + 1].op != 0x6001:
        sys.exit("la funcion 0x1005 del guion de partido no empieza como se esperaba")
    asigna = next(x for x in ins if not x.etiqueta and x.op == 0x7001 and x.argc == 2 and [x.tipo(0), x.tipo(1)] == [6, 1]
                  and x.arg(0) == 0x10009).copia()
    asigna.set(0, VAR_JUGADO); asigna.set(1, 1)
    nuevo = N.ssd_insertar(ins, ins[k + 1].idx, [asigna])
    for ents in ents_por_idioma.values():
        for e in ents:
            if e[0] >= nuevo: e[0] += 1

EQUIPOS_JP = {259: [0x119, 0x11A, 0x11C, 0x11D], 260: [0x11A, 0x11B, 0x119, 0x11E]}

def generar(G, N, base, idioma, idiomas, actual, LISTA):
    """base(rel) = archivo de la ROM base (inglesa); idioma(lang, rel) = el de ese idioma
    (o el ingles); actual(rel) = el que ya tiene el mod (o None). Devuelve {rel: datos} y
    las lineas de fichajes.cfg."""
    E = dict(N.pk_leer(base("data_iz/script/eve.pkh"), base("data_iz/script/eve.pkb")))
    MCH = dict(N.pk_leer(base("data_iz/script/mch.pkh"), base("data_iz/script/mch.pkb")))
    N.OTROS_GUIONES[:] = [N.ssd_leer(N.lz10_des(E[g]))[1] for g in (91100000, 90000000)]
    _, ins_ropa = N.ssd_leer(N.lz10_des(E[G.GUION_ROPA]))
    plantilla_ropa = next(x for x in ins_ropa if not x.etiqueta and x.op == 0x3058 and x.argc == 3
                          and [x.tipo(0), x.tipo(1), x.tipo(2)] == [1, 1, 1])
    def de_mod_o(lang, rel):
        r = f"idioma/{lang}/{rel}"
        d = actual(r)
        return d if d is not None else idioma(lang, rel)
    evet = {l: dict(N.pk_leer(idioma(l, "data_iz/script/en/evet.pkh"), idioma(l, "data_iz/script/en/evet.pkb"))) for l in idiomas}
    mcht = {l: dict(N.pk_leer(idioma(l, "data_iz/script/en/mcht.pkh"), idioma(l, "data_iz/script/en/mcht.pkb"))) for l in idiomas}
    games = {l: bytearray(de_mod_o(l, "data_iz/logic/en/games.dat")) for l in idiomas}
    team = {}
    for l in idiomas:
        th = bytes(de_mod_o(l, "data_iz/logic/en/team.pkh")); tb = bytearray(de_mod_o(l, "data_iz/logic/en/team.pkb"))
        n = struct.unpack_from("<H", th, 0x16)[0]
        team[l] = (th, [struct.unpack_from("<I", th, 0x30 + 4 * k)[0] for k in range(n)], tb)
    salida, cfg = {}, []
    # equipos 259 y 260 como en la japonesa (los cuatro del Equipo Layton, sin niveles de mas)
    for l in idiomas:
        th, ids, tb = team[l]
        for t, us in EQUIPOS_JP.items():
            if t not in ids: sys.exit(f"[{l}] falta el equipo {t}")
            o = ids.index(t) * G.TEAM_REG
            struct.pack_into("<H", tb, o + 46, 0x119)                  # capitan
            for j in range(32):
                h = o + 64 + 8 * j
                if j < 4:
                    struct.pack_into("<H", tb, h, us[j]); tb[h + 2] = tb[h + 3] = j + 1; tb[h + 4] = 0
                elif struct.unpack_from("<H", tb, h)[0] == 6:
                    struct.pack_into("<H", tb, h, 0)
            nombre = bytes(tb[o:o + 32]).split(b"\0")[0]
            cfg.append(f"nombre {t} {l} {nombre.hex()}")
        salida[f"idioma/{l}/data_iz/logic/en/team.pkb"] = bytes(tb)
        salida[f"idioma/{l}/data_iz/logic/en/team.pkh"] = th
    th_en, ids_en, tb_en = team["en"]
    for f in LISTA:
        p = f["pachanga"]
        if f["guion"] not in E: sys.exit(f"el guion {f['guion']} no existe en la ROM")
        if p["guion"] in MCH: sys.exit(f"el guion de partido {p['guion']} ya existe")
        # 1) guion de ojeo
        ins, cab, claves_sitio = G.guion_nuevo(f, N.lz10_des(E[f["guion_base"]]), plantilla_ropa)
        n_txt = struct.unpack_from("<H", cab, 0x0E)[0]
        ins, recl, txt_nuevos, viejas = G.funcion_hablar(ins, f, E)
        textos, orden, tam = {}, None, 0
        for lang in idiomas:
            T = evet[lang]
            ents = [list(e) for e in N.evet_leer(N.lz10_des(T[f["guion_base"]]))]
            if len(ents) != n_txt: sys.exit(f"[{lang}] {f['guion_base']}: {len(ents)} textos, no {n_txt}")
            por_clave = {e[0]: e for e in ents}
            primera = por_clave[claves_sitio[0]][2]
            elegidos = [k for k in claves_sitio if k in por_clave and por_clave[k][2] == primera]
            for k in elegidos:
                por_clave[k][:] = N.entrada_texto(k, f["sitio"].get(lang, f["sitio"]["en"]))
            mapas = 0
            for e in ents:
                if e[2].split(b"\0")[0].decode("latin1") == f["mapa_viejo"]:
                    e[2] = f["mapa"].encode() + b"\0" * (len(e[2]) - len(f["mapa"])); mapas += 1
            if not elegidos or not mapas: sys.exit(f"[{lang}] sitio ({len(elegidos)}) o mapa ({mapas}) no encontrados")
            nuevas = []
            for e in ents:
                if e[0] in recl and e[1] == 1: e[0] = recl[e[0]]
                elif e[0] in viejas: continue
                nuevas.append(e)
            ents = nuevas
            pv, claves = f["textos"]["previas"], list(recl.values())
            if len(pv) != len(claves): sys.exit(f"{f['nombre']}: {len(claves)} frases antes del Si/No, no {len(pv)}")
            for clave, t in zip(claves, pv):
                hechas = 0
                for e in ents:
                    if e[0] == clave and e[1] == 1:
                        e[:] = N.entrada_texto(clave, t.get(lang, t["en"])); hechas += 1
                if hechas != 1: sys.exit(f"[{lang}] frase {clave} de antes del Si/No")
            enc = G.textos_encuentro(T)
            for clave, pos, que in txt_nuevos:
                if isinstance(que, tuple): ents.append([clave, pos, enc[que]])
                else:
                    t = f["textos"][que]; ents.append(N.entrada_texto(clave, t.get(lang, t["en"])))
            ents = G.numerar_textos(ins, ents)
            if orden is None: orden = [(e[0], e[1]) for e in ents]
            elif orden != [(e[0], e[1]) for e in ents]: sys.exit(f"[{lang}] textos distintos del ingles")
            textos[lang] = ents
        # fase 3: no sale en su sitio hasta haber jugado contra ellos en el Centro Centella
        if pedir_jugado(N, ins, textos) != 2: sys.exit(f"{f['nombre']}: no encontre las funciones 5 y 6")
        solo_en_su_mapa(N, ins, textos)
        orden = None
        for lang in list(textos):
            ents = G.numerar_textos(ins, textos[lang])
            if orden is None: orden = [(e[0], e[1]) for e in ents]
            elif orden != [(e[0], e[1]) for e in ents]: sys.exit(f"[{lang}] textos distintos del ingles")
            textos[lang] = N.evet_escribir(ents)
            tam = max(tam, len(textos[lang]) - 4)
        salida[f"pk/eve/{f['guion']}.lz"] = N.lz10_com(N.ssd_escribir(cab, ins, tam, len(orden)))
        for lang, d in textos.items():
            salida[f"pk/evet/{lang}/{f['guion']}.lz"] = N.lz10_com(d)
        # 2) partido
        for lang in idiomas:
            g = games[lang]; o = p["partido"] * 48
            if any(g[o:o + 46]): sys.exit(f"[{lang}] el partido {p['partido']} no esta libre")
            r = bytearray(g[G.GAMES_BASE * 48:G.GAMES_BASE * 48 + 48])
            struct.pack_into("<H", r, 0, p["equipo"])
            r[2], r[3] = 1, p["nivel"]
            r[8:10] = b"\0\0"; r[30:32] = b"\0\0"
            rr = p["partido_regla"] * 48
            if g[rr + 10] != p["regla"]: sys.exit(f"[{lang}] el partido {p['partido_regla']} no tiene la regla {p['regla']:#x}")
            r[10] = p["regla"]; r[11] = g[rr + 11]
            r[18] = p["musica"]; struct.pack_into("<I", r, 20, p["guion"]); r[28] = p["premio"]
            struct.pack_into("<H", r, 4, p["campo"])
            r[46:48] = g[rr + 46:rr + 48]
            g[o:o + 48] = r
        # 3) guion del partido
        ropa_eq = struct.unpack_from("<H", tb_en, ids_en.index(p["equipo"]) * G.TEAM_REG + 38)[0]
        f["portero"] = EQUIPOS_JP[p["equipo"]][0] == f["unidad"]
        cab_m, ins_m = G.guion_partido(N.lz10_des(MCH[G.GAMES_BASE_GUION]), f, ropa_eq)
        n_m = struct.unpack_from("<H", cab_m, 0x0E)[0]
        clave_frase = next(x for x in ins_m if x.op == 0x301D and x.tipo(0) == 3).idx
        tm, tam_m = {}, 0
        for lang in idiomas:
            ents = [list(e) for e in N.evet_leer(N.lz10_des(mcht[lang][G.GAMES_BASE_GUION]))]
            mus = 0
            for e in ents:
                if e[2].split(b"\0")[0] == b"P07": e[2] = b"P0%d" % p["musica"] + e[2][3:]; mus += 1
            hechos = 0
            for e in ents:
                if e[0] == clave_frase and e[1] == 1:
                    t = f["textos"]["partido"]; e[:] = N.entrada_texto(clave_frase, t.get(lang, t["en"])); hechos += 1
            if mus != 1 or hechos != 1: sys.exit(f"[{lang}] guion de partido {G.GAMES_BASE_GUION} inesperado")
            tm[lang] = N.evet_escribir(ents); tam_m = max(tam_m, len(tm[lang]) - 4)
        salida[f"pk/mch/{p['guion']}.lz"] = N.lz10_com(N.ssd_escribir(cab_m, ins_m, tam_m, n_m))
        for lang, d in tm.items():
            salida[f"pk/mcht/{lang}/{p['guion']}.lz"] = N.lz10_com(d)
    # ---- fase 3: pachangas del Centro Centella (partidos 259 y 260 de la japonesa)
    for lang in idiomas:
        g = games[lang]
        for n, p in PARTIDOS_CC.items():
            o = n * 48
            if any(g[o:o + 46]) and not (g[o] == n & 0xFF and g[o + 1] == n >> 8):
                sys.exit(f"[{lang}] el partido {n} no esta vacio")
            r = bytearray(48)
            struct.pack_into("<H", r, 0, p["equipo"]); r[2], r[3] = 1, p["nivel"]
            struct.pack_into("<H", r, 4, p["campo"]); struct.pack_into("<H", r, 8, p["ropa"])
            r[10], r[11], r[12], r[13] = p["regla"], p["b11"], 1, 1
            struct.pack_into("<H", r, 16, p["b16"]); r[18] = p["musica"]
            struct.pack_into("<I", r, 20, p["mch"]); struct.pack_into("<H", r, 26, p["b26"]); r[28] = p["b28"]
            r[46:48] = g[o + 46:o + 48]                                   # texto de la condicion de ese idioma
            if not any(r[46:48]): sys.exit(f"[{lang}] el partido {n} no tiene texto de condicion")
            g[o:o + 48] = r
    for l in idiomas:
        salida[f"idioma/{l}/data_iz/logic/en/games.dat"] = bytes(games[l])
    # nivel y coste del ojeo del rango 96
    sd = bytearray(actual("data_iz/logic/ScoutData.dat") or base("data_iz/logic/ScoutData.dat"))
    o = 2 + 4 * (RANGO_OJEO - 1)
    if struct.unpack_from("<H", sd, 0)[0] < RANGO_OJEO or struct.unpack_from("<2H", sd, o) not in ((35, 105), SCOUT_OJEO):
        sys.exit("ScoutData.dat: la entrada del rango 96 no es la esperada")
    struct.pack_into("<2H", sd, o, *SCOUT_OJEO)
    salida["data_iz/logic/ScoutData.dat"] = bytes(sd)
    # tabla del nivel 11 del Centro Centella
    dm = bytearray(actual("data_iz/script/dgnmatch.dat") or base("data_iz/script/dgnmatch.dat"))
    if len(dm) != 4096: sys.exit("dgnmatch.dat con un tamano raro")
    for e, n in zip(ENTRADAS_CC, PARTIDOS_CC):
        o = TABLA_CC * 256 + e * 8
        if struct.unpack_from("<4H", dm, o) not in ((4, 0x6DC, 280, 0), (PESO_CC, 0x119, n, 0)):
            sys.exit(f"dgnmatch: la entrada {e} de la tabla {TABLA_CC} no es la esperada")
        struct.pack_into("<4H", dm, o, PESO_CC, 0x119, n, 0)
    salida["data_iz/script/dgnmatch.dat"] = bytes(dm)
    # guiones de partido 94200259/94200260 (ya traducidos en la europea): marcan VAR_JUGADO
    for p in PARTIDOS_CC.values():
        if p["mch"] not in MCH: sys.exit(f"falta el guion de partido {p['mch']}")
        cab_m, ins_m = N.ssd_leer(N.lz10_des(MCH[p["mch"]]))
        n_m = struct.unpack_from("<H", cab_m, 0x0E)[0]
        ents_m = {l: [list(e) for e in N.evet_leer(N.lz10_des(mcht[l][p["mch"]]))] for l in idiomas}
        for l, ents in ents_m.items():
            if len(ents) != n_m: sys.exit(f"[{l}] {p['mch']}: {len(ents)} textos, no {n_m}")
        jugado_en_partido(N, ins_m, ents_m)
        tam_m = 0
        for l in idiomas:
            ents = G.numerar_textos(ins_m, ents_m[l])
            ents_m[l] = N.evet_escribir(ents); tam_m = max(tam_m, len(ents_m[l]) - 4)
        salida[f"pk/mch/{p['mch']}.lz"] = N.lz10_com(N.ssd_escribir(cab_m, ins_m, tam_m, n_m))
        for l, d in ents_m.items():
            salida[f"pk/mcht/{l}/{p['mch']}.lz"] = N.lz10_com(d)
    return salida, cfg
