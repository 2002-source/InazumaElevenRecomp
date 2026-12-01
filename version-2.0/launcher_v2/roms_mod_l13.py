"""Local Firestorm resources for IE2 mechanics. No donor ROM is copied or patched."""
import hashlib, json, os, shutil, struct, sys, tempfile
from pathlib import Path
LANGS={'en':'P','es':'S','fr':'F','de':'D','it':'I'}
FOLDERS={'en':'en','es':'sp','fr':'fr','de':'ge','it':'it'}
MOD='mecanicas_ie2'
def digest(b):return hashlib.sha256(b).hexdigest()
def store(root):return root/'ajustes'/'roms_mod_l13'
def manifest(root,lang):
    p=store(root)/lang/'manifest.json'
    try:
        m=json.loads(p.read_text(encoding='utf-8'))
        if m['code']!='BEE'+LANGS[lang] or not m['files']:return None
        for k,h in m['files'].items():
            f=p.parent/k
            if not f.resolve().is_relative_to(p.parent.resolve()) or not f.is_file() or digest(f.read_bytes())!=h:return None
        return m
    except (OSError,ValueError,KeyError,TypeError):return None

def ready(root,lang):return lang in LANGS and bool(manifest(root,'en')) and bool(manifest(root,lang))
def status(root):
    from roms_l6 import atomic
    base=bool(manifest(root,'en'))
    atomic(root/'ajustes'/'roms_mod_l13.cfg', ''.join(f'{l}={int(base and bool(manifest(root,l)))}\n' for l in LANGS).encode())

def donor_files(lang):
    c=FOLDERS[lang]
    files=[f'data_iz/pic2d/menu/{c}/SMStat.SPF_',*[f'data_iz/pic2d/{c}/mbd_z0{i}.pac_' for i in range(1,5)],*[f'data_iz/pic3d/{c}/{n}.{ext}' for n in ('menu_special_comand','cl_bonus') for ext in ('SPL','SPD')],*[f'data_iz/pic3d/script/{c}/mbv_c.{ext}' for ext in ('pkh','pkb')]]
    if lang=='en':files+=['data_iz/logic/en/command.dat','data_iz/logic/en/command.STR','data_iz/logic/lvup_command.dat']
    return files

def import_rom(root,pak,lang,source):
    from roms_l6 import unpack_pak,fsmap,blob,atomic
    if lang not in LANGS:raise ValueError('Unsupported IE2 language')
    p=root/'ajustes/roms_l6/ie1_eur.pak';unpack_pak(p if p.is_file() else pak)
    if lang!='en' and not ready(root,'en'):raise ValueError('Import Firestorm English base first')
    if source is None or not 0x4000<=source.stat().st_size<=512*1024**2:raise ValueError('Invalid donor ROM size')
    d=source.read_bytes();code='BEE'+LANGS[lang]
    if d[12:16]!=code.encode():raise ValueError('Wrong ROM: expected Firestorm '+code)
    m,_,_=fsmap(d);files={k:blob(d,m[k]) for k in donor_files(lang) if k in m}
    missing=set(donor_files(lang))-files.keys()
    if missing:raise ValueError('Missing IE2 resources: '+', '.join(sorted(missing)))
    # Keep only the selected language; V13 tries en before the other folders.
    c=FOLDERS[lang];prefix=f'data_iz/pic3d/{c}/'
    direct=prefix+'ply_bkr01.pac_'
    if direct in m:files[direct]=blob(d,m[direct])
    else:
        for ext in ('pkh','pkb'):
            k=prefix+'common.'+ext
            if k not in m:raise ValueError('Missing IE2 level-up bubble: '+k)
            files[k]=blob(d,m[k])
    # Check actual graphic pieces and marks before accepting donor.
    sys.path.insert(0,str(root/'generadores_l13'))
    import crear_mod_niveles as gen
    import zlib
    def require(v,label):
        if not v:raise ValueError('Invalid IE2 resource: '+label)
    icons=gen.piezas_spf(files[f'data_iz/pic2d/menu/{c}/SMStat.SPF_'])
    require(all(icons.get(f'MSUP_Z0{i}') for i in (6,7,8)),'grade icons')
    for n,piece in [('menu_special_comand','HWD_I04.PAC_'),('cl_bonus','BGDN_B06.PAC_')]:
        require(gen.piezas_spl(files[prefix+n+'.SPL'],files[prefix+n+'.SPD']).get(piece),piece)
    def pk_get(h,b,name):
        require(len(h)%16==0,'PK index')
        for i in range(0,len(h),16):
            k,o,n,_=struct.unpack_from('<4I',h,i)
            if k==zlib.crc32(name.encode()) and n and o+n<=len(b):return b[o:o+n]
        raise ValueError('Missing donor piece: '+name)
    pref=f'data_iz/pic3d/script/{c}/mbv_c.'
    for i in range(50,59):require(pk_get(files[pref+'pkh'],files[pref+'pkb'],f'mbv_c{i:03d}.pac_'),'grade mark')
    bubble=files[direct] if direct in files else pk_get(files[prefix+'common.pkh'],files[prefix+'common.pkb'],'ply_bkr01.pac_')
    raw=gen.lz10_des(bubble);n=struct.unpack_from('<I',raw)[0];off=struct.unpack_from('<I',raw,4+8*(n-1))[0];require(raw[off]>=9,'level-up animation')
    # Retain extracted bubble only, not its containing bank; same for mbv_c.
    files[direct]=bubble
    for ext in ('pkh','pkb'):files.pop(prefix+'common.'+ext,None)
    h,b=files.pop(pref+'pkh'),files.pop(pref+'pkb');idx=bytearray();buf=bytearray()
    for i in range(50,59):
        name=f'mbv_c{i:03d}.pac_';v=pk_get(h,b,name);idx+=struct.pack('<4I',zlib.crc32(name.encode()),len(buf),len(v),0);buf+=v
    files[pref+'pkh']=bytes(idx);files[pref+'pkb']=bytes(buf)
    if lang=='en':
        require(len(files['data_iz/logic/en/command.dat'])%28==0 and len(files['data_iz/logic/en/command.STR'])%32==0,'command table')
    target=store(root)/lang;target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.import_') as td:
        stage=Path(td)/'new';stage.mkdir()
        for k,v in files.items():atomic(stage/k,v)
        atomic(stage/'manifest.json',json.dumps({'code':code,'rom_sha256':digest(d),'files':{k:digest(v) for k,v in files.items()}},indent=2).encode())
        backup=Path(td)/'old'
        if target.exists():target.rename(backup)
        try:stage.rename(target)
        except BaseException:
            if backup.exists():backup.rename(target)
            raise
    status(root)

def generate(root,base,lang):
    """Run exact V13 generator using local donor extracts, only for active language."""
    from roms_l6 import fsmap,blob,atomic
    if not ready(root,lang):raise ValueError('Import Firestorm base and selected language first')
    mod=root/'ajustes/mods'/MOD; langs={'en',lang}; packages=root/'ajustes/roms_l6'
    if not (mod/'mod.txt').is_file():raise ValueError('Missing mechanics mod L12')
    # Hash actual inputs and generated outputs, so changing languages or imports invalidates cache.
    bm,_,_=fsmap(base)
    h=hashlib.sha256()
    for l in sorted(langs):
        h.update(json.dumps(manifest(root,l),sort_keys=True).encode())
        if l!='en':
            if not (packages/l/'manifest.json').is_file():raise ValueError('Import the IE1 language first')
            for f in sorted((packages/l/'data_iz/pic3d').rglob('*')):
                if f.is_file():h.update(f.relative_to(packages/l).as_posix().encode());h.update(f.read_bytes())
    for f in sorted((root/'generadores_l13').glob('*.py')):h.update(f.name.encode());h.update(f.read_bytes())
    h.update(lang.encode())
    key=h.hexdigest();stamp=mod/'l13_generado.json'
    try:
        old=json.loads(stamp.read_text());
        if old['key']==key and all((mod/k).is_file() and digest((mod/k).read_bytes())==v for k,v in old['files'].items()):return
    except (OSError,ValueError,KeyError,TypeError):pass
    sys.path.insert(0,str(root/'generadores_l13'))
    import crear_mod_niveles as gen
    import crear_npc_entrenador as npc
    saved=(gen.IE1,gen.leer_rom,gen.archivo_rom,gen.roms_ie2,gen.con_paquete,npc.archivo_rom,sys.argv)
    sources={l:{k:(store(root)/l/k).read_bytes() for k in manifest(root,l)['files']} for l in langs}
    def getrom(s):return base if s=='base' else sources[s]
    def getfile(rom,path):
        k=path.strip('/')
        if isinstance(rom,dict):
            if k in rom:return rom[k]
        elif k in bm:return blob(rom,bm[k])
        raise SystemExit('No esta en la ROM: '+path)
    with tempfile.TemporaryDirectory(dir=mod.parent,prefix='.generate_l13_') as td:
        t=Path(td);stage=t/'mods'/MOD
        # Start fresh for generated files; preserve own mod configs and IE1-only graphics.
        for f in mod.rglob('*'):
            if f.is_symlink() or not f.resolve().is_relative_to(mod.resolve()):raise ValueError('Unsafe mod path: '+str(f))
        shutil.copytree(mod,stage)
        (stage/'exp_x2.pac').unlink(missing_ok=True)
        (stage/'parches.txt').unlink(missing_ok=True)
        gen.IE1=str(t);gen.leer_rom=getrom;gen.archivo_rom=getfile;gen.roms_ie2=lambda a:{l:l for l in ('en','es','fr','de','it') if l in langs};gen.con_paquete=lambda a,l:l in langs;npc.archivo_rom=getfile
        sys.argv=['crear_mod_niveles.py','--ie1','base','--ie2','en','--idiomas',str(packages)]+(['--ie2-'+lang,lang] if lang!='en' else [])
        try:gen.main()
        finally:gen.IE1,gen.leer_rom,gen.archivo_rom,gen.roms_ie2,gen.con_paquete,npc.archivo_rom,sys.argv=saved
        # Preserve other language trees; only the active/base language is regenerated.
        for sub in ('idioma','pk/act'):
            for f in (mod/sub).glob('*'):
                if f.is_dir() and f.name not in langs:shutil.copytree(f,stage/sub/f.name,dirs_exist_ok=True)
        # Preserve all non-donor resources previously shipped (e.g. Tiro icon from IE1).
        for f in (mod/'idioma').rglob('gmdn_c02.pac_'):
            target=stage/f.relative_to(mod);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,target)
        for l in langs:
            p=stage/'idioma'/l/'data_iz';expected=[*[f'pic2d/en/mbd_z0{i}.pac_' for i in range(1,5)],*[f'pic2d/menu/en/msup_z0{i}.pac_' for i in (6,7,8)],*[f'pic3d/en/{n}.{ext}' for n in ('cl_bonus','menu_special_comand') for ext in ('SPL','SPD')],'pic3d/en/ply_bkr01.pac_',*[f'pic3d/script/en/tt{i}.pac_' for i in (*range(70,79),85)]]
            if any(not (p/k).is_file() or not (p/k).stat().st_size for k in expected) or len(list((stage/'pk/act'/l).glob('*.lz')))!=283:raise ValueError('V13 generator incomplete for '+l)
        if not (stage/'exp_x2.pac').is_file() or not (stage/'parches.txt').is_file():raise ValueError('Missing common mechanics data')
        # Preserve the user-facing descriptions and configuration from L12.
        shutil.copy2(mod/'mod.txt',stage/'mod.txt')
        outputs={f.relative_to(stage).as_posix():digest(f.read_bytes()) for f in stage.rglob('*') if f.is_file() and f.name!='l13_generado.json'}
        atomic(stage/'l13_generado.json',json.dumps({'key':key,'files':outputs,'language':lang},indent=2).encode())
        backup=t/'previous';mod.rename(backup)
        try:stage.rename(mod)
        except BaseException:backup.rename(mod);raise
