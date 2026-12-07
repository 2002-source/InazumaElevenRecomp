"""IE1-NTR L10: V13 NitroFS composition isolated from guest code and saves."""
import hashlib, os, pathlib, subprocess, tempfile, json, struct
import mods_l21
DATA={'fichajes_imposibles','gerentes','colores_afinidad','entrenamiento_libre','mecanicas_ie2','ojeo_instantaneo','filtros_supertecnicas','valor_escenas','viaje_rapido','descargas_locales','truco_cuadernos_prueba'}
RAM={'pasion_amistad_max': (1,[(0x020caba0,999999),(0x020caba4,999999)]),
     'truco_cuadernos_talentos': (2,[(0x120cab1a,0x6363)])}

AR_SHA={'truco_cuadernos_prueba': '9a97840142da50e4317d5de2b093058f6efd8c56cd0fa55c1f72c253fcc4cbf4', 'gerentes': 'ee08e760a3f8ece408ebc18a88475ce673e4f375424b7982feb2849d8def43a2', 'descargas_locales': 'a7630811b7172fe79b1110e04cb415c60e86f5e104e011a9aec74be83bc503ee'}

def active(root,jp_ready,lang="en"):
    mods=root/'ajustes/mods'; cfg=mods/'mods.cfg'; enabled=[]; locked=[]; flags=0
    for l in cfg.read_text(encoding='utf-8-sig').splitlines() if cfg.is_file() else []:
        l=l.strip()
        if not l or l.startswith(('#',';')) or l in enabled or l in locked:continue
        if l=='voces_jp' and jp_ready:enabled.append(l);continue
        if l=='mecanicas_ie2':
            import roms_mod_l13
            if not roms_mod_l13.ready(root,lang):locked.append(l);continue
        if mods_l21.ID.fullmatch(l):
            if not (mods/l).is_dir():
                print('AVISO: el mod activo "'+l+'" ya no esta instalado: se ignora.',flush=True);continue
            mods_l21.manifest(mods,l)  # full dependency validation after selection
            enabled.append(l);continue
        if l not in DATA and l not in RAM:locked.append(l);continue
        p=mods/l
        if p.is_symlink() or not p.is_dir() or p.resolve().parent!=mods.resolve():raise ValueError('Missing or unsafe mod: '+l)
        if l in RAM:
            v=[]
            for line in (p/'trucos.txt').read_text(encoding='utf-8-sig').splitlines():
                line=line.strip()
                if not line or line.startswith(('#','[')):continue
                a,b=line.split();v.append((int(a,16),int(b,16)))
            mask,want=RAM[l]
            if v!=want:raise ValueError('Unverified RAM cheat: '+l)
            flags|=mask
        enabled.append(l)
    for m in enabled:
        if m in ('gerentes','descargas_locales','truco_cuadernos_prueba'):
            raw=(mods/m/'trucos.txt').read_bytes().replace(b'\r\n',b'\n')
            if hashlib.sha256(raw).hexdigest()!=AR_SHA[m]:raise ValueError('Unverified code mod: '+m)
    mods_l21.selected_external(root,enabled,lang)
    return enabled,locked,flags

def guard_changes(before,after,fsmap):
    bm,bfat,ba=fsmap(before); am,afat,aa=fsmap(after)
    if ba!=aa or bm.keys()!=am.keys() or len(bfat)!=len(afat):raise ValueError('Composer changed filesystem identity')
    if before[:0x200]!=after[:0x200]:raise ValueError('Composer changed NDS header')
    for x in (0x20,0x30,0x40,0x50,0x58):
        off=struct.unpack_from('<I',before,x)[0]; size=struct.unpack_from('<I',before,x+(12 if x in (0x20,0x30) else 4))[0]
        if before[off:off+size]!=after[off:off+size]:raise ValueError('Composer changed protected ROM region')
    protected=set()
    for x in (0x50,0x58):
        off,size=struct.unpack_from('<II',before,x)
        if size%32 or off+size>len(before):raise ValueError('Invalid overlay table')
        protected.update(struct.unpack_from('<I',before,i+24)[0] for i in range(off,off+size,32))
    named={row[0]:key for key,row in bm.items()}; changes={}
    for key,row in bm.items():
        if am[key][0]!=row[0]:raise ValueError('Composer changed file IDs')
    for i,((s,e),(s2,e2)) in enumerate(zip(bfat,afat)):
        if memoryview(before)[s:e]==memoryview(after)[s2:e2]:continue
        key=named.get(i,'')
        if i in protected or not key.startswith('data_iz/'):raise ValueError('Composer changed non-data file: '+str(i)+' '+key)
        changes[key]=bytes(after[s2:e2])
    return changes

def compose_mods(root,base,patches,selected,lang,compose,fsmap):
    data=[m for m in selected if m in {'fichajes_imposibles','gerentes','colores_afinidad','entrenamiento_libre','mecanicas_ie2','ojeo_instantaneo'}]
    if not data:return patches,{}
    moddir=root/'ajustes/mods'; exe=root/'ie1_mods_compose_l10.exe'
    if not exe.is_file():raise ValueError('L10 composer missing')
    # No symlink traversal; no external mods or paths are given to the V13 composer.
    for m in data:
        for p in (moddir/m).rglob('*'):
            if p.is_symlink() or not p.resolve().is_relative_to(moddir.resolve()):raise ValueError('Unsafe mod file: '+str(p))
    image=compose(base,patches) if patches else base
    with tempfile.TemporaryDirectory(dir=root,prefix='.mods_l10_') as td:
        t=pathlib.Path(td); (t/'entrada.nds').write_bytes(image);(t/'mods_l10.cfg').write_text('\n'.join(data)+'\n',encoding='ascii')
        env=dict(os.environ); env['IE1_MODS_DIR']=str(moddir.resolve());env['IE1_TEXTOS']=lang;env.pop('IE1_TRAZA',None)
        logpath=root/'mods_l10_composicion.log'
        print('Starting V13 composer:',', '.join(data),flush=True)
        with logpath.open('wb') as stream:
            try:r=subprocess.run([str(exe)],cwd=t,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=180)
            except subprocess.TimeoutExpired:
                stream.write(b'\nL14: composer timeout after 180 seconds\n');stream.flush()
                raise ValueError('V13 composer timed out; see mods_l10_composicion.log') from None
        log=logpath.read_text(encoding='utf-8',errors='replace')
        print('V13 composer exit:',r.returncode,flush=True)
        errors=[line for line in log.splitlines() if any(x in line for x in ('no pude combinar','sin memoria','no hay memoria','no se pudieron aplicar','no existe; se omite','[L14B] allocation failed','[L14B] requested'))]
        if r.returncode or errors:
            print('V13 composer details:',flush=True)
            for line in errors or log.splitlines()[-30:]:print(line,flush=True)
            raise ValueError('V13 data composition failed; see mods_l10_composicion.log (exit '+str(r.returncode)+')')
        p=t/'salida.nds'
        if not p.is_file() or p.stat().st_size>512*1024**2:raise ValueError('Invalid composer output')
        final=p.read_bytes();changes=guard_changes(image,final,fsmap)
    # Use the original L6 append-only composer to publish, not the raw V13 image.
    result=dict(patches);result.update(changes)
    return result,{'archivos_modificados':sorted(changes),'sha256':{k:hashlib.sha256(v).hexdigest() for k,v in changes.items()}}
