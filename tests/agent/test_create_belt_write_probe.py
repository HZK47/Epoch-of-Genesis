import contextlib,importlib.util,io,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
path=ROOT/'tools/agent/create_belt_write_probe.py'
if not path.exists():path=ROOT/'.tmp/research-batches/create_belt_write_probe.py'
spec=importlib.util.spec_from_file_location('create_belt_probe',path)
probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
SAMPLE="""  public net.minecraft.nbt.CompoundTag write(net.minecraft.core.HolderLookup$Provider);
    Code:
       1: getfield #25 // Field toInsert:Ljava/util/List;
       9: ifeq 24
      34: invokeinterface #51 // InterfaceMethod java/util/List.forEach:(Ljava/util/function/Consumer;)V
      40: getfield #25 // Field toInsert:Ljava/util/List;
      43: invokeinterface #55 // InterfaceMethod java/util/List.clear:()V
      49: getfield #21 // Field items:Ljava/util/List;
      53: getfield #28 // Field toRemove:Ljava/util/List;
      56: invokeinterface #58 // InterfaceMethod java/util/List.removeAll:(Ljava/util/Collection;)Z
      63: getfield #28 // Field toRemove:Ljava/util/List;
      66: invokeinterface #55 // InterfaceMethod java/util/List.clear:()V
      88: getfield #21 // Field items:Ljava/util/List;
     104: ldc_w #363 // String Items
     108: invokevirtual #402 // Method net/minecraft/nbt/CompoundTag.put:(Ljava/lang/String;Lnet/minecraft/nbt/Tag;)Lnet/minecraft/nbt/Tag;
  public void next();
"""
class ProbeTests(unittest.TestCase):
 def test_expected_write_sequence(self):
  self.assertTrue(all(probe.method_flags(SAMPLE).values()))
 def test_missing_or_reordered_steps_rejected(self):
  for text in ('',SAMPLE.replace('List.removeAll','List.addAll'),SAMPLE.replace('String Items','String Wrong'),SAMPLE.replace('ifeq','nop')):
   with self.subTest(text=text),self.assertRaises(ValueError):probe.method_flags(text)
 def test_hash_mismatch_prevents_javap(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   jar=Path(d)/'fixture.jar';jar.write_bytes(b'not the expected jar')
   with patch.object(probe.subprocess,'run',side_effect=AssertionError('javap ran')):
    with self.assertRaisesRegex(ValueError,'SHA-256'):probe.inspect(jar,'0'*64,javap='javap')
 def test_check_matches_and_rejects_stale_evidence(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   out=Path(d)/'evidence.json';data={'fixture':'yes'};out.write_text(json.dumps(data),encoding='utf-8')
   with patch.object(probe,'OUTPUT',out),patch.object(probe,'inspect',return_value=data),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
    self.assertEqual(probe.main(['--check']),0);out.write_text('{}',encoding='utf-8');self.assertEqual(probe.main(['--check']),1)
if __name__=='__main__':unittest.main()
