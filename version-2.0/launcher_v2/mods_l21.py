"""L21: external data-only mods; run after the unchanged legacy composer."""
import hashlib
import json
import re
import struct
import stat
import os
import tempfile
import shutil
from pathlib import Path

ID = re.compile(r'ext_[a-z0-9_]{1,48}\Z')
PART = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]*\Z')
SHA = re.compile(r'[a-f0-9]{64}\Z')
LANGS = {'en', 'es', 'fr', 'de', 'it'}
MAX = 64 * 1024**2
# Exact logical tables. No code, overlays, arbitrary RAM, or direct file-ID changes.
TABLES = {'data_iz/logic/en/'+x+'.dat' for x in ('unitbase','usearch','games','command','lvup_command','unitstat','clubinfo','schinfo','uschool','unitno','ClearCondition','fieldinf','gamerule','gmapbase','item','JinmyakuData','livetalk','movie_view','ShopName','teamtitle')} | {'data_iz/logic/ScoutData.dat','data_iz/logic/HeadhuntData.dat','data_iz/logic/lvup_command.dat','data_iz/logic/wearset.dat','data_iz/script/dgnmatch.dat'} | {'data_iz/logic/en/'+x+'.STR' for x in ('unitbase','command','clubinfo','schinfo','uschool','team','usearch','games','item','rpgtitle')}
PREFIXES = ('data_iz/face2d/', 'data_iz/spr/', 'data_iz/model/', 'data_iz/pic2d/', 'data_iz/pic3d/', 'data_iz/script/', 'data_iz/efc/', 'data_iz/effect/', 'data_iz/eff/', 'data_iz/effect3d/', 'data_iz/sound/', 'data_iz/map/', 'data_iz/map2d/', 'data_iz/obj2d/', 'data_iz/movie/')

def sha(b): return hashlib.sha256(b).hexdigest()
def require(ok, msg):
    if not ok: raise ValueError('[L21] '+msg)

def safe_path(p):
    require(isinstance(p,str) and len(p)<=240 and all(PART.fullmatch(x) and not x.endswith('.') and x.split('.')[0].upper() not in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))} for x in p.split('/')), 'Ruta invalida: '+str(p))
    return p

def regular(p):
    st=p.lstat()
    require(not p.is_symlink() and not getattr(st,'st_file_attributes',0)&0x400 and stat.S_ISREG(st.st_mode), 'Archivo no regular: '+str(p))
    require(st.st_size<=MAX, 'Archivo demasiado grande: '+str(p))
    return p.read_bytes()

def directory(p):
    st=p.lstat()
    require(not p.is_symlink() and not getattr(st,'st_file_attributes',0)&0x400 and stat.S_ISDIR(st.st_mode), 'Directorio inseguro: '+str(p))

def unique(pairs):
    d={}
    for k,v in pairs:
        require(k not in d,'Clave JSON repetida: '+k); d[k]=v
    return d

def manifest(moddir, name):
    require(bool(ID.fullmatch(name)), 'ID invalida: '+name)
    directory(moddir); p=moddir/name; directory(p)
    require(p.resolve().parent==moddir.resolve(),'Ruta de mod insegura')
    mf=next((f for f in ('manifest.json','mod.json') if (p/f).exists()),None)
    if mf is None and (p/'mod.ini').exists():
        import mods_ini  # NTR format (mod.ini + files/), adapted to the same operations
        return mods_ini.manifest(p,name)
    require(mf is not None,'Falta manifest.json, mod.json o mod.ini: '+name)
    raw=regular(p/mf); require(len(raw)<=1024**2,'Manifest demasiado grande')
    d=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique)
    require(isinstance(d,dict) and {'version','id','type','languages','operations'} <= set(d) <= {'version','id','type','languages','operations','requires','conflicts','load_after','name','author','description','mod_version','license','game'} and type(d['version']) is int and d['version'] in (1,2,3) and d['id']==name and d['type']=='data','Manifest incompatible: '+name)
    require(d.get('game','IE1_EUR')=='IE1_EUR','Mod para otro juego: '+name)
    for field in ('requires','conflicts','load_after'):
        v=d.get(field,[])
        require(isinstance(v,list) and all(isinstance(x,str) and re.fullmatch(r'[a-z0-9_]{1,52}',x) and x!=name for x in v) and len(set(v))==len(v),'Dependencias invalidas: '+name)
    require(not set(d.get('requires',[])) & set(d.get('conflicts',[])),'Dependencia contradictoria')
    langs=d['languages']; ops=d['operations']
    require(isinstance(langs,list) and bool(langs) and all(isinstance(x,str) and x in LANGS for x in langs) and len(set(langs))==len(langs),'Idiomas invalidos')
    require(isinstance(ops,list) and 0<len(ops)<=10000,'Operaciones invalidas')
    if (p/'mod.txt').exists(): require(b'\x00' not in regular(p/'mod.txt'),'mod.txt invalido')
    # Reject arbitrary payload files, reparse points and code, even if unused.
    for q in p.iterdir():
        if q.name=='payload': directory(q)
        else:
            require(q.name in {'manifest.json','mod.json','mod.txt','imagen.bmp','README.txt','README.md'},'Archivo no permitido: '+str(q)); regular(q)
    if (p/'payload').exists():
        for q in (p/'payload').rglob('*'):
            if q.is_dir(): directory(q)
            else:
                require(q.suffix=='.bin','Solo payload .bin: '+str(q)); regular(q)
    for op in ops: validate(op,langs)
    return d

def hexbytes(s):
    require(isinstance(s,str) and bool(s) and len(s)%2==0 and bool(re.fullmatch('[0-9a-fA-F]+',s)), 'Hexadecimal invalido')
    return bytes.fromhex(s)

def validate(op,langs):
    require(isinstance(op,dict),'Operacion invalida')
    kind=op.get('op'); keys={'op','path','lang'}
    extra={'banco_sonido':{'name','payload','sha256'},'extend':{'before_len','payload','sha256'},'bytes':{'offset','before','after'},'piece':{'id','before_sha256','payload','sha256'},'file':{'before_sha256','payload','sha256'}}
    require(isinstance(kind,str) and kind in extra and set(op)-{'when'}==keys|extra[kind],'Campos de operacion invalidos')
    w=op.get('when',{'mod':'x','active':True}); require(isinstance(w,dict) and set(w)=={'mod','active'} and isinstance(w['mod'],str) and type(w['active']) is bool,'Condicion invalida')
    require(op['lang']=='all' or op['lang'] in langs,'Idioma de operacion invalido')
    path=safe_path(op['path'])
    if kind=='bytes':
        require(path in TABLES,'Tabla no autorizada: '+path)
        a,b=hexbytes(op['before']),hexbytes(op['after'])
        require(type(op['offset']) is int and op['offset']>=0 and len(a)==len(b) and a!=b,'Parche de bytes invalido')
    elif kind=='banco_sonido':
        require(path=='data_iz/sound/en/sound' and isinstance(op['name'],str) and bool(re.fullmatch(r'[A-Za-z0-9_]{1,19}[.]S(ED|WD)',op['name'])),'Banco de sonido invalido')
        require(isinstance(op['sha256'],str) and bool(SHA.fullmatch(op['sha256'])),'Hash payload invalido'); f=safe_path(op['payload']); require(f.startswith('payload/') and f.endswith('.bin'),'Payload invalido')
    elif kind=='extend':
        require(path in TABLES and type(op['before_len']) is int and op['before_len']>0,'Ampliacion solo de tablas autorizadas: '+path)
        require(isinstance(op['sha256'],str) and bool(SHA.fullmatch(op['sha256'])),'Hash payload invalido'); f=safe_path(op['payload']); require(f.startswith('payload/') and f.endswith('.bin'),'Payload invalido')
    else:
        require((path.startswith(PREFIXES) or path=='data_iz/logic/en/team') and not path.lower().endswith(('.pkh','.pkb','.exe','.dll','.nds','.pak','.py','.arm','.elf')),'Recurso no autorizado: '+path)
        if kind=='piece': require(type(op['id']) is int and 0<=op['id']<0xffffffff,'ID de pieza invalida')
        else: require(op['before_sha256'] is not None and path not in TABLES,'No se permite crear archivos NitroFS nuevos ni sustituir tablas completas')
        require(op['before_sha256'] is None or isinstance(op['before_sha256'],str) and SHA.fullmatch(op['before_sha256']),'Hash anterior invalido')
        require(isinstance(op['sha256'],str) and SHA.fullmatch(op['sha256']),'Hash payload invalido')
        f=safe_path(op['payload']); require(f.startswith('payload/') and f.endswith('.bin'),'Payload invalido')

def selected_external(root, selected, lang):
    result=[]
    for name in selected:
        if not ID.fullmatch(name): continue
        d=manifest(root/'ajustes'/'mods',name)
        require(lang in d['languages'],name+' no admite el idioma '+lang)
        require(any(x['lang'] in ('all',lang) for x in d['operations']),name+' sin operaciones para '+lang)
        result.append((name,d))
    # Dependencies are ordered explicitly, independently of selection order.
    byname=dict(result); active=set(selected); done=set(); ordered=[]; visiting=set()
    def visit(name):
        if name in done:return
        require(name not in visiting,'Dependencia circular: '+name)
        visiting.add(name); d=byname[name]
        require(set(d.get('requires',[]))<=active,'Dependencia ausente: '+name+' necesita activar en la pestana Mods: '+', '.join(sorted(set(d.get('requires',[]))-active)))
        require(not set(d.get('conflicts',[])) & active,'Mods incompatibles: '+name)
        for req in d.get('requires',[])+d.get('load_after',[]):
            if req in byname:visit(req)
        visiting.remove(name);done.add(name);ordered.append((name,d))
    for name,_ in result:visit(name)
    return ordered

def pack_read(h,b):
    require(len(h)>=48 and h[:16]==b'PackNum 20080626','Cabecera PackNum invalida')
    size,kind,_,n,align,fixed=struct.unpack_from('<4H2I',h,16)
    require(kind in (0,1,2,3) and size==len(h) and n>0,'Indice PackNum invalido')
    width=(12,8,8,4)[kind]; end=48+width*n
    require(end<=len(h) and (h[end:end+4]==b'\xff'*4 or end==len(h)),'Cierre PackNum no reconocido')
    require(0<align<=4096 and (kind==0 or fixed>0),'Alineacion o tamano fijo invalido')
    entries={}; last=-1
    for i in range(n):
        pos=48+width*i; k=struct.unpack_from('<I',h,pos)[0]
        o=struct.unpack_from('<I',h,pos+4)[0] if kind in (0,1) else i*fixed
        sz=struct.unpack_from('<I',h,pos+width-4)[0] if kind in (0,2) else fixed
        require(last<k<0xffffffff and o+sz<=len(b) and (kind!=2 or sz<=fixed),'Entrada PackNum invalida')
        entries[k]=(o,sz); last=k
    if kind in (2,3): require(len(b)>=n*fixed,'Banco fijo truncado')
    return entries,end

def pack_write(h,b,entries,end,changes):
    kind=struct.unpack_from('<H',h,18)[0]; align,fixed=struct.unpack_from('<II',h,24)
    out=bytearray(b) if kind in (0,1) else bytearray(); rows=dict(entries); ids=sorted(set(entries)|set(changes)); maxsize=fixed
    require(len(ids)<=65535,'Demasiadas piezas')
    for k,v in sorted(changes.items()):
        require((kind not in (1,3) or len(v)==fixed) and (kind!=2 or len(v)<=fixed),'Pieza incompatible con tamano fijo')
        if kind in (0,1):
            out.extend(b'\0'*(-len(out)%align)); rows[k]=(len(out),len(v)); out.extend(v)
            if kind==0: maxsize=max(maxsize,len(v))
    head=bytearray(h[:48])
    for k in ids:
        head.extend(struct.pack('<I',k))
        if kind in (0,1):
            o,sz=rows[k]; head.extend(struct.pack('<I',o))
        else:
            if k in changes:
                v=changes[k]; sz=len(v); out.extend(v.ljust(fixed,b'\xff' if kind==2 else b'\0'))
            else:
                o,sz=entries[k]; out.extend(b[o:o+fixed])
        if kind in (0,2): head.extend(struct.pack('<I',sz))
    if kind in (2,3): out.extend(b[len(entries)*fixed:])
    head.extend(h[end:]); require(len(head)<=65535 and len(out)<=MAX,'Paquete demasiado grande')
    struct.pack_into('<H',head,16,len(head)); struct.pack_into('<H',head,22,len(ids)); struct.pack_into('<I',head,28,maxsize)
    checked,_=pack_read(head,out)
    for k in ids:
        o,sz=checked[k]; old=changes.get(k)
        if old is None:
            oo,ss=entries[k]; old=b[oo:oo+ss]
        require(out[o:o+sz]==old,'Verificacion de pieza fallida')
    return bytes(head),bytes(out)

def sound_write(h,b,adds):
    # IE1-NTR Mecanicas IE3: sound.ph = 32 B por banco (nombre[24], desplazamiento, tamano), ordenado por nombre; sound.pb = datos
    require(len(h)>0 and len(h)%32==0,'Indice de sonido invalido')
    rows=[]
    for i in range(0,len(h),32):
        n=bytes(h[i:i+24]).split(b'\0')[0]; o,s=struct.unpack_from('<II',h,i+24)
        require(bool(n) and o+s<=len(b),'Entrada de sonido invalida'); rows.append([n,o,s])
    require(len({r[0] for r in rows})==len(rows),'Bancos de sonido repetidos')
    out=bytearray(b); orig={r[0]:bytes(b[r[1]:r[1]+r[2]]) for r in rows}
    for name,v in sorted(adds.items()):
        k=name.encode('ascii'); r=next((x for x in rows if x[0]==k),None)
        if r is not None:
            if bytes(out[r[1]:r[1]+r[2]])==v: continue
            at,quita=r[1],r[2]; r[2]=len(v)
        else:
            j=next((j for j,x in enumerate(rows) if x[0]>k),len(rows)); at=rows[j-1][1]+rows[j-1][2] if j else 0; quita=0
            r=[k,at,len(v)]; rows.insert(j,r)
        out[at:at+quita]=v; d=len(v)-quita
        for x in rows:
            if x is not r and x[1]>=at+quita: x[1]+=d
    require(len(rows)*32<=65535*32 and len(out)<=MAX,'Banco de sonido demasiado grande')
    head=b''.join(n.ljust(24,b'\0')+struct.pack('<II',o,s) for n,o,s in rows)
    for n,o,s in rows:
        want=adds.get(n.decode('ascii')); require(bytes(out[o:o+s])==(want if want is not None else orig[n]),'Verificacion de sonido fallida')
    return head,bytes(out)

def apply(root, selected, lang, original, patches, log=print):
    mods=selected_external(root,selected,lang)
    if not mods: return patches,{}
    result=dict(patches); tables={}; packs={}; files={}; sounds={}; report=[]
    def get(path):
        data=result[path] if path in result else original(path)
        require(data is not None,'Recurso inexistente: '+path)
        return bytes(data)
    def payload(p,op,name):
        if '_data' in op: return op['_data']
        q=p/op['payload']; require(q.resolve().is_relative_to(p.resolve()),'Payload fuera del mod')
        for parent in q.parents:
            if parent==p:break
            directory(parent)
        v=regular(q);require(bool(v) and sha(v)==op['sha256'],name+' payload alterado')
        return v
    for name,d in mods:
        p=root/'ajustes'/'mods'/name
        ops=d['operations']
        if d.get('_ini'):
            import mods_ini; ops=mods_ini.expand(p,d,name,original)
        for op in ops:
            if op['lang'] not in ('all',lang): continue
            if 'when' in op and op['when']['mod'].startswith('todos:') and not all((m[1:] not in selected) if m[:1]=='!' else (m in selected) for m in op['when']['mod'][6:].split(',')): continue
            if 'when' in op and (op['when']['mod'] in selected)!=op['when']['active']: continue
            path=op['path']; kind=op['op']
            if kind=='bytes':
                if path not in tables: tables[path]=bytearray(get(path))
                t=tables[path]; at=op['offset']; old=hexbytes(op['before']); new=hexbytes(op['after']); end=at+len(old)
                require(end<=len(t),name+' fuera de tabla '+path)
                cur=bytes(t[at:end]); require(all(c==a or c==b for c,a,b in zip(cur,old,new)),name+' conflicto de bytes '+path+' @'+hex(at))
                t[at:end]=new; desc=path+' @'+hex(at)
            elif kind=='extend':
                if path not in tables: tables[path]=bytearray(get(path))
                t=tables[path]; v=payload(p,op,name); n=op['before_len']
                require((len(t)>=n and bytes(t[n:n+len(v)])==v) or len(t)==n,name+' conflicto de ampliacion '+path)
                if len(t)==n: t.extend(v)
                desc=path+' +'+str(len(v))
            elif kind=='banco_sonido':
                v=payload(p,op,name); sounds.setdefault(path,{})[op['name']]=v; desc=path+' '+op['name']
            elif kind=='file':
                require(path not in tables,'Recurso duplicado incompatible')
                cur=files[path] if path in files else get(path); v=payload(p,op,name)
                require(sha(cur)==op['before_sha256'] or cur==v or op['before_sha256']=='f'*64,name+' conflicto de archivo '+path)
                files[path]=v;desc=path
            else:
                if path not in packs:
                    h,b=get(path+'.pkh'),get(path+'.pkb'); e,end=pack_read(h,b); packs[path]=(h,b,e,end,{})
                h,b,e,end,changes=packs[path]; k=op['id']
                v=payload(p,op,name)
                cur=changes[k] if k in changes else b[e[k][0]:sum(e[k])] if k in e else None
                require((sha(cur) if cur is not None else None)==op['before_sha256'] or cur==v,name+' conflicto de pieza '+path+' #'+str(k))
                if cur!=v: changes[k]=v
                desc=path+' #'+str(k)
            report.append({'mod':name,'operation':kind,'target':desc})
    result.update(files)
    for path,t in tables.items(): result[path]=bytes(t)
    for path,adds in sounds.items(): result[path+'.ph'],result[path+'.pb']=sound_write(get(path+'.ph'),get(path+'.pb'),adds)
    for path,(h,b,e,end,changes) in packs.items():
        if changes: result[path+'.pkh'],result[path+'.pkb']=pack_write(h,b,e,end,changes)
    log('[L21] '+str(len(report))+' operaciones externas verificadas')
    return result,{'version':2,'operations':report,'order':[n for n,_ in mods]}


AVISO_L22 = ''
TEXTOS_L22 = {
    'es': 'Los mods modifican datos del juego. Antes de jugar, haz una copia de tu partida (se ha guardado una automatica en saves/respaldo_antes_de_mods). Si luego quitas un mod que anadio personajes, tu partida podria quedar con datos de ese mod.',
    'en': 'Mods change game data. Before playing, make a copy of your save (an automatic one was stored in saves/respaldo_antes_de_mods). If you later remove a mod that added characters, your save may keep data from that mod.',
    'fr': 'Les mods modifient les donnees du jeu. Avant de jouer, faites une copie de votre sauvegarde (une copie automatique a ete placee dans saves/respaldo_antes_de_mods). Si vous retirez ensuite un mod qui a ajoute des personnages, votre sauvegarde pourrait garder des donnees de ce mod.',
    'de': 'Mods veraendern Spieldaten. Erstelle vor dem Spielen eine Kopie deines Spielstands (eine automatische liegt in saves/respaldo_antes_de_mods). Entfernst du spaeter einen Mod, der Figuren hinzufuegte, kann dein Spielstand Daten dieses Mods behalten.',
    'it': 'Le mod modificano i dati del gioco. Prima di giocare, fai una copia del tuo salvataggio (ne e stata salvata una automatica in saves/respaldo_antes_de_mods). Se poi rimuovi una mod che ha aggiunto personaggi, il salvataggio potrebbe contenere dati di quella mod.',
}


def respaldar_y_avisar_l22(root, selected, lang, log):
    """Copia de seguridad la primera vez que se activa una combinacion de mods externos. Nunca sobrescribe y nunca para el arranque."""
    import time
    import limpieza_l19 as clean
    try:
        saves = Path(clean.carpeta_partidas(str(root))); dest = saves / 'respaldo_antes_de_mods'
        clave = ','.join(sorted(m for m in selected if ID.fullmatch(m)))
        dest.mkdir(parents=True, exist_ok=True); marca = dest / 'combinaciones_vistas.txt'
        vistas = set(marca.read_text(encoding='utf-8').splitlines()) if marca.is_file() else set()
        if clave in vistas: return ''
        previos = {sha(p.read_bytes()) for p in dest.glob('*.sav')}; n = 0
        for src in sorted(saves.glob('*.sav')):
            datos = src.read_bytes()
            if sha(datos) in previos: continue
            nombre = src.stem + '_' + time.strftime('%Y%m%d_%H%M%S'); k = 0; destino = dest / (nombre + '.sav')
            while destino.exists(): k += 1; destino = dest / ('%s_%d.sav' % (nombre, k))
            destino.write_bytes(datos); n += 1; log('[Mods] Copia de seguridad de la partida: ' + str(destino))
        with open(marca, 'a', encoding='utf-8') as f: f.write(clave + '\n')
        return TEXTOS_L22.get(lang, TEXTOS_L22['en'])
    except Exception as e:
        log('[Mods] No se pudo hacer la copia de seguridad automatica (%s): haz una copia de la partida a mano.' % e)
        return TEXTOS_L22.get(lang, TEXTOS_L22['en'])


def save_profile(root, selected, lang, voice, patches, report, original, log=print):
    """Modo 'principal' (por defecto): partida normal + copia de seguridad + aviso. Modo 'aislada': la logica anterior."""
    global AVISO_L22
    AVISO_L22 = ''
    if not report: return ''
    modo = 'principal'
    cfg = Path(root) / 'ajustes' / 'mods' / 'partida_mods.cfg'
    try:
        for l in cfg.read_text(encoding='utf-8-sig').splitlines():
            if l.strip().startswith('modo=') and l.split('=', 1)[1].strip() == 'aislada': modo = 'aislada'
    except OSError: pass
    if modo == 'aislada': return save_profile_aislada(root, selected, lang, voice, patches, report, original, log)
    AVISO_L22 = respaldar_y_avisar_l22(root, selected, lang, log)
    log('[Mods] Los mods usan tu partida principal (modo principal).')
    return ''


def save_profile_aislada(root, selected, lang, voice, patches, report, original, log=print):
    """Separate persistent saves AND savestates for each exact external configuration."""
    import limpieza_l19 as clean
    if not report:return ''
    identity={'version':2,'selected':selected,'lang':lang,'voice':voice,'patches':{k:sha(v) for k,v in sorted(patches.items())}}
    raw=json.dumps(identity,sort_keys=True,separators=(',',':')).encode(); key=sha(raw)
    saves=Path(clean.carpeta_partidas(str(root))).resolve()
    profiles=saves/'mods_universales';profiles.mkdir(parents=True,exist_ok=True);directory(profiles)
    final=profiles/key
    if final.exists():
        directory(final);require(regular(final/'profile.json')==raw,'Perfil de partida no coincide')
    else:
        with tempfile.TemporaryDirectory(dir=profiles,prefix='.perfil_') as tmp:
            stage=Path(tmp)/'profile';stage.mkdir();(stage/'profile.json').write_bytes(raw)
            # Start a new independent game if the original save is unavailable. Otherwise seed a copy only.
            src=saves/'ie1_eur.sav'
            if src.exists():
                data=regular(src);require(not clean.comprobar(data),'Partida original incompatible; no se crea perfil')
                # Only remove known legacy contributions from the COPY, never from the base save.
                (stage/'ie1_eur.sav').write_bytes(data)
                aportes=clean.apuntar_aportes(str(root),[lang],lambda l,k:original(k) if l==lang else None,log)
                clean.limpiar(str(stage),selected,aportes,original(clean.UNITBASE),log)
                require(not clean.comprobar((stage/'ie1_eur.sav').read_bytes()),'Copia inicial invalida')
            stage.rename(final)
    if (final/'ie1_eur.sav').exists():require(not clean.comprobar(regular(final/'ie1_eur.sav')),'Perfil SAV incompatible')
    log('[Universal] Partida aislada: '+str(final))
    return key
