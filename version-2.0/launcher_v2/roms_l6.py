"""IE1-NTR L6: local ROM resources, no code patching or recompilation."""
import argparse, hashlib, os, pathlib as P, struct, sys, tempfile, shutil, subprocess, json
from pathlib import Path
import mods_l10
import roms_mod_l13
SHA='d55169c0b93d26b4037379d3b81a61b5404945e5'
CODES={'en':b'YEEP','es':b'YEES','fr':b'YEEF','de':b'YEED','it':b'YEEI','jp':b'YEEJ'}
DIRS={'es':('sp','es'),'fr':('fr',),'de':('ge','de'),'it':('it',)}
HDR=struct.Struct('<8sI4s20sIQII'); RANGE=struct.Struct('<QQQ'); MAGIC=b'NTRPAK\0\0'
def cfg(path):
    if not path.is_file():return {}
    return dict((a.strip(),b.strip()) for l in path.read_text(encoding='utf-8-sig').splitlines() if '=' in l and not l.startswith(('#',';','[')) for a,b in [l.split('=',1)])
def atomic(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f: f.write(data); t=Path(f.name)
    try: os.replace(t,p)
    finally: t.unlink(missing_ok=True)
def unpack_pak(p):
    with p.open('rb') as f:
        magic,ver,code,digest,_,size,n,_=HDR.unpack(f.read(HDR.size))
        if magic!=MAGIC or ver!=1 or code!=CODES['en'] or digest.hex()!=SHA or not 0x4000<=size<=512*1024**2 or n>100000:raise ValueError('Not a supported original YEEP package')
        entries=[RANGE.unpack(f.read(RANGE.size)) for _ in range(n)]; last=0; total=p.stat().st_size
        out=bytearray(b'\xff')*size
        for start,length,pos in sorted(entries):
            if start<last or start+length>size or pos<HDR.size+n*RANGE.size or pos+length>total:raise ValueError('Invalid PAK ranges')
            f.seek(pos);out[start:start+length]=f.read(length);last=start+length
    if out[12:16]!=CODES['en']:raise ValueError('Wrong base header')
    m,fat,_=fsmap(out)
    if not any(k.startswith('data_iz/') for k in m):raise ValueError('Missing IE1 data')
    # All named/overlay data must be covered by package ranges, not synthesized padding.
    import bisect
    sorted_ranges=sorted(entries);starts=[r[0] for r in sorted_ranges]
    for s,e in fat:
        if e==s:continue
        i=bisect.bisect_right(starts,s)-1
        if i<0 or e>sorted_ranges[i][0]+sorted_ranges[i][1]:raise ValueError('Missing original file range')
    return out

def fsmap(data):
    if len(data)<512:raise ValueError('Short NDS')
    fo,fs,ao,asz=struct.unpack_from('<4I',data,0x40)
    if fs<8 or fo+fs>len(data) or asz%8 or ao+asz>len(data):raise ValueError('Invalid FNT/FAT')
    fat=[struct.unpack_from('<II',data,ao+i) for i in range(0,asz,8)]
    if any(s>e or e>len(data) for s,e in fat):raise ValueError('Invalid file span')
    result={};seen=set()
    def walk(d,prefix):
        if d in seen or len(seen)>4096:raise ValueError('Invalid FNT tree')
        seen.add(d); i=(d&4095)*8
        if i+8>fs:raise ValueError('Invalid directory')
        off,fid,_=struct.unpack_from('<IHH',data,fo+i); pos=fo+off; end=fo+fs
        while pos<end:
            n=data[pos];pos+=1
            if not n:return
            length=n&127
            if not length or pos+length+(2 if n&128 else 0)>end:raise ValueError('Invalid FNT name')
            name=bytes(data[pos:pos+length]).decode('ascii');pos+=length
            if name in ('.','..') or any(c in name for c in '/\\:\0'):raise ValueError('Unsafe file name')
            path=prefix+name
            if n&128:
                sub=struct.unpack_from('<H',data,pos)[0];pos+=2;walk(sub,path+'/')
            else:
                if fid>=len(fat) or path in result:raise ValueError('Invalid FNT file ID')
                result[path]=(fid,*fat[fid]);fid+=1
        raise ValueError('Unterminated directory')
    walk(0xf000,'');return result,fat,ao

def blob(data,row):return bytes(data[row[1]:row[2]])
def read_nds(p,lang):
    if p.stat().st_size>512*1024**2:raise ValueError('ROM too large')
    d=p.read_bytes()
    if d[12:16]!=CODES[lang]:raise ValueError('Wrong game code: expected '+CODES[lang].decode())
    if lang=='en' and hashlib.sha1(d).hexdigest()!=SHA:raise ValueError('Wrong YEEP revision (SHA-1)')
    m,_,_=fsmap(d)
    if not any(k.startswith('data_iz/') for k in m):raise ValueError('Not an IE1 data layout')
    return d,m

def pack(data,path):
    # Same runtime format; merge all required spans (header, ARM, overlays, FAT and files).
    m,fat,_=fsmap(data); h=struct.unpack_from('<16I',data,0x20)
    spans=[(0,0x4000)]+[(h[i],h[i]+h[j]) for i,j in ((0,3),(4,7),(8,9),(10,11),(12,13),(14,15)) if h[j]]+fat
    banner=struct.unpack_from('<I',data,0x68)[0]
    if banner:spans.append((banner,min(len(data),banner+0x1240)))
    merged=[]
    for s,e in sorted(spans):
        if not 0<=s<=e<=len(data):raise ValueError('Invalid package range')
        if s==e:continue
        if merged and s<=merged[-1][1]+4096:merged[-1]=(merged[-1][0],max(e,merged[-1][1]))
        else:merged.append((s,e))
    pos=(HDR.size+len(merged)*RANGE.size+4095)&~4095; rows=[]
    for s,e in merged:rows.append((s,e-s,pos));pos=(pos+e-s+4095)&~4095
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=Path(f.name)
        try:
            f.write(HDR.pack(MAGIC,1,CODES['en'],bytes.fromhex(SHA),0,len(data),len(rows),0))
            for row in rows:f.write(RANGE.pack(*row))
            for s,n,p in rows:f.seek(p);f.write(memoryview(data)[s:s+n])
            f.truncate(pos);f.flush();os.fsync(f.fileno())
        except BaseException:
            f.close();temp.unlink(missing_ok=True);raise
    try:os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)

def compose(data,patches):
    m,fat,ao=fsmap(data); protected=set()
    for off,sz in [struct.unpack_from('<II',data,x) for x in (0x50,0x58)]:
        if sz%32 or off+sz>len(data):raise ValueError('Invalid overlay table')
        protected.update(struct.unpack_from('<I',data,i+24)[0] for i in range(off,off+sz,32))
    out=bytearray(data)
    for key,val in sorted(patches.items()):
        if not key.startswith('data_iz/') or key not in m:raise ValueError('Unexpected replacement: '+key)
        fid,s,e=m[key]
        if fid in protected:raise ValueError('Executable overlay replacement refused')
        if bytes(data[s:e])==val:continue
        # Always append; avoids changing bytes shared with another file or code.
        at=(len(out)+511)&~511; end=at+len(val)
        if end>512*1024**2:raise ValueError('Composed data too large')
        out.extend(b'\xff'*(at-len(out)));out.extend(val);struct.pack_into('<II',out,ao+fid*8,at,end)
    return out

def extract_art(root,lang,data,m):
    key='data_iz/pic2d/menu/en/MMSlot.SPF_'
    if key in m:atomic(root/'arte_local'/'slot_l6'/lang/'MMSlot.SPF_',blob(data,m[key]))

def run(args):
    root=args.launcher.resolve(); d=root/'ajustes'; store=d/'roms_l6'; store.mkdir(parents=True,exist_ok=True)
    state=d/'roms_l6.cfg'; imported=store/'ie1_eur.pak'; existing=args.pak.resolve()
    def base():
        for p in (imported,existing):
            if p.is_file():
                print('Reading original PAK:',p,flush=True)
                return p,unpack_pak(p)
        raise ValueError('Import the European base ROM first')
    def ready(lang):return (store/lang/'manifest.json').is_file()
    if args.action=='import' and args.lang=='en':
        data,m=read_nds(args.source,'en');pack(data,imported);extract_art(root,'en',data,m)
    if args.action=='import' and args.lang!='en':
        p,bd=base(); bm,_,_=fsmap(bd); lang=args.lang; rd,rm=read_nds(args.source,lang)
        with tempfile.TemporaryDirectory(dir=store,prefix='.import_') as t:
            stage=Path(t)/lang;stage.mkdir(); changes={}
            if lang=='jp':
                # Original V13 generator: preserves effects, rebuilds voice banks and opening.
                tempbase=Path(t)/'base.nds';tempbase.write_bytes(bd)
                subprocess.run([sys.executable,str(root/'crear_mod_voces_jp_l6.py'),str(args.source),'--base',str(tempbase),'--mods',str(Path(t)/'mods')],check=True)
                mod=Path(t)/'mods'/'voces_jp'
                for f in (mod/'data_iz').rglob('*'):
                    if f.is_file():
                        k=f.relative_to(mod).as_posix()
                        if k in bm:changes[k]=f.read_bytes()
            else:
                for k,row in rm.items():
                    parts=k.split('/')
                    for i in range(len(parts)-2,-1,-1):
                        if parts[i] in DIRS[lang]:
                            parts[i]='en'; target='/'.join(parts)
                            if target.startswith('data_iz/') and target in bm:
                                val=blob(rd,row)
                                if val!=blob(bd,bm[target]):changes[target]=val
                            break
                if not any('/sound/en/' in k for k in changes) or not any('/sound/en/' not in k for k in changes):raise ValueError('Language does not contain expected text and voice resources')
            if not changes:raise ValueError('No compatible resources found')
            # Validate composition before publishing package.
            compose(bd,changes)
            for k,v in changes.items():atomic(stage/k,v)
            atomic(stage/'manifest.json',json.dumps({'code':CODES[lang].decode(),'files':len(changes),'sha1':hashlib.sha1(rd).hexdigest()}).encode())
            final=store/lang;old=store/(lang+'.previous')
            if old.exists():shutil.rmtree(old)
            if final.exists():final.rename(old)
            try:stage.rename(final)
            except BaseException:
                if old.exists():old.rename(final)
                raise
            if old.exists():shutil.rmtree(old)
        # IE1-NTR L23: textos del ARM9 traducidos, generados desde esta ROM si faltan
        if lang in PATCH_SHA:
            try:
                import textos_arm9
                textos_arm9.asegurar(root,bd,args.source,lang,log=lambda s:print(s,flush=True))
            except Exception as e:
                print('[textos ARM9] no se pudieron generar ('+type(e).__name__+': '+str(e)+')',flush=True)
        if lang!='jp':
            k='data_iz/pic2d/menu/en/MMSlot.SPF_'
            if k in changes:atomic(root/'arte_local'/'slot_l6'/lang/'MMSlot.SPF_',changes[k])
        else:
            # IE1-NTR L20: datos del Equipo Layton para Fichajes imposibles
            try:
                import fichajes_l20
                fichajes_l20.layton(root,rd,atomic);print('Equipo Layton: datos de la ROM japonesa guardados',flush=True)
            except Exception as e:
                print('[fichajes] no se pudieron guardar los datos del Equipo Layton ('+type(e).__name__+': '+str(e)+')',flush=True)
            mods=d/'mods';mods.mkdir(exist_ok=True); atomic(mods/'voces_jp'/'mod.txt',b"nombre=Voces japonesas\nnombre_en=Japanese voices\ndescripcion=Voces originales japonesas. Requiere la ROM japonesa; al importarla, tambi\xc3\xa9n se a\xc3\xb1ade el Equipo Layton a Fichajes imposibles.\ndescripcion_en=Original Japanese voices. Requires the Japanese ROM; importing it also adds the Layton Team to Impossible signings.\ndesbloqueo=Importa la ROM japonesa desde Cargar ROM.\ndesbloqueo_en=Import the Japanese ROM from Load ROM.\nnombre_fr=Voix japonaises\ndescripcion_fr=Voix japonaises originales. N\xc3\xa9cessite la ROM japonaise ; l'importer ajoute aussi l'\xc3\xa9quipe Layton \xc3\xa0 Recrues impossibles.\ndesbloqueo_fr=Importe la ROM japonaise depuis Charger ROM.\nnombre_de=Japanische Stimmen\ndescripcion_de=Originale japanische Stimmen. Ben\xc3\xb6tigt die japanische ROM; beim Importieren kommt auch das Team Layton zu Unm\xc3\xb6gliche Transfers hinzu.\ndesbloqueo_de=Importiere die japanische ROM \xc3\xbcber ROM laden.\nnombre_it=Voci giapponesi\ndescripcion_it=Voci giapponesi originali. Richiede la ROM giapponese; importandola si aggiunge anche la squadra Layton a Ingaggi impossibili.\ndesbloqueo_it=Importa la ROM giapponese da Carica ROM.\n")
    if args.action=='prepare':
        print('Preparing language and mod selection',flush=True)
        p,bd=base(); m,_,_=fsmap(bd); sel=cfg(d/'idiomas_l6.cfg'); text=sel.get('textos','en'); voice=sel.get('voces','en')
        for lang in (text,voice):
            if lang not in ('en','es','fr','de','it') or (lang!='en' and not ready(lang)):raise ValueError('Selected language not imported')
        patches={}
        for lang,sonido in ((text,False),(voice,True)):
            if lang=='en':continue
            for f in (store/lang/'data_iz').rglob('*'):
                if f.is_file():
                    k=f.relative_to(store/lang).as_posix()
                    if ('/sound/en/' in k)==sonido:patches[k]=f.read_bytes()
        selected,locked,ram=mods_l10.active(root,ready('jp'),text)
        print('Active mods:',selected,'Locked:',locked,flush=True)
        if 'mecanicas_ie2' in selected:
            print('Generating IE2 resources',flush=True);roms_mod_l13.generate(root,bd,text)
        # IE1-NTR L25: guiones de mods repartidos como cambios (sin datos del juego): se rehacen con tus ROM
        try:
            import guiones_paquete_l25
            guiones_paquete_l25.materializar(root,bd,fsmap,blob,log=lambda s:print(s,flush=True))
        except Exception as e:
            print('[guiones] no se pudieron rehacer ('+type(e).__name__+': '+str(e)+')',flush=True)
        # IE1-NTR L20: Fichajes imposibles y Gerentes se generan aqui (Equipo Layton si esta la japonesa)
        try:
            import fichajes_l20
            fichajes_l20.generar(root,bd,selected,log=lambda s:print(s,flush=True))
        except Exception as e:
            print('[fichajes] no se pudieron generar ('+type(e).__name__+': '+str(e)+'); se usan como estaban',flush=True)
        jp='voces_jp' in selected
        if jp:
            for f in (store/'jp'/'data_iz').rglob('*'):
                if f.is_file():patches[f.relative_to(store/'jp').as_posix()]=f.read_bytes()
        print("Composing mod data",flush=True)
        _patches_l19=dict(patches)
        # IE1-NTR L18: mods independientes (mezcla al vuelo de lo que comparten los mods)
        import mezcla_l18
        patches,modreport=mezcla_l18.compose_mods(root,bd,patches,selected,text,compose,fsmap,mods_l10,blob,log=lambda s:print(s,flush=True))
        # IE1-NTR L21: external data-only mods, after the unchanged L18 composer.
        import mods_l21
        patches, external = mods_l21.apply(root, selected, text, lambda k: blob(bd,m[k]) if k in m else None, patches, log=lambda s:print(s,flush=True))
        if external: modreport['externos_l21'] = external
        _image_l21 = compose(bd, patches) if external and patches else None  # validate before save cleanup
        # IE1-NTR L19: quitar de la partida lo que pusieron los mods desactivados
        import limpieza_l19
        profile=mods_l21.save_profile(root,selected,text,voice,patches,external,lambda rel:_patches_l19[rel] if rel in _patches_l19 else (blob(bd,m[rel]) if rel in m else None),log=lambda s:print(s,flush=True))
        if not profile:
            limpieza_l19.preparar(str(root),selected,text,lambda rel:_patches_l19[rel] if rel in _patches_l19 else (blob(bd,m[rel]) if rel in m else None),lambda rel:blob(bd,m[rel]) if rel in m else None,log=lambda s:print(s,flush=True))
        out=store/'ie1_eur_idiomas.pak'
        if patches:
            print('Writing composed PAK',flush=True);pack(_image_l21 if _image_l21 is not None else compose(bd,patches),out);active='composed'
        else:active='imported' if p==imported else 'existing'
        atomic(root/'resultado_L10_mods.json',json.dumps({'activos':selected,'bloqueados_omitidos':locked,'ram':ram,'dll':'V13 L12 experimental','codigo_experimental':[m for m in selected if m in ('gerentes', 'colores_afinidad', 'mecanicas_ie2', 'ojeo_instantaneo', 'filtros_supertecnicas', 'valor_escenas', 'viaje_rapido', 'descargas_locales')],'datos':modreport,'textos':text,'voces':voice,'paquete':active},ensure_ascii=False,indent=2).encode())
        atomic(d/'mods_l11_activos.cfg',(''.join(m+'\n' for m in selected if m!='voces_jp' and not mods_l21.ID.fullmatch(m))).encode('ascii'))
        atomic(d/'roms_l6_launch.cfg',('active='+active+'\ntextos='+text+'\nmods_ram_l10=0\nprofile='+profile+'\naviso='+getattr(mods_l21,'AVISO_L22','').replace('\\n',' ')+'\n').encode())
    try:
        # prepare already validated its base; avoid a second full PAK allocation.
        if args.action!='prepare':p,bd=base()
        bm,_,_=fsmap(bd);extract_art(root,'en',bd,bm);ok=True
    except (ValueError,OSError,struct.error):ok=False
    atomic(state,('base='+str(int(ok))+'\n'+''.join(k+'='+str(int(ok and ready(k)))+'\n' for k in ('es','fr','de','it','jp'))).encode())
    roms_mod_l13.status(root)
    if not ok and args.action!='init':raise ValueError('No validated base')


# IE1-NTR L7: compare with the actual V13 packages and prepare guarded static data writes.
PATCH_SHA = {'es': '61b71bc5961dc6e3907836dbf283fce1530ba1c78325f1af9d5cd4e5e548285e', 'fr': '2d20f2f4ca167d3f87b6471b26775fdc1057e0512082416be190991c7bc3270f', 'de': '44035e51b68813576ec020f97eb83662107be8b6841c8be375390da45276fd29', 'it': '7d007aa3503b0f32f584062e701640d84bede8f2c2d09bc203eadcdb40f3eca0'}
START, END = 0x020affb0, 0x020b4944

def parse_ie1t(raw):
    if raw[:4]!=b'IE1T':raise ValueError('Invalid V13 IE1T signature')
    pos=4; groups=[]
    for _ in range(2):
        n=struct.unpack_from('<I',raw,pos)[0];pos+=4
        if not 0<n<=4096:raise ValueError('Invalid IE1T count')
        rows=[]
        for i in range(n):
            a,k=struct.unpack_from('<II',raw,pos);pos+=8
            if not START<=a<END or not 0<k<=END-a or pos+k>len(raw):raise ValueError('IE1T outside static data')
            rows.append((a,raw[pos:pos+k]));pos+=k
        groups.append(rows)
    if pos!=len(raw):raise ValueError('Trailing IE1T bytes')
    return groups

def guarded_patch(raw,arm,base=0x02000000):
    verify,writes=parse_ie1t(raw)
    for a,b in verify:
        if arm[a-base:a-base+len(b)]!=b:raise ValueError('YEEP original string mismatch at %08x'%a)
    changes={};overlap=0
    for a,b in writes:
        for i,v in enumerate(b):
            if a+i in changes and changes[a+i]!=v:overlap+=1 # preserve V13 sequential last-write semantics
            changes[a+i]=v
    groups=[]
    for a,v in sorted(changes.items()):
        if not groups or a!=groups[-1][0]+len(groups[-1][1]):groups.append((a,bytearray()))
        groups[-1][1].append(v)
    out=bytearray(b'I7TD'+struct.pack('<I',len(groups)))
    for a,b in groups:
        old=arm[a-base:a-base+len(b)]
        if len(old)!=len(b):raise ValueError('Patch outside decompressed ARM9')
        out+=struct.pack('<II',a,len(b))+old+b
    return out,{'verificaciones':len(verify),'escrituras_V13':len(writes),'intervalos':len(groups),'bytes':len(changes),'bytes_solapados_V13':overlap}

def preparar_l7(args):
    root=args.launcher.resolve(); d=root/'ajustes'; store=d/'roms_l6'; sel=cfg(d/'idiomas_l6.cfg'); text=sel.get('textos','en'); voice=sel.get('voces','en')
    if text not in ('en',*PATCH_SHA) or voice not in ('en',*PATCH_SHA):raise ValueError('Invalid language selection')
    if text==voice=='en':
        atomic(root/'resultado_L7_idiomas.json',json.dumps({'textos':'en','voces':'en','ARM9':'original'},indent=2).encode());return
    p=store/'ie1_eur.pak';p=p if p.is_file() else args.pak.resolve(); bd=unpack_pak(p); bm,_,_=fsmap(bd)
    inventory=json.loads((root/'inventario_v13_l7.json').read_text(encoding='utf-8'))
    locations=json.loads((root/'fuentes_v13_l7.json').read_text(encoding='utf-8'))
    report={'textos':text,'voces':voice,'base':str(p),'recursos':{},'ARM9':'original'}
    for lang in sorted(set((text,voice))-{'en'}):
        if not (store/lang/'manifest.json').is_file():raise ValueError('Import the selected ROM first: '+lang)
        result={'iguales_V13':0,'iguales_base':0,'recuperados':[],'diferentes_V13':[],'faltantes':[],'sin_equivalente':[]}
        for key,h in inventory[lang].items():
            if key not in bm:result['sin_equivalente'].append(key);continue
            target=store/lang/key
            if target.is_file():
                if hashlib.sha256(target.read_bytes()).hexdigest()==h:result['iguales_V13']+=1
                else:result['diferentes_V13'].append(key)
                continue
            if hashlib.sha256(blob(bd,bm[key])).hexdigest()==h:result['iguales_base']+=1;continue
            # Only recover the exact V13 file already present locally, after the ROM has been imported.
            source=next((Path(x)/lang/key for x in locations if (Path(x)/lang/key).is_file()),None)
            if source is not None:
                data=source.read_bytes()
                if hashlib.sha256(data).hexdigest()==h:atomic(target,data);result['recuperados'].append(key);continue
            result['faltantes'].append(key)
        report['recursos'][lang]=result
        if lang==text:
            key='data_iz/pic2d/menu/en/MMSlot.SPF_'; art=store/lang/key
            if art.is_file():atomic(root/'arte_local'/'slot_l6'/lang/'MMSlot.SPF_',art.read_bytes())
    if text!='en':
        src=root/'ajustes'/'arm9_l7'/text/'arm9_textos.bin'
        if not src.is_file():raise ValueError('Missing ARM9 text patch: '+text+'. Import that language ROM again from Load ROM to generate it.')
        raw=src.read_bytes()
        # IE1-NTR L23: vale el del V13 o el generado en este PC (guarded_patch comprueba los textos ingleses)
        try:
            import textos_arm9; _gen=textos_arm9.huella_generada(root,text)
        except Exception:_gen=None
        if hashlib.sha256(raw).hexdigest() not in (PATCH_SHA[text],_gen):raise ValueError('ARM9 text patch SHA-256 mismatch')
        # Use NTR's own BLZ reader, not the packed ROM bytes as RAM.
        sys.path.insert(0,str(root.parent/'tools'))
        from ntr.rom import Rom
        rom=Rom(bd); arm=rom.arm9_decompressed()
        if rom.header.arm9_ram!=0x02000000 or not END<=rom.module_params().autoload_start:raise ValueError('Unexpected ARM9 static layout')
        patch,info=guarded_patch(raw,arm)
        atomic(root/'ajustes'/'arm9_l7'/'activo.bin',patch);report['ARM9']=info
    atomic(root/'resultado_L7_idiomas.json',json.dumps(report,ensure_ascii=False,indent=2).encode('utf-8'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['init','import','prepare','import-ie2','build']);p.add_argument('--launcher',type=Path,required=True);p.add_argument('--pak',type=Path,required=True);p.add_argument('--lang',choices=CODES,default='en');p.add_argument('--source',type=Path);a=p.parse_args()
    try:
        if a.action=='build':
            # IE1-NTR L24: compila el juego en este PC si hay SDK y falta el exe o el SDK es nuevo
            import juego_l24
            _r=a.launcher.resolve()
            if not juego_l24.listo(_r):
                _p=_r/'ajustes'/'roms_l6'/'ie1_eur.pak';_p=_p if _p.is_file() else a.pak.resolve()
                juego_l24.asegurar(_r,bytes(unpack_pak(_p)),log=lambda s:print(s,flush=True))
        elif a.action=='import-ie2':roms_mod_l13.import_rom(a.launcher.resolve(),a.pak.resolve(),a.lang,a.source)
        else:
            if a.action=='prepare':
                print('Checking ARM9 and language resources',flush=True);preparar_l7(a)
            run(a)
        print("Preparation completed:",a.action,flush=True)
    except Exception as e:print('ERROR:',e,file=sys.stderr);sys.exit(1)
