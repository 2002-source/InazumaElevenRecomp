"""IE1-NTR L20: Fichajes imposibles (y Gerentes) generados en el PC de cada persona.

Los dos mods llevan datos del cartucho (tablas, guiones, retratos...), asi que no se reparten
hechos: el lanzador los genera con generadores_l20/crear_fichajes_imposibles.py a partir de
las ROM importadas (la europea base y los idiomas de ajustes/roms_l6). El Equipo Layton
necesita ademas la ROM japonesa: al importarla se guardan sus retratos y sus datos de
unitbase en ajustes/roms_l6/jp_layton (layton(...) de este archivo); sin ella, el mod se
genera sin el Equipo Layton.

Se vuelve a generar solo si cambia algo de lo que usa (generadores, ROM base, idiomas,
japonesa, ojeo instantaneo); el resultado se comprueba antes de cambiar las carpetas. Se
conservan los archivos propios de cada mod que no genera el generador (mod.txt, trucos.txt,
parches.txt...). Registro en ajustes/fichajes_l20.log.
"""
import hashlib, json, os, shutil, struct, subprocess, sys, tempfile
from pathlib import Path

MODS = ("fichajes_imposibles", "gerentes")
GENERADOS = ("pk", "idioma", "data_iz", "fichajes.cfg", "album.cfg")      # lo que escribe el generador
LANGS = ("es", "fr", "de", "it")
VERSION = 1


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def generadores(root):
    return root / "generadores_l20"


def carpeta_layton(root):
    return root / "ajustes" / "roms_l6" / "jp_layton"


def layton_listo(root):
    """Ruta de los datos de la japonesa para el Equipo Layton, o None."""
    d = carpeta_layton(root)
    try:
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        for k, h in m["files"].items():
            f = d / k
            if not f.resolve().is_relative_to(d.resolve()) or _sha(f.read_bytes()) != h:
                return None
        return d
    except (OSError, ValueError, KeyError, TypeError):
        return None


def layton(root, rom_jp, atomic):
    """Al importar la ROM japonesa: guarda los retratos y los datos de unitbase del Equipo
    Layton (lo unico suyo que la europea no trae)."""
    sys.path.insert(0, str(generadores(root)))
    try:
        import crear_npc_entrenador as N
        import equipo_layton as L
        datos = L.datos_jp_de_rom(N, bytes(rom_jp))
    finally:
        sys.path.remove(str(generadores(root)))
    files = {f"fac/{cara}.lz": pieza for cara, pieza in sorted(datos["fac"].items())}
    files["unitbase_228_233.bin"] = b"".join(datos["unitbase"][fila] for fila, _, _ in L.JUG)
    destino = carpeta_layton(root)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destino.parent, prefix=".layton_") as td:
        stage = Path(td) / "nuevo"
        for k, v in files.items():
            atomic(stage / k, v)
        atomic(stage / "manifest.json", json.dumps({"version": VERSION, "rom_sha1": hashlib.sha1(rom_jp).hexdigest(),
                                                   "files": {k: _sha(v) for k, v in files.items()}}, indent=1).encode())
        viejo = Path(td) / "viejo"
        if destino.exists():
            destino.rename(viejo)
        try:
            stage.rename(destino)
        except BaseException:
            if viejo.exists():
                viejo.rename(destino)
            raise


def extension_activa(root, activos):
    """ext_tablas_jugadores (mod de datos que amplia las tablas por fila de unidad): solo si esta ACTIVO y su manifiesto es valido.
    Sin ella Gerentes no anade personajes nuevos y sigue igual (como el Equipo Layton sin la ROM japonesa)."""
    if "ext_tablas_jugadores" not in activos:
        return False
    try:
        import mods_l21
        mods_l21.manifest(root / "ajustes" / "mods", "ext_tablas_jugadores")
        return True
    except Exception:
        return False


def _clave(root, base_sha, ext=False):
    h = hashlib.sha256()
    h.update(f"L20 v{VERSION}\n".encode())
    for f in sorted(generadores(root).glob("*.py")):
        h.update(f.name.encode()); h.update(f.read_bytes())
    h.update(base_sha.encode())
    tienda = root / "ajustes" / "roms_l6"
    for l in LANGS:
        m = tienda / l / "manifest.json"
        h.update(l.encode()); h.update(m.read_bytes() if m.is_file() else b"-")
    jl = layton_listo(root)
    h.update((jl / "manifest.json").read_bytes() if jl else b"sin layton")
    h.update(b"con extension de tablas" if ext else b"sin extension de tablas")
    oj = root / "ajustes" / "mods" / "ojeo_instantaneo" / "pk" / "eve" / "97000001.lz"
    h.update(oj.read_bytes() if oj.is_file() else b"sin ojeo")
    return h.hexdigest()


def _sellos_bien(mods, clave):
    for m in MODS:
        sello = mods / m / "l20_generado.json"
        try:
            s = json.loads(sello.read_text(encoding="utf-8"))
            if s.get("clave") != clave:
                return False
            for k, v in s["files"].items():
                f = mods / m / k
                if not f.is_file() or _sha(f.read_bytes()) != v:
                    return False
        except (OSError, ValueError, KeyError, TypeError):
            return False
    return True


def generar(root, bd, activos, log=print):
    """Lo llama el lanzador (roms_l6 prepare) con la ROM base ya leida. Devuelve True si los
    mods estan al dia (generados ahora o antes)."""
    if not any(m in activos for m in MODS):
        return True
    mods = root / "ajustes" / "mods"
    gen = generadores(root) / "crear_fichajes_imposibles.py"
    if not gen.is_file():
        raise ValueError("Falta generadores_l20/crear_fichajes_imposibles.py")
    ext = extension_activa(root, activos)
    clave = _clave(root, _sha(bytes(bd)), ext)
    if _sellos_bien(mods, clave):
        return True
    jl = layton_listo(root)
    log("Generando Fichajes imposibles y Gerentes" + (" con el Equipo Layton" if jl else " (sin la ROM japonesa: sin el Equipo Layton)"))
    registro = root / "ajustes" / "fichajes_l20.log"
    with tempfile.TemporaryDirectory(dir=mods.parent, prefix=".generar_l20_") as td:
        t = Path(td)
        rom = t / "base.nds"
        rom.write_bytes(bytes(bd))
        stage = t / "mods"
        stage.mkdir()
        for m in MODS:                                   # lo propio de cada mod se conserva
            if (mods / m).is_dir():
                for f in (mods / m).rglob("*"):
                    if f.is_symlink() or not f.resolve().is_relative_to((mods / m).resolve()):
                        raise ValueError("Ruta de mod no segura: " + str(f))
                shutil.copytree(mods / m, stage / m)
        oj = mods / "ojeo_instantaneo" / "pk" / "eve" / "97000001.lz"
        if oj.is_file():
            (stage / "ojeo_instantaneo" / "pk" / "eve").mkdir(parents=True)
            shutil.copy2(oj, stage / "ojeo_instantaneo" / "pk" / "eve" / "97000001.lz")
        mod_txt = {m: (mods / m / "mod.txt").read_bytes() for m in MODS if (mods / m / "mod.txt").is_file()}
        args = [sys.executable, "-I", str(gen), "--rom", str(rom), "--idiomas", str(root / "ajustes" / "roms_l6"),
                "--mods", str(stage)] + (["--layton", str(jl)] if jl else []) + (["--extension"] if ext else [])
        env = dict(os.environ, PYTHONPATH=str(generadores(root)), PYTHONIOENCODING="utf-8")
        with open(registro, "w", encoding="utf-8") as reg:
            r = subprocess.run(args, stdout=reg, stderr=subprocess.STDOUT, cwd=str(generadores(root)), env=env)
        if r.returncode != 0:
            raise ValueError("El generador de Fichajes imposibles fallo (mira ajustes/fichajes_l20.log)")
        for m in MODS:
            d = stage / m
            if not (d / "fichajes.cfg").is_file() or not any((d / "pk").rglob("*.lz")):
                raise ValueError(f"El generador no hizo el mod {m} entero")
            if m in mod_txt:
                (d / "mod.txt").write_bytes(mod_txt[m])
            files = {f.relative_to(d).as_posix(): _sha(f.read_bytes()) for f in d.rglob("*")
                     if f.is_file() and f.name != "l20_generado.json"}
            (d / "l20_generado.json").write_text(json.dumps({"clave": clave, "layton": bool(jl), "extension": ext, "files": files}, indent=1),
                                                encoding="utf-8")
        for m in MODS:                                   # cambiar las carpetas (con vuelta atras)
            viejo = t / ("viejo_" + m)
            if (mods / m).exists():
                (mods / m).rename(viejo)
            try:
                (stage / m).rename(mods / m)
            except BaseException:
                if viejo.exists():
                    viejo.rename(mods / m)
                raise
    log("Fichajes imposibles y Gerentes generados")
    return True
