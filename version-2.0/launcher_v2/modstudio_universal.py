#!/usr/bin/env python3
"""Authoring CLI: export existing resources, build checked deltas, inspect free pack IDs."""
import argparse, json, shutil, struct, tempfile
from pathlib import Path
import mods_l21 as M

ROOT=Path(__file__).resolve().parent

def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)

def load_base(root,pak,lang):
    import roms_l6 as R
    base=root/'ajustes/roms_l6/ie1_eur.pak'
    if not base.is_file():
        cfg=R.cfg(root/'lanzador.ini');base=root/cfg.get('pak','../build/cmake-rel/game/ie1_eur.pak') if pak is None else pak
    data=R.unpack_pak(base); mapping,_,_=R.fsmap(data)
    folder=root/'ajustes/roms_l6'/lang
    if lang!='en' and not (folder/'manifest.json').is_file():raise ValueError('Importa el idioma primero: '+lang)
    def get(k):
        if k not in mapping:raise ValueError('No existe en NitroFS: '+k)
        f=folder/k
        return M.regular(f) if lang!='en' and f.is_file() else R.blob(data,mapping[k])
    return get,mapping

def permitted(k):
    return k in M.TABLES or k.startswith(M.PREFIXES) or k in ('data_iz/logic/en/team.pkh','data_iz/logic/en/team.pkb')

def deltas(a,b):
    if len(a)!=len(b):raise ValueError('Tabla de capacidad fija: no se puede cambiar su longitud')
    i=0
    while i<len(a):
        if a[i]==b[i]:i+=1;continue
        j=i+1
        while j<len(a) and a[j]!=b[j]:j+=1
        yield i,a[i:j],b[i:j];i=j

def create(root,base,edited,out,name,title,langs,requires=(),conflicts=()):
    M.require(M.ID.fullmatch(name),'El ID debe empezar por ext_');M.require(not out.exists(),'Destino ya existente')
    M.require('\n' not in title and '\r' not in title and bool(title.strip()),'Titulo invalido')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix='.mod_') as tmp:
        stage=Path(tmp)/name;stage.mkdir();ops=[]
        def payload(op,data):
            h=M.sha(data);p='payload/'+h+'.bin';write(stage/p,data);op.update(payload=p,sha256=h);ops.append(op)
        for lang in langs:
            aroot=base/lang;broot=edited/lang;M.directory(aroot);M.directory(broot)
            files={p.relative_to(broot).as_posix():p for p in broot.rglob('*') if p.is_file()};done=set()
            for k,p in sorted(files.items()):
                if k in done:continue
                M.safe_path(k);M.require(permitted(k),'Recurso no admitido: '+k)
                if k.endswith(('.pkh','.pkb')):
                    stem=k[:-4];hkey=stem+'.pkh';bkey=stem+'.pkb';done.update((hkey,bkey))
                    M.require(hkey in files and bkey in files,'Incluye ambos archivos PKH/PKB: '+stem)
                    ah,ab=[M.regular(aroot/x) for x in (hkey,bkey)];bh,bb=[M.regular(files[x]) for x in (hkey,bkey)]
                    ae,_=M.pack_read(ah,ab);be,_=M.pack_read(bh,bb);M.require(set(ae)<=set(be),'No se permite borrar piezas: '+stem)
                    for ident,(o,n) in sorted(be.items()):
                        v=bb[o:o+n];old=ab[ae[ident][0]:sum(ae[ident])] if ident in ae else None
                        if old!=v:payload({'op':'piece','path':stem,'lang':lang,'id':ident,'before_sha256':M.sha(old) if old is not None else None},v)
                else:
                    a=M.regular(aroot/k);b=M.regular(p)
                    if a==b:continue
                    if k in M.TABLES:
                        for off,old,new in deltas(a,b):ops.append({'op':'bytes','path':k,'lang':lang,'offset':off,'before':old.hex(),'after':new.hex()})
                    else:payload({'op':'file','path':k,'lang':lang,'before_sha256':M.sha(a)},b)
        manifest={'version':2,'id':name,'type':'data','languages':langs,'requires':list(requires),'conflicts':list(conflicts),'operations':ops}
        write(stage/'manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2).encode());write(stage/'mod.txt',('nombre='+title+'\ndescripcion=Mod externo de datos.\n').encode())
        M.manifest(stage.parent,name)
        # Dry-run each language against exact exported original data, including pack capacity checks.
        mock=Path(tmp)/'check';(mock/'ajustes').mkdir(parents=True);(mock/'ajustes/mods').mkdir();shutil.copytree(stage,mock/'ajustes/mods'/name)
        # dependencies refer to real mods; checking this individual delta against its exported input still useful.
        clean=dict(manifest,requires=[],conflicts=[]);write(mock/'ajustes/mods'/name/'manifest.json',json.dumps(clean).encode())
        for lang in langs:
            original=lambda k: M.regular(base/lang/k) if (base/lang/k).is_file() else None
            result,_=M.apply(mock,[name],lang,original,{})
            for key,actual in result.items():
                if key.endswith(('.pkh','.pkb')):continue
                M.require(actual==M.regular(edited/lang/key),'Diferencia no reproducida: '+key)
            # Byte-identical pack contents, not byte-identical padding/offsets.
            for key in result:
                if not key.endswith('.pkh'):continue
                bb=result[key[:-4]+'.pkb'];hh=result[key];e,_=M.pack_read(hh,bb)
                wh=M.regular(edited/lang/key);wb=M.regular(edited/lang/(key[:-4]+'.pkb'));we,_=M.pack_read(wh,wb)
                M.require(set(e)==set(we) and all(bb[o:o+n]==wb[we[k][0]:sum(we[k])] for k,(o,n) in e.items()),'Piezas no reproducidas: '+key)
        stage.rename(out)
    print('Mod generado y verificado:',out,'operaciones:',len(ops))

def inspect_ids(root,get,path,lo,hi,lang):
    h,b=get(path+'.pkh'),get(path+'.pkb');entries,_=M.pack_read(h,b);used=set(entries)
    # Reserve declared IDs of all installed external mods, not only currently selected ones.
    for p in sorted((root/'ajustes/mods').iterdir()):
        if M.ID.fullmatch(p.name) and p.is_dir():
            d=M.manifest(p.parent,p.name)
            used.update(op['id'] for op in d['operations'] if op['op']=='piece' and op['path']==path)
    # Legacy resources may be full banks or loose pieces; only report candidates, not guaranteed safe IDs.
    for p in sorted((root/'ajustes/mods').iterdir()):
        if not p.is_dir() or M.ID.fullmatch(p.name):continue
        for folder in (p,p/'idioma'/lang):
            hp=folder/(path+'.pkh');bp=folder/(path+'.pkb')
            if hp.is_file() and bp.is_file():used.update(M.pack_read(M.regular(hp),M.regular(bp))[0])
        bank=p/'pk'/Path(path).relative_to('data_iz')
        if bank.is_dir():
            for f in bank.iterdir():
                try:used.add(int(f.stem,10) if f.stem.isdecimal() else int(f.stem,0))
                except ValueError:
                    try:used.add(int(f.stem,16))
                    except ValueError:pass
    M.require(0<=lo<=hi<0xffffffff and hi-lo<=1000000,'Rango invalido')
    return {'path':path,'occupied':len(used),'candidates':[i for i in range(lo,hi+1) if i not in used][:100],'warning':'Candidates only; references and legacy-generated resources must be verified. Never relocate persisted IDs automatically.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--launcher',type=Path,default=ROOT);p.add_argument('--pak',type=Path);s=p.add_subparsers(dest='action',required=True)
    a=s.add_parser('exportar');a.add_argument('--idioma',choices=sorted(M.LANGS),required=True);a.add_argument('--destino',type=Path,required=True);a.add_argument('recursos',nargs='+')
    a=s.add_parser('crear');a.add_argument('--base',type=Path,required=True);a.add_argument('--editados',type=Path,required=True);a.add_argument('--destino',type=Path,required=True);a.add_argument('--id',required=True);a.add_argument('--nombre',required=True);a.add_argument('--idiomas',nargs='+',choices=sorted(M.LANGS),required=True);a.add_argument('--requiere',nargs='*',default=[]);a.add_argument('--conflictos',nargs='*',default=[])
    a=s.add_parser('ids');a.add_argument('--idioma',choices=sorted(M.LANGS),default='en');a.add_argument('paquete');a.add_argument('desde',type=lambda x:int(x,0));a.add_argument('hasta',type=lambda x:int(x,0))
    a=s.add_parser('inventario');a.add_argument('--idioma',choices=sorted(M.LANGS),default='en')
    a=p.parse_args();root=a.launcher.resolve()
    if a.action=='crear':
        M.require(a.destino.name==a.id,'El destino debe terminar en el ID del mod');create(root,a.base,a.editados,a.destino,a.id,a.nombre,a.idiomas,a.requiere,a.conflictos);return
    get,mapping=load_base(root,a.pak,a.idioma)
    if a.action=='exportar':
        keys=sorted({k for pat in a.recursos for k in mapping if permitted(k) and __import__('fnmatch').fnmatchcase(k,pat)})
        M.require(keys,'Ningun recurso coincide');folder=a.destino/a.idioma
        M.require(not folder.exists(),'El directorio de exportacion ya existe')
        for k in keys:write(folder/k,get(k))
        print('Exportados:',len(keys),folder)
    elif a.action=='ids':print(json.dumps(inspect_ids(root,get,a.paquete,a.desde,a.hasta,a.idioma),indent=2))
    else:
        result={k:len(get(k)) for k in sorted(M.TABLES & mapping.keys())}
        for k,w,o in [('unitbase',96,66),('usearch',56,42)]:
            data=get('data_iz/logic/en/'+k+'.dat');result[k+'_zero_id_rows']=[i//w for i in range(0,len(data),w) if struct.unpack_from('<H',data,i+o)[0]==0]
        result['warning']='Filas con ID 0 son candidatas; no se declara que sean seguras ni se cambia la capacidad de tablas.'
        print(json.dumps(result,indent=2))

if __name__=='__main__':main()
