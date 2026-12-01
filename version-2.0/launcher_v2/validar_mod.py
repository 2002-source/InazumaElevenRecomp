"""Validate a mod folder WITHOUT a ROM: python validar_mod.py <carpeta_del_mod> [--idioma es]
Accepts mod.json / manifest.json and mod.ini + files/. Exit code 0 = valid."""
import sys, argparse
from pathlib import Path
import mods_l21 as M

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('carpeta'); ap.add_argument('--idioma', default=None)
    a = ap.parse_args(argv); p = Path(a.carpeta).resolve()
    try:
        if p.suffix.lower() == '.zip' or p.is_file(): raise ValueError('Solo se admiten carpetas, no .zip: ' + p.name)
        if not M.ID.fullmatch(p.name): raise ValueError('El nombre de la carpeta debe ser ext_<minusculas_digitos_guion_bajo>: ' + p.name)
        if (p / 'trucos.txt').exists() or (p / 'parches.txt').exists(): raise ValueError('Trucos de RAM / parches de codigo no permitidos en mods externos')
        d = M.manifest(p.parent, p.name)
        if a.idioma and a.idioma not in d['languages']: raise ValueError('El mod no admite el idioma ' + a.idioma)
    except Exception as e:
        print('INVALIDO: %s' % e); return 1
    kind = 'mod.ini (NTR)' if d.get('_ini') else 'manifiesto JSON v%d' % d['version']
    print('VALIDO: %s [%s] idiomas=%s operaciones=%d' % (d['id'], kind, ','.join(d['languages']), len(d['operations'])))
    for f in ('requires', 'conflicts', 'load_after'):
        if d.get(f): print('  %s: %s' % (f, ', '.join(d[f])))
    if d.get('_whole'): print('AVISO: reemplazo de archivo completo (mejor un .bps, compatible con otros mods): ' + ', '.join(d['_whole']))
    if d.get('_ini'): print('AVISO: los hashes y el parche BPS se comprueban contra tu ROM al aplicar el mod.')
    return 0

if __name__ == '__main__': sys.exit(main())
