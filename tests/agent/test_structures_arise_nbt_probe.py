import gzip,hashlib,importlib.util,json,struct,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
MODULE=ROOT/'tools/agent/structures_arise_nbt_probe.py'
if not MODULE.exists():MODULE=ROOT/'.tmp/research-batches/structures_arise_nbt_probe.py'
spec=importlib.util.spec_from_file_location('structures_probe',MODULE);probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
def name(s):
 b=s.encode('utf-8');return struct.pack('>H',len(b))+b
def tag(t,n,payload):return bytes([t])+name(n)+payload
def intarray(values):return struct.pack('>i',len(values))+b''.join(struct.pack('>i',v) for v in values)
def tiny_structure():
 nbt=tag(8,'id',name('create:fluid_tank'))+tag(11,'LastKnownPos',intarray([193,-48,-370]))+tag(11,'Controller',intarray([193,-48,-370]))+b'\x00'
 block=tag(9,'pos',b'\x03'+struct.pack('>i',3)+struct.pack('>iii',1,3,2))+tag(3,'state',struct.pack('>i',0))+tag(10,'nbt',nbt)+b'\x00'
 palette=tag(8,'Name',name('create:fluid_tank'))+b'\x00'
 root=tag(9,'blocks',b'\x0a'+struct.pack('>i',1)+block)+tag(9,'palette',b'\x0a'+struct.pack('>i',1)+palette)+b'\x00'
 return b'\x0a\x00\x00'+root

class NbtProbeTests(unittest.TestCase):
 def test_parses_compound_lists_and_coordinates(self):
  obj=probe.parse_nbt(tiny_structure());self.assertEqual(obj['blocks'][0]['nbt']['LastKnownPos'],[193,-48,-370]);self.assertEqual(obj['palette'][0]['Name'],'create:fluid_tank')
 def test_rejects_truncated_trailing_and_duplicate_keys(self):
  raw=tiny_structure()
  for invalid in [raw[:-1],raw+b'x',b'\x0a\x00\x00'+tag(3,'x',b'\x00'*4)+tag(3,'x',b'\x00'*4)+b'\x00']:
   with self.subTest(invalid=len(invalid)),self.assertRaises(ValueError):probe.parse_nbt(invalid)
 def test_enforces_node_and_expanded_limits(self):
  with patch.object(probe,'MAX_NODES',1):
   with self.assertRaisesRegex(ValueError,'budget'):probe.parse_nbt(tiny_structure())
  with patch.object(probe,'MAX_EXPANDED',4):
   with self.assertRaisesRegex(ValueError,'expanded'):probe.parse_nbt(tiny_structure())
 def test_hash_checked_archive_and_pool_cross_reference(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as td:
   jar=Path(td)/'fixture.jar'
   with zipfile.ZipFile(jar,'w') as z:
    for n in probe.NAMES:z.writestr('data/create_structures_arise/structure/'+n,gzip.compress(tiny_structure(),mtime=0))
    for n in probe.POOLS:z.writestr('data/create_structures_arise/worldgen/template_pool/'+n+'.json',json.dumps({'elements':[{'element':{'location':'create_structures_arise:smart_fluitank'}}]}))
   sha=hashlib.sha256(jar.read_bytes()).hexdigest();result=probe.inspect(jar,sha)
   self.assertEqual(result['templates'][0]['fluid_tanks_with_fields'],1);self.assertEqual(result['templates'][0]['fluid_tanks_with_controller'],1)
   self.assertEqual(result['pools'][0]['locations'],['create_structures_arise:smart_fluitank'])
   with self.assertRaisesRegex(ValueError,'hash mismatch'):probe.inspect(jar,'0'*64)

if __name__=='__main__':unittest.main()
