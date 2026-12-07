"""IE1-NTR L24: el lanzador compila el juego en este PC (si falta o si el SDK es nuevo).

Lo llama import_roms.py con la accion "build" justo antes de jugar. Usa:
  sdk/                    SDK del port (motor ya compilado, ntr-recomp, dsd, plantilla; sin nada del juego)
  herramientas/llvm-...   llvm-mingw, que se descarga la primera vez (190 MB, huella comprobada)
  la ROM europea importada (ajustes/roms_l6/ie1_eur.pak o el PAK de lanzador.ini)
Deja el exe donde dice lanzador.ini (runner) con juego_preparado.json al lado (version del SDK).
Sin carpeta sdk/ no hace nada (arbol de desarrollo).
Lineas para la barra del lanzador: "DESCARGA x/y", "PASO n/5 ...", "PROGRESO x/y".
"""
import hashlib, json, os, shutil, sys, time, urllib.request, zipfile
from pathlib import Path

LLVM = {'url': 'https://github.com/mstorsjo/llvm-mingw/releases/download/20260922/llvm-mingw-20260922-ucrt-x86_64.zip',
        'sha256': 'e3ad77d117a4bea19a7a3b333341824d79a5a371004a10e25b8504e7b3047666', 'size': 190725905,
        'dir': 'llvm-mingw-20260922-ucrt-x86_64'}
SOBRA = ('/armv7-w64-mingw32/', '/aarch64-w64-mingw32/', '/i686-w64-mingw32/', '/arm64ec-w64-mingw32/')


def _ini(p: Path):
    if not p.is_file(): return {}
    return dict((a.strip(), b.strip()) for l in p.read_text(encoding='utf-8-sig').splitlines()
                if '=' in l and not l.startswith(('#', ';', '[')) for a, b in [l.split('=', 1)])


def exe_juego(root: Path) -> Path:
    p = Path(_ini(root / 'lanzador.ini').get('runner', '../build/cmake-rel/game/Inazuma Eleven Recomp.exe'))
    return p if p.is_absolute() else (root / p).resolve()


def version_sdk(root: Path):
    try: return json.loads((root / 'sdk' / 'sdk.json').read_text(encoding='utf-8'))['version']
    except (OSError, ValueError, KeyError): return None


def listo(root: Path) -> bool:
    v = version_sdk(root)
    if v is None: return True                      # sin SDK: el exe lo pone el desarrollador
    exe = exe_juego(root)
    try: sello = json.loads((exe.parent / 'juego_preparado.json').read_text(encoding='utf-8')).get('sdk')
    except (OSError, ValueError): sello = None
    return exe.is_file() and sello == v


def _sha(p: Path):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()


def llvm_mingw(root: Path, log) -> Path:
    for c in (root / 'herramientas', root.parent / 'build' / 'herramientas'):   # el segundo: arbol de desarrollo
        if (c / LLVM['dir'] / 'bin' / 'x86_64-w64-mingw32-clang++.exe').is_file(): return c / LLVM['dir']
    herr = root / 'herramientas'; herr.mkdir(parents=True, exist_ok=True)
    z = herr / (LLVM['dir'] + '.zip')
    if not (z.is_file() and z.stat().st_size == LLVM['size'] and _sha(z) == LLVM['sha256']):
        log('Descargando el compilador (llvm-mingw, 190 MB, solo la primera vez)')
        part = z.with_suffix('.part'); n = 0; ultimo = -1
        with urllib.request.urlopen(LLVM['url'], timeout=60) as r, open(part, 'wb') as f:
            while True:
                b = r.read(1 << 20)
                if not b: break
                f.write(b); n += len(b)
                if n >> 22 != ultimo: ultimo = n >> 22; log('DESCARGA %d/%d' % (n >> 20, LLVM['size'] >> 20))
        if _sha(part) != LLVM['sha256']: part.unlink(); raise RuntimeError('La descarga del compilador no coincide con su huella. Vuelve a intentarlo.')
        os.replace(part, z)
    log('Descomprimiendo el compilador')
    tmp = herr / (LLVM['dir'] + '.tmp')
    if tmp.exists(): shutil.rmtree(tmp)
    with zipfile.ZipFile(z) as zz:
        for i in zz.infolist():
            if not any(s in '/' + i.filename for s in SOBRA): zz.extract(i, tmp)
    dest = herr / LLVM['dir']
    if dest.exists(): shutil.rmtree(dest)
    os.replace(tmp / LLVM['dir'], dest); shutil.rmtree(tmp, ignore_errors=True); z.unlink()
    return dest


def asegurar(root: Path, rom_bytes: bytes, log=print):
    root = Path(root)
    if listo(root): return False
    sdk = root / 'sdk'; exe = exe_juego(root)
    log('Preparando el juego en este PC (SDK %s)' % version_sdk(root))
    llvm = llvm_mingw(root, log)
    if exe.is_file() and not (exe.parent / 'juego_preparado.json').is_file():
        copia = exe.with_name(exe.name + '.antes_l24')
        if not copia.exists(): shutil.copy2(exe, copia); log('Copia del exe anterior: ' + copia.name)
        sdl = exe.parent / 'SDL3.dll'
        if sdl.is_file() and not (exe.parent / 'SDL3.dll.antes_l24').exists(): shutil.copy2(sdl, exe.parent / 'SDL3.dll.antes_l24')
    sys.path.insert(0, str(sdk / 'tools'))
    try:
        import importlib, preparar_juego as PJ
        PJ = importlib.reload(PJ); PJ.say = log
        rom = root / 'cache_rom_l24.nds'; trabajo = root / 'cache_compilacion'
        rom.write_bytes(rom_bytes)
        try:
            # el PAK ya se comprobo al importarlo (huella de la ROM original); sus zonas vacias no son de la ROM
            PJ.preparar(sdk, llvm, rom, exe.parent, trabajo, max(1, (os.cpu_count() or 2) * 4 // 5), comprobar_rom=False)
        finally:
            rom.unlink(missing_ok=True); shutil.rmtree(trabajo, ignore_errors=True)
    finally:
        sys.path.remove(str(sdk / 'tools'))
    if exe.name != PJ.EXE and (exe.parent / PJ.EXE).is_file(): os.replace(exe.parent / PJ.EXE, exe)
    return True
