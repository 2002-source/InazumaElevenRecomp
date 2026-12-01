"""IE1-NTR L17: guiones de mods como cambios (mods independientes).

Cuando dos mods traen el mismo guion (eve), cada uno pasa a ser un "cambio" respecto al
guion original: que instrucciones quita, cuales cambia y que instrucciones nuevas mete y
donde, con sus textos de cada idioma. Al arrancar se ponen los cambios de los mods activos,
uno tras otro, encima del original. Las instrucciones se reconocen por lo que son (codigo y
datos), no por su numero, asi que el cambio de un mod sigue valiendo aunque otro haya metido
instrucciones antes.

  mods/<mod>/recetas/guiones/<id>.json

Numeracion del resultado: las instrucciones del original conservan su numero y las nuevas
van despues del ultimo (como hace el generador de fichajes); los textos se ordenan por
(instruccion, dato) y cada dato de texto lleva el numero de su entrada.
"""
import difflib
import struct

VERSION = 1


class Herr:
    """Funciones de crear_npc_entrenador (ssd_leer, ssd_escribir, evet_leer, ...)."""
    C = None


def _C():
    if Herr.C is None:
        import crear_npc_entrenador as C   # noqa: E402
        Herr.C = C
    return Herr.C


def es_ref(x, k):
    return x.tipo(k) == 4 or (x.op in (0x6001, 0x6002) and k == 1)


def token(x):
    """Lo que es la instruccion sin su numero ni el valor de sus referencias."""
    if x.etiqueta:
        return ("L", bytes(x.raw[2:]))
    return (x.op, x.argc, tuple(x.tipo(k) for k in range(x.argc)),
            tuple(None if (es_ref(x, k) or x.tipo(k) == 3) else x.arg(k) for k in range(x.argc)))


def leer(eve, evets):
    """(cabecera, instrucciones, {idioma: {(idx, dato): bytes}})"""
    C = _C()
    cab, ins = C.ssd_leer(eve)
    t = {l: {(e[0], e[1]): e[2] for e in C.evet_leer(ev)} for l, ev in evets.items()}
    return cab, ins, t


# ------------------------------------------------------------------ cambio de un mod
def cambio(base, mod, idiomas):
    """base, mod = (cab, ins, textos). Devuelve el cambio (dict JSON) del mod respecto a base."""
    _, B, Bt = base
    _, M, Mt = mod
    pos_b = {x.idx: i for i, x in enumerate(B)}
    pos_m = {x.idx: j for j, x in enumerate(M)}
    sm = difflib.SequenceMatcher(None, [token(x) for x in B], [token(x) for x in M], autojunk=False)
    m2b = {}
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            m2b[b + k] = a + k
    b2m = {i: j for j, i in m2b.items()}

    def destino(lista, pos, x, k):
        """posicion de la instruccion a la que apunta la referencia k de x"""
        return pos.get(x.arg(k))

    def sim(j):
        """referencia simbolica a la instruccion j del mod"""
        return ["b", m2b[j]] if j in m2b else ["n", j]

    def textos_de(T, x):
        return {l: {str(p): T[l][(x.idx, p)].hex() for p in range(1, max(x.argc, 1) + 1) if (x.idx, p) in T[l]}
                for l in idiomas}

    def nodo(j):
        x = M[j]
        refs = {}
        for k in range(x.argc):
            if es_ref(x, k):
                t = destino(M, pos_m, x, k)
                refs[str(k)] = sim(t) if t is not None else ["v", x.arg(k)]
        return {"raw": bytes(x.raw).hex(), "refs": refs, "textos": textos_de(Mt, x)}

    quitadas = [i for i in range(len(B)) if i not in b2m]
    cambiadas = {}
    for j, i in m2b.items():
        x, y = M[j], B[i]
        dif = False
        for k in range(x.argc):
            if es_ref(x, k):
                tx, ty = destino(M, pos_m, x, k), destino(B, pos_b, y, k)
                if (sim(tx) if tx is not None else ["v", x.arg(k)]) != (["b", ty] if ty is not None else ["v", y.arg(k)]):
                    dif = True
        if textos_de(Mt, x) != textos_de(Bt, y):
            dif = True
        if dif:
            cambiadas[str(i)] = nodo(j)
    nuevas = []                      # [hueco (posicion del original delante de la que van), j, nodo]
    siguiente = len(B)
    for j in range(len(M) - 1, -1, -1):
        if j in m2b:
            siguiente = m2b[j]
        else:
            nuevas.append([siguiente, j, nodo(j)])
    nuevas.reverse()
    return {"version": VERSION, "base_n": len(B), "base_firma": firma(B),
            "quitadas": quitadas, "cambiadas": cambiadas, "nuevas": nuevas}


def firma(ins):
    import hashlib
    return hashlib.sha1(b"".join(bytes(x.raw) for x in ins)).hexdigest()


# ------------------------------------------------------------------ juntar cambios
def juntar(base, cambios, idiomas, avisos=None, nombre=""):
    """base = (cab, ins, textos); cambios = [(mod, cambio)]. Devuelve (eve, {idioma: evet})."""
    C = _C()
    cab, B, Bt = base
    if any(c["base_n"] != len(B) or c["base_firma"] != firma(B) for _, c in cambios):
        raise ValueError(f"guion {nombre}: el original no es el mismo con el que se hizo el cambio")
    avisos = avisos if avisos is not None else []
    # nodos: base ("b", i) y nuevos ("n", mod, j); contenido = (raw, refs simbolicas, textos)
    cont = {("b", i): None for i in range(len(B))}  # None = como en el original
    quitado, dueno = set(), {}
    huecos = {i: [] for i in range(len(B) + 1)}     # nuevos delante del original i (len = al final)
    for mod, c in cambios:
        def clave(s, mod=mod):
            return ("b", s[1]) if s[0] == "b" else (("n", mod, s[1]) if s[0] == "n" else ("v", s[1]))
        for i in c["quitadas"]:
            k = ("b", i)
            if k in dueno and dueno[k] != mod:
                avisos.append(f"guion {nombre}: '{dueno[k]}' cambia y '{mod}' quita la instruccion {B[i].idx}")
            quitado.add(k); dueno[k] = mod
        for i, n in c["cambiadas"].items():
            k = ("b", int(i))
            if k in dueno and dueno[k] != mod:
                avisos.append(f"guion {nombre}: '{dueno[k]}' y '{mod}' cambian la instruccion {B[int(i)].idx}; gana '{mod}'")
            cont[k] = (n, clave); dueno[k] = mod
        for hueco, j, n in c["nuevas"]:
            if huecos[hueco] and huecos[hueco][-1][0][1] != mod and hueco != len(B):
                avisos.append(f"guion {nombre}: '{huecos[hueco][-1][0][1]}' y '{mod}' meten instrucciones en el mismo sitio "
                              f"(delante de la {B[hueco].idx}); van primero las de '{huecos[hueco][-1][0][1]}'")
            huecos[hueco].append((("n", mod, j), n, clave))
    # orden fisico
    orden = []
    for i in range(len(B) + 1):
        for k, n, clave in huecos[i]:
            orden.append(k)
            cont[k] = (n, clave)
        if i < len(B) and ("b", i) not in quitado:
            orden.append(("b", i))
    # numeros: los del original se quedan; los nuevos despues del mayor
    num = {}
    sig = max(x.idx for x in B) + 1
    for k in orden:
        if k[0] == "b":
            num[k] = B[k[1]].idx
        else:
            num[k] = sig; sig += 1
    pos_b = {x.idx: i for i, x in enumerate(B)}
    ins, textos = [], {l: [] for l in idiomas}
    for k in orden:
        if cont.get(k) is None:                     # original sin cambios
            x = B[k[1]].copia()
            for q in range(x.argc):
                if es_ref(x, q):
                    t = pos_b.get(x.arg(q))
                    if t is not None:
                        if ("b", t) in quitado:
                            raise ValueError(f"guion {nombre}: la instruccion {x.idx} apunta a la {x.arg(q)}, que quita un mod")
                        x.set(q, num[("b", t)])
            for l in idiomas:
                for p in range(1, max(x.argc, 1) + 1):
                    if (B[k[1]].idx, p) in Bt[l]:
                        textos[l].append([num[k], p, Bt[l][(B[k[1]].idx, p)]])
        else:
            n, clave = cont[k]
            x = C.Instr(bytes.fromhex(n["raw"]))
            for q, s in n["refs"].items():
                t = clave(s)
                if t[0] == "v":
                    x.set(int(q), t[1])
                else:
                    if t in quitado or t not in num:
                        raise ValueError(f"guion {nombre}: una instruccion de un mod apunta a otra que no esta")
                    x.set(int(q), num[t])
            for l in idiomas:
                for p, h in n["textos"].get(l, {}).items():
                    textos[l].append([num[k], int(p), bytes.fromhex(h)])
        x.idx = num[k]
        ins.append(x)
    # textos: solo los que caen en un dato de texto (los que se quedaban colgando en una
    # instruccion de relleno se quitan); ordenados; cada dato lleva el numero de su entrada
    por_idx = {x.idx: x for x in ins if not x.etiqueta}

    def cae(e):
        x = por_idx.get(e[0])
        return x is not None and 1 <= e[1] <= x.argc and x.tipo(e[1] - 1) == 3
    orden_t = None
    for l in idiomas:
        textos[l] = [e for e in textos[l] if cae(e)]
        textos[l].sort(key=lambda e: (e[0], e[1]))
        o = [(e[0], e[1]) for e in textos[l]]
        if orden_t is None:
            orden_t = o
        elif o != orden_t:
            raise ValueError(f"guion {nombre}: los textos de los idiomas no coinciden")
    por_idx = {x.idx: x for x in ins if not x.etiqueta}
    for numero, (i, p) in enumerate(orden_t or []):
        x = por_idx.get(i)
        if x is not None and 1 <= p <= x.argc and x.tipo(p - 1) == 3:
            x.set(p - 1, numero)
    evets = {l: C.evet_escribir(textos[l]) for l in idiomas}
    tam = max([len(d) - 4 for d in evets.values()] or [struct.unpack_from("<I", cab, 0x14)[0]])
    eve = C.ssd_escribir(cab, ins, tam, len(orden_t or []))
    return eve, evets


# ------------------------------------------------------------------ comparar (pruebas)
def igual(a, b, idiomas):
    """Mismo guion en lo que importa: mismas instrucciones en el mismo orden, referencias a
    las mismas posiciones y los mismos textos en las mismas posiciones."""
    _, A, At = a
    _, Bn, Bt = b
    if len(A) != len(Bn):
        return f"{len(A)} y {len(Bn)} instrucciones"
    pa = {x.idx: i for i, x in enumerate(A)}
    pb = {x.idx: i for i, x in enumerate(Bn)}
    for i, (x, y) in enumerate(zip(A, Bn)):
        if token(x) != token(y):
            return f"instruccion en la posicion {i} distinta"
        for k in range(x.argc):
            if es_ref(x, k) and pa.get(x.arg(k), ("v", x.arg(k))) != pb.get(y.arg(k), ("v", y.arg(k))):
                return f"referencia distinta en la posicion {i}"
        for l in idiomas:
            for p in range(1, x.argc + 1):
                if x.tipo(p - 1) == 3 and At[l].get((x.idx, p)) != Bt[l].get((y.idx, p)):
                    return f"texto distinto en la posicion {i} ({l})"
    return None
