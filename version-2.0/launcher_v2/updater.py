"""IE1-NTR L27: actualizaciones del lanzador.

Lo llama lanzador.cpp (con el Python del paquete) en tres modos:
  comprobar  Pregunta a GitHub por la ultima version publicada y escribe ajustes/actualizacion.json.
             Nunca falla ruidosamente: sin red => estado "sin_red".
  descargar  Baja el zip de esa version, comprueba su SHA-256 (el .sha256 publicado a su lado) y lo
             descomprime en actualizaciones/<version>/. Lineas para la barra: "DESCARGA x/y" (MB),
             "VERIFICANDO", "EXTRAER i/n", "LISTO", "ERROR ...".
  aplicar    (con el lanzador ya cerrado) copia la version descargada sobre la instalacion, sin tocar
             partidas, ajustes, mods activados, ROM importada, SDK compilado ni el Python, y reabre el lanzador.
Ajustes opcionales en ajustes/actualizaciones.cfg:  auto=0 (no buscar),  repo=usuario/repositorio,  api=URL (pruebas).
No se envia nada del usuario: solo una peticion GET anonima a la API publica de releases.
"""
import argparse, hashlib, json, os, re, shutil, sys, time, urllib.request, zipfile
from pathlib import Path

REPO = '2002-source/InazumaElevenRecomp'
API = 'https://api.github.com'
UA = 'IE1NTR-launcher-updater'
SUFIJO_VIEJO = '.l27old'
# Rutas (relativas a la carpeta raiz del paquete, en minusculas) que una actualizacion NUNCA sobrescribe.
PROTEGIDAS_DIR = ('data/python/', 'data/herramientas/', 'data/cache_compilacion/', 'data/arte_local/', 'data/backups/', 'game/saves/', 'game/logs/')
PROTEGIDAS_FICHERO = {'data/ie1_eur.ini', 'data/lanzador.ini', 'data/python.cfg'}
MODS_CFG = {'mods.cfg', 'mods_l11_activos.cfg'}


def log_a(base: Path):
    f = open(base / 'actualizar_l27.log', 'a', encoding='utf-8')
    def log(s):
        print(s, flush=True); f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + str(s) + '\n'); f.flush()
    return log


def ini(p: Path):
    if not p.is_file(): return {}
    return dict((a.strip(), b.strip()) for l in p.read_text(encoding='utf-8-sig').splitlines()
                if '=' in l and not l.startswith(('#', ';', '[')) for a, b in [l.split('=', 1)])


def version_tuple(v):
    m = re.search(r'\d+(?:\.\d+)*', v or '')
    return tuple(int(x) for x in m.group(0).split('.')) if m else None


def version_local(base: Path):
    try: return (base / 'version.txt').read_text(encoding='utf-8').strip()
    except OSError: return None


def pedir(url, timeout):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/vnd.github+json'}), timeout=timeout)


def estado_path(base): return base / 'ajustes' / 'actualizacion.json'


def escribir_estado(base, d):
    p = estado_path(base); p.parent.mkdir(parents=True, exist_ok=True)
    d['comprobado'] = int(time.time())
    tmp = p.with_suffix('.tmp'); tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8'); os.replace(tmp, p)


def elegir(rel):
    """De una release de GitHub saca (zip, sha256) o None."""
    assets = {a['name']: a['browser_download_url'] for a in rel.get('assets', []) if a.get('name') and a.get('browser_download_url')}
    for n, u in sorted(assets.items()):
        if n.lower().endswith('.zip') and n + '.sha256' in assets:
            return {'zip': n, 'url': u, 'sha_url': assets[n + '.sha256']}
    return None


def comprobar(base: Path, log):
    cfg = ini(base / 'ajustes' / 'actualizaciones.cfg')
    for q in list(base.parent.glob('*' + SUFIJO_VIEJO)) + list(base.rglob('*' + SUFIJO_VIEJO)):
        try: q.unlink()
        except OSError: pass
    actual = version_local(base)
    if cfg.get('auto', '1') == '0': log('Busqueda automatica desactivada (auto=0)'); return
    if not actual or not version_tuple(actual):
        log('Sin version.txt (arbol de desarrollo): no se comprueba'); escribir_estado(base, {'estado': 'sin_version'}); return
    api = cfg.get('api', API).rstrip('/'); repo = cfg.get('repo', REPO)
    try:
        with pedir(f'{api}/repos/{repo}/releases/latest', 8) as r: rel = json.loads(r.read().decode('utf-8'))
    except Exception as e:
        log(f'Sin red o sin respuesta ({type(e).__name__}): se omite'); escribir_estado(base, {'estado': 'sin_red', 'actual': actual}); return
    nueva = rel.get('tag_name') or rel.get('name') or ''
    tn, ta = version_tuple(nueva), version_tuple(actual)
    el = elegir(rel)
    if not tn or not ta: log(f'No se entiende la version "{nueva}"'); escribir_estado(base, {'estado': 'sin_red', 'actual': actual}); return
    if tn <= ta: log(f'Al dia: {actual} (ultima publicada {nueva})'); escribir_estado(base, {'estado': 'al_dia', 'actual': actual, 'ultima': nueva}); return
    if not el: log(f'Hay {nueva} pero sin zip + .sha256 publicados: se ignora'); escribir_estado(base, {'estado': 'al_dia', 'actual': actual, 'ultima': nueva}); return
    log(f'Version nueva: {nueva} (instalada {actual})')
    escribir_estado(base, {'estado': 'nueva', 'actual': actual, 'ultima': nueva, 'notas': (rel.get('body') or '')[:900], **el})


def descargar(base: Path, log):
    try: st = json.loads(estado_path(base).read_text(encoding='utf-8'))
    except (OSError, ValueError): log('ERROR No hay una actualizacion pendiente que descargar'); return 1
    if st.get('estado') != 'nueva': log('ERROR No hay una actualizacion pendiente que descargar'); return 1
    for u in (st['url'], st['sha_url']):
        if not u.startswith('https://') and not u.startswith('http://127.0.0.1'): log('ERROR URL no permitida'); return 1
    ver = re.sub(r'[^0-9A-Za-z.]', '_', st['ultima'])
    dest = base / 'actualizaciones'; dest.mkdir(parents=True, exist_ok=True)
    zp = dest / (ver + '.zip'); part = zp.with_suffix('.part')
    try:
        with pedir(st['sha_url'], 20) as r: esperado = r.read().decode('utf-8', 'replace').split()[0].lower()
        if not re.fullmatch(r'[0-9a-f]{64}', esperado): raise RuntimeError('El .sha256 publicado no es valido')
        log('Descargando ' + st['zip'])
        h = hashlib.sha256(); n = 0; ultimo = -1
        with pedir(st['url'], 60) as r, open(part, 'wb') as f:
            total = int(r.headers.get('Content-Length') or 0) or 1
            while True:
                b = r.read(1 << 20)
                if not b: break
                f.write(b); h.update(b); n += len(b)
                if n >> 20 != ultimo: ultimo = n >> 20; log('DESCARGA %d/%d' % (n >> 20, max(total >> 20, n >> 20)))
        log('VERIFICANDO')
        if h.hexdigest() != esperado: part.unlink(missing_ok=True); raise RuntimeError('La descarga no coincide con su huella SHA-256. Se descarta.')
        os.replace(part, zp)
        stage = dest / ver
        if stage.exists(): shutil.rmtree(stage)
        with zipfile.ZipFile(zp) as z:
            nombres = z.infolist(); tops = {i.filename.split('/', 1)[0] for i in nombres if i.filename.strip('/')}
            for i in nombres:
                p = Path(i.filename)
                if p.is_absolute() or '..' in p.parts or ':' in i.filename: raise RuntimeError('Zip con rutas no permitidas: ' + i.filename)
            if len(tops) != 1: raise RuntimeError('El zip no tiene una sola carpeta raiz')
            for k, i in enumerate(nombres, 1):
                z.extract(i, stage)
                if k % 50 == 0 or k == len(nombres): log('EXTRAER %d/%d' % (k, len(nombres)))
        raiz = stage / next(iter(tops))
        if not (raiz / 'data').is_dir(): raise RuntimeError('El zip no parece un paquete del juego (falta data/)')
        zp.unlink(missing_ok=True)
        (dest / 'pendiente.json').write_text(json.dumps({'version': st['ultima'], 'raiz': str(raiz)}, ensure_ascii=False), encoding='utf-8')
        log('LISTO ' + st['ultima']); return 0
    except Exception as e:
        part.unlink(missing_ok=True); log('ERROR ' + str(e)); return 1


def protegida(rel: str) -> bool:
    r = rel.lower()
    if r in PROTEGIDAS_FICHERO or r.endswith('.log') or any(r.startswith(d) for d in PROTEGIDAS_DIR): return True
    if r.startswith('data/ajustes/'):
        return not (r.startswith('data/ajustes/mods/') and r.rsplit('/', 1)[-1] not in MODS_CFG)
    return False


def esperar_pid(pid, log):
    if not pid: return
    if os.name == 'nt':
        import ctypes
        k = ctypes.windll.kernel32; h = k.OpenProcess(0x00100000, False, int(pid))   # SYNCHRONIZE
        if h: k.WaitForSingleObject(h, 60000); k.CloseHandle(h)
    else:
        for _ in range(120):
            try: os.kill(int(pid), 0)
            except OSError: return
            time.sleep(.5)


def poner(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + '.l27nuevo'); shutil.copy2(src, tmp)
    try: os.replace(tmp, dst)
    except PermissionError:                     # el exe en uso no se puede sobrescribir, pero si renombrar
        viejo = dst.with_name(dst.name + SUFIJO_VIEJO)
        if viejo.exists(): viejo.unlink()
        os.replace(dst, viejo); os.replace(tmp, dst)


def aplicar(base: Path, log, pid, relanzar):
    try: pen = json.loads((base / 'actualizaciones' / 'pendiente.json').read_text(encoding='utf-8'))
    except (OSError, ValueError): log('ERROR No hay actualizacion descargada'); return 1
    raiz = Path(pen['raiz']); top = base.parent
    if not (raiz / 'data').is_dir(): log('ERROR La actualizacion descargada no esta completa'); return 1
    esperar_pid(pid, log)
    copiados = omitidos = 0; fallos = []
    for src in sorted(p for p in raiz.rglob('*') if p.is_file()):
        rel = src.relative_to(raiz).as_posix()
        if protegida(rel) or rel == 'data/version.txt': omitidos += 1; continue
        try: poner(src, top / rel); copiados += 1
        except Exception as e: fallos.append(f'{rel}: {e}')
    if fallos:
        for f in fallos[:20]: log('FALLO ' + f)
        log(f'ERROR {len(fallos)} archivos no se pudieron copiar; se conserva la version anterior'); return 1
    (base / 'version.txt').write_text(pen['version'] + '\n', encoding='utf-8')
    shutil.rmtree(base / 'actualizaciones', ignore_errors=True)
    try: estado_path(base).unlink()
    except OSError: pass
    log(f'LISTO {pen["version"]}: {copiados} archivos copiados, {omitidos} conservados')
    if relanzar and Path(relanzar).is_file():
        import subprocess
        fl = (0x00000008 | 0x00000200) if os.name == 'nt' else 0
        subprocess.Popen([relanzar], cwd=str(top), creationflags=fl, close_fds=True)
    return 0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('modo', choices=['comprobar', 'descargar', 'aplicar'])
    ap.add_argument('--launcher', required=True); ap.add_argument('--pid'); ap.add_argument('--relanzar')
    a = ap.parse_args(); base = Path(a.launcher).resolve(); log = log_a(base)
    try:
        if a.modo == 'comprobar': comprobar(base, log); return 0
        if a.modo == 'descargar': return descargar(base, log)
        return aplicar(base, log, a.pid, a.relanzar)
    except Exception as e:
        log('ERROR ' + repr(e)); return 1 if a.modo != 'comprobar' else 0


if __name__ == '__main__':
    sys.exit(main())
