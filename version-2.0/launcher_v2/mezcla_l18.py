"""IE1-NTR L18: mods independientes sin tocar la carpeta de mods.

Cuando dos o mas mods activos traen el mismo archivo (una tabla como usearch.dat o un guion
como el 97000001 de Celia), en vez de usar la copia combinada "archivo+otro_mod" se mezclan
al vuelo los cambios de cada mod respecto al original del idioma elegido:

  - tablas de filas (usearch, unitbase, games, ScoutData): byte a byte, mod tras mod;
  - archivos PackNum (team.pkh/.pkb y paletas face2d/ppu, spr/char/ppb): registro a registro por su numero;
  - guiones (eve + sus textos evet del idioma): instruccion a instruccion (guiones_l17).

Nada de ajustes/mods se mueve ni se cambia. Se hace una copia temporal de los mods de datos,
con el resultado de la mezcla en lugar de las copias de cada mod, y el compositor V13 de
siempre compone esa copia. Si algo no sale (un archivo que no se puede mezclar, un guion
cuyo cambio no reproduce el del mod, el compositor falla...), ese archivo, o todo si hace
falta, se compone exactamente como antes.

Las copias de seguridad que hay dentro de un mod (p. ej. 97000001.lz.antes_arreglo9) no se
pasan al compositor: el compositor V13 las leia como piezas.
"""
import os
import re
import shutil
import subprocess
import tempfile
import hashlib
import json
import pathlib

VERSION = 2
# mods que pasan por el compositor V13 (los mismos que mods_l10.compose_mods)
DATOS = ('fichajes_imposibles', 'gerentes', 'colores_afinidad', 'entrenamiento_libre', 'mecanicas_ie2', 'ojeo_instantaneo')
EVE = "data_iz/script/eve"
EVET = "data_iz/script/en/evet"
PIEZA = re.compile(r"^(\d+)(?:\+([A-Za-z0-9_]+))?\.lz$")
CONFIG = {"mod.txt", "trucos.txt", "fondo_entrenamiento.argb", "fondo_ficha.argb", "valor.cfg", "ojeo.cfg",
          "tiro.cfg", "talentos.cfg", "filtros.cfg", "colores.cfg", "capitan.cfg", "fichajes.cfg",
          "exp_x2.cfg", "exp_x2.pac", "album.cfg", "parches.txt"}


def _herr():
    import sys as _s
    aqui = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(aqui, "generadores_l13"), aqui):
        if p not in _s.path:
            _s.path.insert(0, p)
    import crear_npc_entrenador as C   # noqa: E402
    import guiones_l17 as G            # noqa: E402
    import recetas_l17 as R            # noqa: E402
    return C, G, R


# --------------------------------------------------------------------------- que trae cada mod
def _rel(raiz, p):
    return os.path.relpath(p, raiz).replace("\\", "/")


def clasificar(rel, idioma):
    """Como lo ve el compositor V13. Devuelve None (no es un dato o no es de este idioma),
    ('copia', ...) para copias de seguridad que el compositor leeria por error, o
    (clave, con) con clave = ('tabla', ruta) | ('eve', id) | ('evet', id) | ('otro', algo)."""
    if rel in CONFIG:
        return None
    if rel.startswith("pk/"):
        partes = rel[3:].split("/")
        if partes[0] in ("evet", "mcht"):
            if len(partes) != 3 or partes[1] != idioma:
                return None
            paq, nom = partes[0], partes[2]
        elif partes[0] == "act" and len(partes) == 3:
            if partes[1] != idioma:
                return None
            paq, nom = "act", partes[2]
        else:
            paq, nom = "/".join(partes[:-1]), partes[-1]
        mt = PIEZA.match(nom)
        if not mt:
            # el compositor lee cualquier nombre que empiece por numero (97000001.lz.antes_x)
            return ("copia", rel) if re.match(r"^\d", nom) else None
        con = mt.group(2) or ""
        if paq in ("eve", "evet"):
            return ((paq, int(mt.group(1))), con)
        return (("otro", paq + "#" + mt.group(1)), con)
    if rel.startswith("idioma/"):
        p = rel.split("/", 2)
        if len(p) < 3 or p[1] != idioma:
            return None
        rel = p[2]
    if not rel.startswith("data_iz/"):
        return None
    carpeta, _, nom = rel.rpartition("/")
    con = ""
    if "+" in nom:
        nom, con = nom.split("+", 1)
    return (("tabla", carpeta + "/" + nom), con)


def inventario(moddir, activos, idioma):
    """{clave: [(mod, con, ruta absoluta, rel)]} y lista de copias de seguridad (ruta absoluta)."""
    inv, copias = {}, []
    for mod in activos:
        raiz = os.path.join(moddir, mod)
        for carpeta, _, nombres in os.walk(raiz):
            for nom in sorted(nombres):
                p = os.path.join(carpeta, nom)
                rel = _rel(raiz, p)
                c = clasificar(rel, idioma)
                if c is None:
                    continue
                if c[0] == "copia":
                    copias.append(p)
                    continue
                clave, con = c
                if con and con not in activos:
                    continue                    # el compositor la ignora (el otro mod no esta)
                inv.setdefault(clave, []).append((mod, con, p, rel))
    return inv, copias


# --------------------------------------------------------------------------- mezclas
def _leer(p):
    with open(p, "rb") as f:
        return f.read()


def mezclar_tabla(R, ruta, sueltos, base, avisos):
    """sueltos = [(mod, bytes)] en orden; base = bytes. Devuelve bytes."""
    if ruta not in R.TABLAS or R.TABLAS[ruta][0] != "bytes":
        raise ValueError(f"{ruta}: no se como mezclar esta tabla")
    duenos, av = {}, set()
    x = base
    for mod, datos in sueltos:
        rec = R.receta_de(ruta, base, datos)
        if R.aplicar_receta(rec, base, ruta=ruta) != datos:
            raise ValueError(f"{ruta}: la receta de '{mod}' no reproduce su tabla")
        x = R.aplicar_receta(rec, x, None, duenos, mod, av, ruta)
    avisos.extend(sorted(av))
    return x


def mezclar_equipos(R, sueltos, base_h, base_b, avisos, ruta="data_iz/logic/en/team.pkh"):
    """Archivos PackNum (team, paletas ppu/ppb): sueltos = [(mod, pkh, pkb)]. Devuelve (pkh, pkb)."""
    duenos, av = {}, set()
    x = (base_h, base_b)
    for mod, h, b in sueltos:
        rec = R.receta_de(ruta, base_h, h, base_b, b)
        y = R.aplicar_receta(rec, base_h, base_b, ruta=ruta)
        if R.packnum_leer(*y)[2] != R.packnum_leer(h, b)[2]:
            raise ValueError(f"{ruta}: la receta de '{mod}' no reproduce el archivo")
        x = R.aplicar_receta(rec, x[0], x[1], duenos, mod, av, ruta)
    avisos.extend(sorted(av))
    return x


def mezclar_guion(C, G, gid, sueltos, base_eve, base_evet, idioma, avisos):
    """sueltos = [(mod, eve sin comprimir, evet sin comprimir)]. Devuelve (eve, evet) sin comprimir."""
    B = G.leer(base_eve, {idioma: base_evet})
    cambios = []
    for mod, eve, evet in sueltos:
        M = G.leer(eve, {idioma: evet})
        c = G.cambio(B, M, [idioma])
        e2, t2 = G.juntar(B, [(mod, c)], [idioma], [], gid)
        dif = G.igual(G.leer(e2, t2), M, [idioma])
        if dif:
            raise ValueError(f"guion {gid}: el cambio de '{mod}' no reproduce su guion ({dif})")
        cambios.append((mod, c))
    eve, evs = G.juntar(B, cambios, [idioma], avisos, gid)
    G.leer(eve, evs)                             # que se pueda volver a leer
    return eve, evs[idioma]


def planear(moddir, activos, idioma, base, log=print):
    """base(ruta) -> bytes del archivo tal como entra al compositor (original + idioma).
    Devuelve el plan: {'quitar': set(rutas), 'poner': {ruta absoluta en la copia: bytes},
    'informe': [...]}. Cada archivo compartido que no se pueda mezclar se queda como siempre."""
    C, G, R = _herr()
    inv, copias = inventario(moddir, activos, idioma)
    plan = {"quitar": set(copias), "poner": {}, "informe": [], "avisos": []}
    for p in copias:
        plan["informe"].append(f"copia de seguridad que no se usa: {_rel(moddir, p)}")
    orden = {m: i for i, m in enumerate(activos)}

    def compartida(lista):
        mods = {m for m, _, _, _ in lista} | {c for _, c, _, _ in lista if c}
        return len(mods) > 1

    def sueltos_de(lista):
        s = [(m, p, rel) for m, c, p, rel in lista if not c]
        s.sort(key=lambda x: orden[x[0]])
        if len({m for m, _, _ in s}) != len(s):
            raise ValueError("un mod trae el mismo archivo dos veces")
        return s

    def combinados_de(lista):
        return [(m, c, p) for m, c, p, _ in lista if c]

    def destino(mod, rel_suelto):
        return os.path.join(moddir, mod, rel_suelto)

    hechos = set()
    claves = sorted(inv, key=lambda k: (k[0], str(k[1])))
    for clave in claves:
        tipo, cual = clave
        if clave in hechos or tipo == "otro" or not compartida(inv[clave]):
            continue
        try:
            avisos = []
            if tipo == "tabla" and cual in R.TABLAS and R.TABLAS[cual][0] == "packnum":
                rh, rb = cual[:-1] + "h", cual[:-1] + "b"
                kh, kb = ("tabla", rh), ("tabla", rb)
                hechos.update((kh, kb))
                lh, lb = inv.get(kh, []), inv.get(kb, [])
                sh, sb = sueltos_de(lh), sueltos_de(lb)
                if [m for m, _, _ in sh] != [m for m, _, _ in sb]:
                    raise ValueError("team.pkh y team.pkb no vienen juntos")
                if len(sh) < 2:
                    raise ValueError("solo un mod trae su version suelta")
                bh, bb = base(rh), base(rb)
                if bh is None or bb is None:
                    raise ValueError("no tengo el original")
                h, b = mezclar_equipos(R, [(m, _leer(p), _leer(q)) for (m, p, _), (_, q, _) in zip(sh, sb)], bh, bb, avisos, rh)
                # combinados: solo se comparan para el informe
                for (m, c, p) in combinados_de(lh):
                    q = p[:-len("+" + c)][:-1] + "b+" + c
                    try:
                        sub = [(mm, _leer(pp), _leer(qq)) for (mm, pp, _), (_, qq, _) in zip(sh, sb) if mm in (m, c)]
                        hh, bb2 = mezclar_equipos(R, sub, bh, bb, [], rh)
                        igual = R.packnum_leer(hh, bb2)[2] == R.packnum_leer(_leer(p), _leer(q))[2]
                    except (OSError, ValueError):
                        igual = False
                    plan["informe"].append(f"{rh[:-4]} ({m}+{c}): la copia combinada {'es igual a la mezcla' if igual else 'NO es igual a la mezcla (esta desfasada); se usa la mezcla'}")
                    if igual and {x[0] for x in sh} == {m, c}:
                        h, b = _leer(p), _leer(q)
                ultimo, _, rel_h = sh[-1]
                rel_b = sb[-1][2]
                todos = lh + lb
                plan["poner"][destino(ultimo, rel_h)] = h
                plan["poner"][destino(ultimo, rel_b)] = b
                texto = f"{rh[:-4]}: mezcla de {', '.join(m for m, _, _ in sh)}"
            elif tipo == "tabla":
                hechos.add(clave)
                lista = inv[clave]
                s = sueltos_de(lista)
                if len(s) < 2:
                    raise ValueError("solo un mod trae su version suelta")
                b0 = base(cual)
                if b0 is None:
                    raise ValueError("no tengo el original")
                datos = mezclar_tabla(R, cual, [(m, _leer(p)) for m, p, _ in s], b0, avisos)
                for m, c, p in combinados_de(lista):
                    try:
                        sub = [(mm, _leer(pp)) for mm, pp, _ in s if mm in (m, c)]
                        igual = mezclar_tabla(R, cual, sub, b0, []) == _leer(p)
                    except (OSError, ValueError):
                        igual = False
                    plan["informe"].append(f"{cual} ({m}+{c}): la copia combinada {'es igual a la mezcla' if igual else 'NO es igual a la mezcla (esta desfasada); se usa la mezcla'}")
                ultimo, _, rel = s[-1]
                todos = lista
                plan["poner"][destino(ultimo, rel)] = datos
                texto = f"{cual}: mezcla de {', '.join(m for m, _, _ in s)}"
            else:                                       # guion: eve y evet del mismo numero
                ke, kt = ("eve", cual), ("evet", cual)
                hechos.update((ke, kt))
                le, lt = inv.get(ke, []), inv.get(kt, [])
                if not compartida(le + lt):
                    continue
                se, st = sueltos_de(le), sueltos_de(lt)
                mods = sorted({m for m, _, _ in se} | {m for m, _, _ in st}, key=lambda m: orden[m])
                if len(mods) < 2:
                    raise ValueError("solo un mod trae su version suelta")
                E = dict(C.pk_leer(base(EVE + ".pkh"), base(EVE + ".pkb")))
                T = dict(C.pk_leer(base(EVET + ".pkh"), base(EVET + ".pkb")))
                if cual not in E or cual not in T:
                    raise ValueError("no esta en el juego")
                be, bt = C.lz10_des(E[cual]), C.lz10_des(T[cual])
                pe = {m: p for m, p, _ in se}
                pt = {m: p for m, p, _ in st}
                sueltos = [(m, C.lz10_des(_leer(pe[m])) if m in pe else be, C.lz10_des(_leer(pt[m])) if m in pt else bt) for m in mods]
                eve, evet = mezclar_guion(C, G, cual, sueltos, be, bt, idioma, avisos)
                ultimo = mods[-1]
                todos = le + lt
                crudo = None                     # combinada igual a la mezcla: se usan sus bytes
                for m, c, p in combinados_de(le):
                    try:
                        q = os.path.join(moddir, m, "pk", "evet", idioma, os.path.basename(p))
                        ce = C.lz10_des(_leer(p))
                        ct = C.lz10_des(_leer(q)) if os.path.isfile(q) else bt
                        sub = [x for x in sueltos if x[0] in (m, c)]
                        e2, t2 = mezclar_guion(C, G, cual, sub, be, bt, idioma, [])
                        igual = not G.igual(G.leer(e2, {idioma: t2}), G.leer(ce, {idioma: ct}), [idioma])
                    except (OSError, ValueError, KeyError):
                        igual = False
                    plan["informe"].append(f"guion {cual} ({m}+{c}): la copia combinada {'es igual a la mezcla' if igual else 'NO es igual a la mezcla (esta desfasada); se usa la mezcla'}")
                    if igual and set(mods) == {m, c} and (os.path.isfile(q) or not lt):
                        crudo = (_leer(p), _leer(q) if os.path.isfile(q) else None)
                if crudo is None:
                    crudo = (C.lz10_com(eve), C.lz10_com(evet) if (lt or evet != bt) else None)
                plan["poner"][os.path.join(moddir, ultimo, "pk", "eve", f"{cual}.lz")] = crudo[0]
                if crudo[1] is not None:
                    plan["poner"][os.path.join(moddir, ultimo, "pk", "evet", idioma, f"{cual}.lz")] = crudo[1]
                texto = f"guion {cual}: mezcla de {', '.join(mods)}"
        except Exception as e:                   # noqa: BLE001 - ese archivo se compone como siempre
            plan["informe"].append(f"{cual}: no se mezcla ({e}); se usa como siempre")
            log(f"[mezcla] {cual}: no se mezcla ({e}); se compone como siempre")
            continue
        for _, _, p, _ in todos:
            plan["quitar"].add(p)
        plan["informe"].append(texto)
        plan["avisos"].extend(avisos)
        for linea in plan["informe"]:
            if "desfasada" in linea and linea not in plan.get("_dichas", set()):
                plan.setdefault("_dichas", set()).add(linea)
                log("[mezcla] " + linea)
        log("[mezcla] " + texto)
        for a in avisos:
            log("[mezcla] aviso: " + a)
    return plan


# --------------------------------------------------------------------------- composicion
def copiar(moddir, destino, activos, plan):
    quitar = {os.path.normcase(os.path.abspath(p)) for p in plan["quitar"]}
    poner = {os.path.normcase(os.path.abspath(p)): d for p, d in plan["poner"].items()}
    for mod in activos:
        raiz = os.path.join(moddir, mod)
        for carpeta, _, nombres in os.walk(raiz):
            for nom in nombres:
                p = os.path.join(carpeta, nom)
                k = os.path.normcase(os.path.abspath(p))
                if k in quitar or k in poner:
                    continue
                q = os.path.join(destino, mod, _rel(raiz, p))
                os.makedirs(os.path.dirname(q), exist_ok=True)
                shutil.copyfile(p, q)
    for p, datos in plan["poner"].items():
        q = os.path.join(destino, _rel(moddir, p))
        os.makedirs(os.path.dirname(q), exist_ok=True)
        with open(q, "wb") as f:
            f.write(datos)


def componer(root, moddir, base, patches, data, lang, compose, fsmap, guard_changes):
    """mods_l10.compose_mods con otra carpeta de mods (la copia)."""
    exe = root / 'ie1_mods_compose_l10.exe'
    if not exe.is_file():
        raise ValueError('L10 composer missing')
    image = compose(base, patches) if patches else base
    with tempfile.TemporaryDirectory(dir=root, prefix='.mods_l10_') as td:
        t = pathlib.Path(td)
        (t / 'entrada.nds').write_bytes(image)
        (t / 'mods_l10.cfg').write_text('\n'.join(data) + '\n', encoding='ascii')
        env = dict(os.environ)
        env['IE1_MODS_DIR'] = str(pathlib.Path(moddir).resolve())
        env['IE1_TEXTOS'] = lang
        env.pop('IE1_TRAZA', None)
        logpath = root / 'mods_l10_composicion.log'
        print('Starting V13 composer:', ', '.join(data), flush=True)
        with logpath.open('wb') as stream:
            try:
                r = subprocess.run([str(exe)], cwd=t, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=180)
            except subprocess.TimeoutExpired:
                raise ValueError('V13 composer timed out') from None
        log = logpath.read_text(encoding='utf-8', errors='replace')
        print('V13 composer exit:', r.returncode, flush=True)
        errors = [line for line in log.splitlines() if any(x in line for x in ('no pude combinar', 'sin memoria', 'no hay memoria', 'no se pudieron aplicar', 'no existe; se omite', '[L14B] allocation failed', '[L14B] requested'))]
        if r.returncode or errors:
            raise ValueError('V13 data composition failed (exit ' + str(r.returncode) + '): ' + '; '.join(errors[:5]))
        p = t / 'salida.nds'
        if not p.is_file() or p.stat().st_size > 512 * 1024 ** 2:
            raise ValueError('Invalid composer output')
        final = p.read_bytes()
        changes = guard_changes(image, final, fsmap)
    result = dict(patches)
    result.update(changes)
    return result, {'archivos_modificados': sorted(changes), 'sha256': {k: hashlib.sha256(v).hexdigest() for k, v in changes.items()}}


def compose_mods(root, base, patches, selected, lang, compose, fsmap, mods_l10, blob, log=print):
    """Igual que mods_l10.compose_mods, pero mezclando lo que comparten los mods activos.
    Ante cualquier fallo compone exactamente como antes (mods_l10.compose_mods)."""
    root = pathlib.Path(root)
    moddir = root / 'ajustes' / 'mods'
    data = [m for m in selected if m in DATOS]
    if not data:
        return mods_l10.compose_mods(root, base, patches, selected, lang, compose, fsmap)
    try:
        bm, _, _ = fsmap(base)

        def original(rel):
            if rel in patches:
                return patches[rel]
            return blob(base, bm[rel]) if rel in bm else None
        for m in data:
            for p in (moddir / m).rglob('*'):
                if p.is_symlink() or not p.resolve().is_relative_to(moddir.resolve()):
                    raise ValueError('Unsafe mod file: ' + str(p))
        plan = planear(str(moddir), data, lang, original, log)
    except Exception as e:                       # noqa: BLE001 - cualquier fallo: como antes
        log(f"[mezcla] no se pudo preparar la mezcla ({type(e).__name__}: {e}); se compone como siempre")
        return mods_l10.compose_mods(root, base, patches, selected, lang, compose, fsmap)
    if not plan["quitar"] and not plan["poner"]:
        return mods_l10.compose_mods(root, base, patches, selected, lang, compose, fsmap)
    try:
        with tempfile.TemporaryDirectory(dir=root / 'ajustes', prefix='.mezcla_l18_') as td:
            copia = os.path.join(td, 'mods')
            copiar(str(moddir), copia, data, plan)
            result, report = componer(root, copia, base, patches, data, lang, compose, fsmap, mods_l10.guard_changes)
    except Exception as e:                       # noqa: BLE001
        log(f"[mezcla] la composicion con la mezcla fallo ({type(e).__name__}: {e}); se compone como siempre")
        return mods_l10.compose_mods(root, base, patches, selected, lang, compose, fsmap)
    plan.pop("_dichas", None)
    report['mezcla_l18'] = {'version': VERSION, 'informe': plan['informe'], 'avisos': plan['avisos']}
    return result, report
