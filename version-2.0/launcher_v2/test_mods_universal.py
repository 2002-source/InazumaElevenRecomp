"""No ROM required; self-test with isolated synthetic files, not installed saves."""
import json, struct, tempfile, unittest, zlib
from pathlib import Path
import mods_l21 as M
import modstudio_universal as A

TABLE='data_iz/logic/en/command.dat'; BANK='data_iz/model/test'; RAW='data_iz/model/test.bin'

def bank(kind):
    fixed=8; h=bytearray(48);h[:16]=b'PackNum 20080626';h+=struct.pack('<I',7)
    if kind in (0,1):h+=struct.pack('<I',0)
    if kind in (0,2):h+=struct.pack('<I',3)
    h+=b'\xff'*4;struct.pack_into('<4H2I',h,16,len(h),kind,0,1,4,fixed)
    b=b'abc' if kind==0 else b'abc'+(b'\xff' if kind==2 else b'\0')*5
    return bytes(h),b

def save():
    import limpieza_l19 as L
    s=bytearray(65536);s[4:17]=b'INAZUMA_11_EU';struct.pack_into('<I',s,0x48,0x19150A04);struct.pack_into('<I',s,0x4c,0x7dc4);struct.pack_into('<I',s,0x90,0x5210)
    struct.pack_into('<I',s,0,zlib.crc32(s[4:0x40]));struct.pack_into('<I',s,0x44,zlib.crc32(s[L.CUERPO:L.CUERPO+L.TAM_CUERPO]));struct.pack_into('<I',s,0x40,zlib.crc32(s[0x44:L.CUERPO]));assert not L.comprobar(s);return bytes(s)

class Test(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.r=Path(self.tmp.name)/'launcher_v2';self.mods=self.r/'ajustes/mods';self.mods.mkdir(parents=True)
        self.h,self.b=bank(0);self.base={TABLE:b'\x01\x02\x03\x04',BANK+'.pkh':self.h,BANK+'.pkb':self.b,RAW:b'old'}
    def tearDown(self):self.tmp.cleanup()
    def mod(self,name,ops,**kw):
        p=self.mods/name;p.mkdir();(p/'mod.txt').write_text('nombre='+name)
        for op in ops:
            if '_payload' in op:
                v=op.pop('_payload');h=M.sha(v);op.update(payload='payload/'+h+'.bin',sha256=h);A.write(p/op['payload'],v)
        d=dict(version=2,id=name,type='data',languages=['en'],operations=ops);d.update(kw);(p/'manifest.json').write_text(json.dumps(d));return p
    def patch(self,off,a,b):return dict(op='bytes',path=TABLE,lang='all',offset=off,before=a,after=b)
    def apply(self,sel,patches=None,lang='en'):return M.apply(self.r,sel,lang,self.base.get,patches or {},lambda _:None)
    def test_pack_formats(self):
        for k in range(4):
            h,b=bank(k);e,end=M.pack_read(h,b);v=b'xyz' if k in (0,2) else b'abcdefgh';nh,nb=M.pack_write(h,b,e,end,{7:v,10:v});ee,_=M.pack_read(nh,nb);self.assertEqual(set(ee),{7,10});self.assertEqual(nb[ee[10][0]:sum(ee[10])],v)
    def test_merge(self):
        self.mod('ext_a',[self.patch(0,'0102','0908')]);self.mod('ext_b',[self.patch(1,'0203','0807')]);res,rep=self.apply(['ext_a','ext_b']);self.assertEqual(res[TABLE],b'\x09\x08\x07\x04');self.assertEqual(self.base[TABLE],b'\x01\x02\x03\x04');self.assertEqual(self.apply(['ext_a'],{TABLE:b'\x01\x02\x03\x05'})[0][TABLE],b'\x09\x08\x03\x05')
    def test_conflict_legacy(self):
        self.mod('ext_a',[self.patch(0,'01','09')]);self.mod('ext_b',[self.patch(0,'01','08')]);
        with self.assertRaises(ValueError):self.apply(['ext_a','ext_b'])
        with self.assertRaises(ValueError):self.apply(['ext_a'],{TABLE:b'\x08\x02\x03\x04'})
    def test_dependencies(self):
        self.mod('ext_a',[self.patch(0,'01','09')]);self.mod('ext_b',[self.patch(0,'09','08')],requires=['ext_a']);res,rep=self.apply(['ext_b','ext_a']);self.assertEqual(res[TABLE][0],8);self.assertEqual(rep['order'],['ext_a','ext_b'])
        with self.assertRaises(ValueError):self.apply(['ext_b'])
    def test_cycle(self):
        self.mod('ext_a',[self.patch(0,'01','09')],requires=['ext_b']);self.mod('ext_b',[self.patch(1,'02','08')],requires=['ext_a']);
        with self.assertRaises(ValueError):self.apply(['ext_a','ext_b'])
    def test_declared_conflicts(self):
        self.mod('ext_a',[self.patch(0,'01','09')],conflicts=['ext_b']);self.mod('ext_b',[self.patch(1,'02','08')]);
        with self.assertRaises(ValueError):self.apply(['ext_a','ext_b'])
    def test_language(self):
        self.mod('ext_a',[self.patch(0,'01','09')]);
        with self.assertRaises(ValueError):self.apply(['ext_a'],lang='es')
    def test_piece_and_file(self):
        self.mod('ext_a',[dict(op='piece',path=BANK,lang='all',id=12,before_sha256=None,_payload=b'new'),dict(op='file',path=RAW,lang='all',before_sha256=M.sha(b'old'),_payload=b'changed')]);res,_=self.apply(['ext_a']);ee,_=M.pack_read(res[BANK+'.pkh'],res[BANK+'.pkb']);self.assertEqual(set(ee),{7,12});self.assertEqual(res[RAW],b'changed')
        self.mod('ext_b',[dict(op='piece',path=BANK,lang='all',id=12,before_sha256=None,_payload=b'collision')]);
        with self.assertRaises(ValueError):self.apply(['ext_a','ext_b'])
    def test_tamper(self):
        p=self.mod('ext_a',[dict(op='file',path=RAW,lang='all',before_sha256=M.sha(b'old'),_payload=b'changed')]);next((p/'payload').iterdir()).write_bytes(b'bad')
        with self.assertRaises(ValueError):self.apply(['ext_a'])
    def test_invalid_paths(self):
        for k in ('../bad','data_iz/model/CON.bin','data_iz/model/x.DLL','data_iz/model/x.pkh'):
            with self.assertRaises(ValueError):M.validate(dict(op='file',path=k,lang='all',before_sha256='0'*64,payload='payload/a.bin',sha256='0'*64),['en'])
    def test_author(self):
        t=Path(self.tmp.name);a=t/'base';b=t/'edited';out=self.mods/'ext_generated'
        for k,v in self.base.items():A.write(a/'en'/k,v);A.write(b/'en'/k,v)
        A.write(b/'en'/TABLE,b'\x09\x02\x03\x04');e,end=M.pack_read(self.h,self.b);h,v=M.pack_write(self.h,self.b,e,end,{19:b'foo'});A.write(b/'en'/(BANK+'.pkh'),h);A.write(b/'en'/(BANK+'.pkb'),v)
        A.create(self.r,a,b,out,'ext_generated','Test',['en']);res,_=self.apply(['ext_generated']);self.assertEqual(res[TABLE][0],9);self.assertEqual(set(M.pack_read(res[BANK+'.pkh'],res[BANK+'.pkb'])[0]),{7,19})
    def test_profile(self):
        import limpieza_l19 as L
        sd=Path(L.carpeta_partidas(str(self.r)));sd.mkdir(parents=True);source=sd/'ie1_eur.sav';source.write_bytes(save());data=source.read_bytes()
        p=M.save_profile(self.r,['ext_a'],'en','en',{TABLE:b'x'},{'operations':[1]},lambda k:None,lambda _:None);q=M.save_profile(self.r,['ext_a','ext_b'],'en','en',{TABLE:b'y'},{'operations':[1]},lambda k:None,lambda _:None)
        self.assertNotEqual(p,q);self.assertEqual(source.read_bytes(),data);self.assertEqual((sd/'mods_universales'/p/'ie1_eur.sav').read_bytes(),data);self.assertEqual(M.save_profile(self.r,['ext_a'],'en','en',{TABLE:b'x'},{'operations':[1]},lambda k:None,lambda _:None),p);self.assertEqual(M.save_profile(self.r,[],'en','en',{}, {},lambda k:None), '')
    def test_no_external(self):self.assertEqual(self.apply([],{TABLE:b'legacy'}),({TABLE:b'legacy'},{}))
if __name__=='__main__':unittest.main(verbosity=2)
