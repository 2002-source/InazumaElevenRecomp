"""IE1-NTR L25: guiones de mods repartidos como cambios (sin datos del juego).

En el paquete, mods como Entrenamiento libre y Ojeo instantaneo no llevan sus guiones hechos
(pk/eve, pk/evet: son guiones del juego cambiados), sino solo el cambio respecto al guion
original (guiones_l17: que instrucciones se quitan, cambian o meten y sus textos):

  mods/<mod>/recetas_paquete/<id>.json     cambio (formato guiones_l17, version 1)
  mods/<mod>/recetas_paquete/indice.json   {"<id>": {"textos": true|false}}

materializar() (lo llama import_roms.py al preparar) rehace en el PC de cada jugador
pk/eve/<id>.lz y pk/evet/<idioma>/<id>.lz con los guiones de SUS ROM (la europea y los
idiomas importados), y deja un sello para no repetirlo. Desde ahi todo sigue igual.
convertir() lo usa el empaquetador en el PC de desarrollo.
"""
import hashlib, json, os
from pathlib import Path

EVE = "data_iz/script/eve"
EVET = "data_iz/script/en/evet"
IDIOMAS = ("en", "es", "fr", "de", "it")
DIR = "recetas_paquete"
SELLO = "generado_l25.json"


def _herr():
    import recetas_l17 as R
    return R._herr()                       # (crear_npc_entrenador, guiones_l17)


def _sha(b): return hashlib.sha256(b).hexdigest()


# --- textos del juego como referencias ("ref:<guion>:<entrada>:<dato>"): el paquete no los lleva,
#     se sacan de la ROM del jugador en su idioma al rehacer el guion.
def _nodos(c):
    return list(c.get("cambiadas", {}).values()) + [n[2] for n in c.get("nuevas", [])]


def _textos_guion(C, T, l, gid, cache):
    k = (l, gid)
    if k not in cache:
        cache[k] = {(e[0], e[1]): bytes(e[2]) for e in C.evet_leer(C.lz10_des(T[l][gid]))} if gid in T[l] else {}
    return cache[k]


def referenciar(c, T, langs, gid_propio):
    """Cambia cada texto que ya esta en el juego (mismo idioma) por una referencia. Devuelve (c, n_refs)."""
    C, _ = _herr()
    indices, cache, n = {}, {}, 0
    for nodo in _nodos(c):
        for l, d in nodo.get("textos", {}).items():
            for pos, v in list(d.items()):
                b = bytes.fromhex(v)
                if len(b) < 4: continue
                propio = {t: k for k, t in _textos_guion(C, T, l, gid_propio, cache).items()}
                ref = (gid_propio,) + propio[b] if b in propio else None
                if ref is None:
                    if l not in indices:
                        ix = {}
                        for g in sorted(T[l]):
                            for k, t in _textos_guion(C, T, l, g, cache).items(): ix.setdefault(t, (g,) + k)
                        indices[l] = ix
                    ref = indices[l].get(b)
                if ref: d[pos] = "ref:%d:%d:%d" % ref; n += 1; continue
                if len(b) < 6: continue
                # trozo de un texto del juego (p. ej. una frase sin su saludo): referencia con desplazamiento
                for g in [gid_propio] + sorted(T[l]):
                    hit = next(((k, t.find(b)) for k, t in _textos_guion(C, T, l, g, cache).items() if b in t), None)
                    if hit: d[pos] = "ref:%d:%d:%d:%d:%d" % ((g,) + hit[0] + (hit[1], len(b))); n += 1; break
    return c, n


def resolver(c, T):
    """Pone los bytes de cada referencia con los textos del juego del jugador."""
    C, _ = _herr()
    cache = {}
    for nodo in _nodos(c):
        for l, d in nodo.get("textos", {}).items():
            for pos, v in list(d.items()):
                if isinstance(v, str) and v.startswith("ref:"):
                    if l not in T: continue          # idioma no importado por el jugador (L25b)
                    x = [int(y) for y in v[4:].split(":")]
                    t = _textos_guion(C, T, l, x[0], cache).get((x[1], x[2]))
                    if t is None: raise ValueError(f"texto del juego {v} ({l}) no encontrado")
                    if len(x) == 5:
                        t = t[x[3]:x[3] + x[4]]
                        if len(t) != x[4]: raise ValueError(f"texto del juego {v} ({l}) demasiado corto")
                    d[pos] = t.hex()
    return c



def normalizar(C, eve, evs, langs):
    """Pone el guion como los del juego: instrucciones numeradas 1..n en orden fisico, textos
    ordenados por (instruccion, dato) y cada dato de texto con el numero de su entrada.
    (juntar deja las instrucciones nuevas con numeros altos; el juego asocia textos y saltos por
    la numeracion fisica, igual que hace el generador de fichajes al final.)"""
    cab, ins = C.ssd_leer(eve)
    nuevos = {x.idx: i for i, x in enumerate(ins, 1)}
    if len(nuevos) != len(ins): raise ValueError("instrucciones con el mismo numero")
    for x in ins:
        for k in range(x.argc):
            if x.tipo(k) == 4 or (x.op in (0x6001, 0x6002) and k == 1):
                v = x.arg(k)
                if v in nuevos: x.set(k, nuevos[v])
    por_viejo = {x.idx: x for x in ins if not x.etiqueta}
    ents_l = {}
    for l in langs:
        ents = []
        for e in C.evet_leer(evs[l]):
            x = por_viejo.get(e[0])
            if x is None or e[1] > x.argc or x.tipo(e[1] - 1) != 3: continue   # texto colgando: se quita
            ents.append([nuevos[e[0]], e[1], bytes(e[2])])
        ents.sort(key=lambda e: (e[0], e[1]))
        ents_l[l] = ents
    for x in ins: x.idx = nuevos[x.idx]
    ref = ents_l[langs[0]]
    pos = {(e[0], e[1]): n for n, e in enumerate(ref)}
    for l in langs:
        if [(e[0], e[1]) for e in ents_l[l]] != [(e[0], e[1]) for e in ref]:
            raise ValueError("los textos de los idiomas no coinciden")
    por_idx = {x.idx: x for x in ins if not x.etiqueta}
    for x in ins:
        if x.etiqueta: continue
        for k in range(x.argc):
            if x.tipo(k) == 3:
                if (x.idx, k + 1) not in pos: raise ValueError("falta el texto del dato %d de la instruccion %d" % (k + 1, x.idx))
                x.set(k, pos[(x.idx, k + 1)])
    nuevos_evs = {l: C.evet_escribir(ents_l[l]) for l in langs}
    tam = max(len(d) - 4 for d in nuevos_evs.values())
    return C.ssd_escribir(cab, ins, tam, len(ref)), nuevos_evs


def bancos(root, bd, fsmap, blob):
    """Guiones del juego: E {id: eve lz}, T {idioma: {id: evet lz}}, idiomas disponibles."""
    C, _ = _herr()
    m, _, _ = fsmap(bd)
    tienda = Path(root) / "ajustes" / "roms_l6"
    langs = ["en"] + [l for l in IDIOMAS[1:] if (tienda / l / "manifest.json").is_file()]
    def get(l, ruta):
        if l != "en" and (tienda / l / ruta).is_file(): return (tienda / l / ruta).read_bytes()
        return bytes(blob(bd, m[ruta]))
    E = dict(C.pk_leer(get("en", EVE + ".pkh"), get("en", EVE + ".pkb")))
    T = {l: dict(C.pk_leer(get(l, EVET + ".pkh"), get(l, EVET + ".pkb"))) for l in langs}
    return E, T, langs


def _clave(dmod, langs, root):
    h = hashlib.sha256(b"L25 v2 numeracion fisica\n")
    for f in sorted((dmod / DIR).glob("*.json")):
        h.update(f.name.encode()); h.update(f.read_bytes())
    tienda = Path(root) / "ajustes" / "roms_l6"
    for l in langs:
        p = tienda / l / "manifest.json"
        h.update(l.encode()); h.update(p.read_bytes() if p.is_file() else b"-")
    return h.hexdigest()


def _sello_bien(dmod, clave):
    try:
        s = json.loads((dmod / DIR / SELLO).read_text(encoding="utf-8"))
        return s.get("clave") == clave and all((dmod / k).is_file() and _sha((dmod / k).read_bytes()) == v for k, v in s["files"].items())
    except (OSError, ValueError, KeyError, TypeError):
        return False


def materializar(root, bd, fsmap, blob, log=print, mods_dir=None, bancos_hechos=None):
    mods = Path(mods_dir) if mods_dir else Path(root) / "ajustes" / "mods"
    con = [d for d in sorted(mods.glob("*")) if (d / DIR / "indice.json").is_file()] if mods.is_dir() else []
    if not con: return 0
    E = T = langs = None
    hechos = 0
    tienda = Path(root) / "ajustes" / "roms_l6"
    langs0 = ["en"] + [l for l in IDIOMAS[1:] if (tienda / l / "manifest.json").is_file()]
    for dmod in con:
        clave = _clave(dmod, langs0, root)
        if _sello_bien(dmod, clave): continue
        if E is None: E, T, langs = bancos_hechos or bancos(root, bd, fsmap, blob)
        C, G = _herr()
        indice = json.loads((dmod / DIR / "indice.json").read_text(encoding="utf-8"))
        files = {}
        for sid, meta in sorted(indice.items()):
            gid = int(sid)
            rec = json.loads((dmod / DIR / (sid + ".json")).read_text(encoding="utf-8"))
            L = [l for l in langs if l in rec.get("idiomas", [])]
            if "en" not in L: raise ValueError(f"{dmod.name}: el cambio {gid} no trae ingles")
            B = G.leer(C.lz10_des(E[gid]), {l: C.lz10_des(T[l][gid]) for l in L})
            av = []
            rec = resolver(rec, T)
            eve, evs = G.juntar(B, [(dmod.name, rec)], L, av, gid)
            eve, evs = normalizar(C, eve, evs, L)   # L25d
            G.leer(eve, evs)
            salidas = {f"pk/eve/{gid}.lz": C.lz10_com(eve)}
            for l in L: salidas[f"pk/evet/{l}/{gid}.lz"] = C.lz10_com(evs[l])   # L25d: siempre, con la misma numeracion
            for k, b in salidas.items():
                p = dmod / k; p.parent.mkdir(parents=True, exist_ok=True)
                tmp = p.with_name(p.name + ".tmp"); tmp.write_bytes(b); os.replace(tmp, p)
                files[k] = _sha(b)
            for a in av: log(f"[guiones] {dmod.name} {gid}: {a}")
        (dmod / DIR / SELLO).write_text(json.dumps({"clave": clave, "idiomas": langs, "files": files}, indent=1), encoding="utf-8")
        log(f"[guiones] {dmod.name}: {len(indice)} guiones rehechos ({', '.join(langs)})")
        hechos += 1
    return hechos


def convertir(dmod, E, T, langs, log=print):
    """Cambios de los guiones del mod (pk/eve/<id>.lz sin '+') respecto a los del juego.
    Devuelve ({id: cambio}, {id: {"textos": bool}}, problemas). Comprueba que cada cambio reproduce el guion."""
    C, G = _herr()
    dmod = Path(dmod); cambios, indice, problemas = {}, {}, []
    for f in sorted((dmod / "pk" / "eve").glob("*.lz")):
        n = f.name[:-3]
        if not n.isdigit(): problemas.append(f"{f.name}: nombre no convertible"); continue
        gid = int(n)
        if gid not in E: problemas.append(f"{gid}: no es un guion del juego"); continue
        textos = any((dmod / "pk" / "evet" / l / f.name).is_file() for l in langs)
        Mt = {}
        for l in langs:
            p = dmod / "pk" / "evet" / l / f.name
            Mt[l] = C.lz10_des(p.read_bytes()) if p.is_file() else C.lz10_des(T[l][gid])
        B = G.leer(C.lz10_des(E[gid]), {l: C.lz10_des(T[l][gid]) for l in langs})
        M = G.leer(C.lz10_des(f.read_bytes()), Mt)
        c = G.cambio(B, M, langs)
        eve, evs = G.juntar(B, [(dmod.name, c)], langs, [], gid)
        dif = G.igual(G.leer(eve, evs), M, langs)
        if dif: problemas.append(f"{gid}: el cambio no reproduce el guion ({dif})"); continue
        c["idiomas"] = list(langs)
        c, _ = referenciar(c, T, langs, gid)
        cambios[gid] = c; indice[str(gid)] = {"textos": textos}
    return cambios, indice, problemas
