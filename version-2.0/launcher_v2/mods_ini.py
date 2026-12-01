"""Adapter: NTR-format mods (mod.ini + files/ [+ .bps]) -> universal (U1) operations.

Same loader, same order, same validation: an NTR mod is read here and turned into the
operations that mods_l21.apply already verifies and composes (bytes / file). Data only;
overlays, code and RAM cheats are rejected with a clear message."""
import re
import zlib
import mods_l21 as M

require = M.require
ALL_LANGS = ['en', 'es', 'fr', 'de', 'it']
TOP = {'mod.ini', 'files', 'settings.json', 'imagen.bmp', 'README.txt', 'README.md', 'hd'}
KEYS = {'name', 'version', 'author', 'description', 'game', 'type', 'language',
        'languages', 'requires', 'conflicts', 'load_after', 'license'}
MAX_OPS = 10000


def parse_ini(text):
    d, sec = {}, None
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line[0] in '#;': continue
        if line.startswith('['):
            require(line.endswith(']'), 'mod.ini linea %d invalida' % n); sec = line[1:-1].strip().lower(); continue
        require('=' in line, 'mod.ini linea %d invalida' % n)
        k, v = (x.strip() for x in line.split('=', 1))
        if sec == 'mod': require(k not in d, 'mod.ini: clave repetida ' + k); d[k] = v
    return d


def csv(v):
    return [x.strip() for x in v.split(',') if x.strip()]


def manifest(p, name):
    """Structural validation (no ROM needed). Returns a manifest-like dict marked _ini."""
    for q in p.iterdir():
        require(q.name != 'overlays', 'overlays/ no esta soportado por el cargador universal: ' + name)
        require(q.name in TOP, 'Archivo no permitido en mod.ini: ' + q.name)
        if q.is_dir(): M.directory(q)
        else: M.regular(q)
    raw = M.regular(p / 'mod.ini'); require(len(raw) <= 64 * 1024, 'mod.ini demasiado grande')
    ini = parse_ini(raw.decode('utf-8-sig'))
    require(set(ini) <= KEYS, 'mod.ini: claves desconocidas ' + str(sorted(set(ini) - KEYS)))
    require(ini.get('game', 'IE1_EUR') == 'IE1_EUR', 'Mod para otro juego: ' + name)
    require(ini.get('type', 'data') == 'data', 'Tipo de mod no soportado: ' + ini.get('type', ''))
    langs = csv(ini['languages']) if 'languages' in ini else ALL_LANGS
    require(bool(langs) and all(x in M.LANGS for x in langs) and len(set(langs)) == len(langs), 'Idiomas invalidos')
    d = {'version': 3, 'id': name, 'type': 'data', 'languages': langs, '_ini': True,
         'requires': csv(ini.get('requires', '')), 'conflicts': csv(ini.get('conflicts', '')),
         'load_after': csv(ini.get('load_after', '')), 'name': ini.get('name', name)}
    for f in ('requires', 'conflicts', 'load_after'):
        v = d[f]
        require(all(re.fullmatch(r'[a-z0-9_]{1,52}', x) and x != name for x in v) and len(set(v)) == len(v), 'Dependencias invalidas: ' + name)
    require(not set(d['requires']) & set(d['conflicts']), 'Dependencia contradictoria')
    root = p / 'files'; files = []
    if root.exists():
        M.directory(root)
        for q in sorted(root.rglob('*')):
            if q.is_dir(): M.directory(q); continue
            M.regular(q)
            rel = q.relative_to(root).as_posix(); M.safe_path(rel)
            require(not rel.lower().endswith(('.exe', '.dll', '.py', '.nds', '.pak', '.elf', '.arm', '.zip')), 'Archivo no permitido: ' + rel)
            files.append(rel)
    require(bool(files) and len(files) <= MAX_OPS, 'files/ vacio o con demasiados archivos: ' + name)
    seen = {}
    for rel in files:
        tgt = rel[:-4] if rel.endswith('.bps') else rel
        require(tgt not in seen, 'Un archivo y su parche .bps a la vez: ' + tgt); seen[tgt] = rel
        require(tgt.startswith(M.PREFIXES) or tgt in M.TABLES or tgt == 'data_iz/logic/en/team', 'Recurso no autorizado: ' + tgt)
    d['operations'] = [{'op': 'ini', 'path': t, 'lang': 'all', '_src': r} for t, r in sorted(seen.items())]
    d['_whole'] = sorted(t for t, r in seen.items() if not r.endswith('.bps'))
    return d


def varint(b, i):
    n, shift = 0, 1
    while True:
        require(i < len(b), 'BPS truncado'); x = b[i]; i += 1
        n += (x & 0x7f) * shift
        if x & 0x80: return n, i
        shift <<= 7; n += shift


def bps_apply(src, patch):
    require(len(patch) >= 19 and patch[:4] == b'BPS1', 'Parche BPS invalido')
    le = lambda b: int.from_bytes(b, 'little')
    require(zlib.crc32(patch[:-4]) == le(patch[-4:]), 'BPS danado (CRC del parche)')
    i = 4; ss, i = varint(patch, i); ts, i = varint(patch, i); ms, i = varint(patch, i); i += ms
    require(ss == len(src) and zlib.crc32(src) == le(patch[-12:-8]), 'El parche BPS no es para este archivo original')
    require(ts <= M.MAX, 'BPS demasiado grande')
    out = bytearray(ts); o = sro = tro = 0; end = len(patch) - 12
    while i < end:
        d, i = varint(patch, i); cmd, ln = d & 3, (d >> 2) + 1
        require(o + ln <= ts, 'BPS fuera de rango')
        if cmd == 0:
            require(o + ln <= ss, 'BPS fuera de rango'); out[o:o + ln] = src[o:o + ln]; o += ln
        elif cmd == 1:
            require(i + ln <= end, 'BPS truncado'); out[o:o + ln] = patch[i:i + ln]; i += ln; o += ln
        else:
            r, i = varint(patch, i); r = -(r >> 1) if r & 1 else r >> 1
            if cmd == 2:
                sro += r; require(0 <= sro and sro + ln <= ss, 'BPS fuera de rango'); out[o:o + ln] = src[sro:sro + ln]; sro += ln; o += ln
            else:
                tro += r; require(0 <= tro < o, 'BPS fuera de rango')
                for _ in range(ln): out[o] = out[tro]; o += 1; tro += 1
    require(o == ts and zlib.crc32(bytes(out)) == le(patch[-8:-4]), 'BPS: resultado incorrecto')
    return bytes(out)


def table_ops(path, before, after):
    require(len(before) == len(after), 'Tabla con tamano distinto no permitida: ' + path)
    ops, i, n = [], 0, len(before)
    while i < n:
        if before[i] == after[i]: i += 1; continue
        j, last = i + 1, i
        while j < n and j - last <= 16:
            if before[j] != after[j]: last = j
            j += 1
        j = last + 1
        ops.append({'op': 'bytes', 'path': path, 'lang': 'all', 'offset': i, 'before': before[i:j].hex(), 'after': after[i:j].hex()}); i = j
    require(len(ops) <= MAX_OPS, 'Demasiados cambios en ' + path)
    return ops


def expand(p, d, name, original):
    """Turn files/ into verified operations. Patches are always over the original file."""
    out = []
    for ph in d['operations']:
        path, rel = ph['path'], ph['_src']; data = M.regular(p / 'files' / rel)
        before = original(path); require(before is not None, name + ': el juego no tiene ' + path + ' (no se pueden crear archivos)')
        before = bytes(before); after = bps_apply(before, data) if rel.endswith('.bps') else data
        if after == before: continue
        if path in M.TABLES:
            out += table_ops(path, before, after)
        else:
            op = {'op': 'file', 'path': path, 'lang': 'all', 'before_sha256': M.sha(before), 'payload': 'payload/' + M.sha(after) + '.bin', 'sha256': M.sha(after)}
            M.validate(op, d['languages']); op['_data'] = after; out.append(op)
    require(bool(out), name + ': ninguna operacion (el mod no cambia nada)')
    return out
