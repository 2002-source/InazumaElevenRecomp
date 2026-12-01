"""Synthetic tests: mod.ini adapter, BPS, mixed formats, validator. No ROM."""
import json, struct, tempfile, unittest, zlib
from pathlib import Path
import mods_l21 as M, mods_ini as I, validar_mod as V
import test_mods_universal as T

def enc(n):
    o = bytearray()
    while True:
        x = n & 0x7f; n >>= 7
        if n: o.append(x); n -= 1
        else: o.append(0x80 | x); return bytes(o)

def bps(src, tgt):
    p = bytearray(b'BPS1') + enc(len(src)) + enc(len(tgt)) + enc(0)
    p += enc(((len(tgt) - 1) << 2) | 1) + tgt
    p += struct.pack('<III', zlib.crc32(src), zlib.crc32(tgt), 0); p[-4:] = struct.pack('<I', zlib.crc32(bytes(p[:-4]))); return bytes(p)

class Ini(T.Test):
    def ini(self, name, files, extra='', top=None):
        p = self.mods / name; p.mkdir(); (p / 'mod.ini').write_text('[mod]\nname = ' + name + '\ngame = IE1_EUR\n' + extra)
        for rel, v in files.items(): (p / 'files' / rel).parent.mkdir(parents=True, exist_ok=True); (p / 'files' / rel).write_bytes(v)
        return p
    def test_bps_table_merges_with_json(self):
        self.ini('ext_i', {T.TABLE+'.bps': bps(b'\x01\x02\x03\x04', b'\x01\x02\x03\x09')}); self.mod('ext_j', [self.patch(0, '01', '07')])
        res, rep = self.apply(['ext_i', 'ext_j']); self.assertEqual(res[T.TABLE], b'\x07\x02\x03\x09')
    def test_whole_file_and_conflict(self):
        self.ini('ext_i', {T.RAW: b'ini'}); res, _ = self.apply(['ext_i']); self.assertEqual(res[T.RAW], b'ini')
        self.mod('ext_j', [dict(op='file', path=T.RAW, lang='all', before_sha256=M.sha(b'old'), _payload=b'json')])
        with self.assertRaises(ValueError): self.apply(['ext_i', 'ext_j'])
    def test_rejects(self):
        p = self.ini('ext_o', {T.RAW: b'x'}); (p / 'overlays').mkdir()
        with self.assertRaises(ValueError): M.manifest(self.mods, 'ext_o')
        self.ini('ext_z', {'data_iz/exe/a.dll': b'x'})
        with self.assertRaises(ValueError): M.manifest(self.mods, 'ext_z')
        self.ini('ext_w', {T.RAW: b'x'}, 'game2=1\n')
        with self.assertRaises(ValueError): M.manifest(self.mods, 'ext_w')
    def test_bad_bps(self):
        self.ini('ext_b', {T.TABLE+'.bps': bps(b'\x09\x09\x09\x09', b'\x01\x02\x03\x09')})
        with self.assertRaises(ValueError): self.apply(['ext_b'])
    def test_order_load_after(self):
        self.ini('ext_a', {T.RAW: b'a'}, 'load_after = ext_b\n'); self.mod('ext_b', [self.patch(0, '01', '02')])
        _, rep = self.apply(['ext_a', 'ext_b']); self.assertEqual(rep['order'], ['ext_b', 'ext_a'])
    def test_mod_json_alias_and_v3(self):
        p = self.mods / 'ext_m'; p.mkdir(); d = dict(version=3, id='ext_m', type='data', languages=['en'], name='M', game='IE1_EUR', operations=[self.patch(0, '01', '05')]); (p / 'mod.json').write_text(json.dumps(d))
        self.assertEqual(self.apply(['ext_m'])[0][T.TABLE][0], 5)
    def test_validator(self):
        self.ini('ext_v', {T.RAW: b'x'}); self.assertEqual(V.main([str(self.mods / 'ext_v')]), 0)
        (self.mods / 'ext_v.zip').write_bytes(b'x'); self.assertEqual(V.main([str(self.mods / 'ext_v.zip')]), 1)
        self.ini('ext_t', {T.RAW: b'x'}); (self.mods / 'ext_t' / 'trucos.txt').write_text('a'); self.assertEqual(V.main([str(self.mods / 'ext_t')]), 1)

if __name__ == '__main__': unittest.main(verbosity=2)
