import contextlib,hashlib,importlib.util,io,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
path=ROOT/'tools/agent/ae2_cell_map_probe.py'
if not path.exists():path=ROOT/'.tmp/research-batches/ae2_cell_map_probe.py'
spec=importlib.util.spec_from_file_location('ae2_probe',path)
probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
SAMPLE="""  private void loadCellItems();
    Code:
       1: invokevirtual #35  // Method getStoredStacks:()Ljava/util/List;
      13: invokeinterface #1 // InterfaceMethod java/util/Iterator.hasNext:()Z
      22: invokeinterface #2 // InterfaceMethod java/util/Iterator.next:()Ljava/lang/Object;
      36: invokevirtual #3 // Method appeng/api/stacks/GenericStack.what:()Lappeng/api/stacks/AEKey;
      40: invokevirtual #4 // Method appeng/api/stacks/GenericStack.amount:()J
      43: invokeinterface #5 // InterfaceMethod it/unimi/dsi/fastutil/objects/Object2LongMap.put:(Ljava/lang/Object;J)J
      48: pop2
      49: goto 12
      52: return

  public void getAvailableStacks();
"""
class ProbeTests(unittest.TestCase):
 def test_expected_bytecode_order_is_recognized(self):
  self.assertTrue(all(probe.method_flags(SAMPLE).values()))
 def test_missing_or_reordered_operations_are_rejected(self):
  for s in ('',SAMPLE.replace('Object2LongMap.put','Object2LongMap.addTo'),SAMPLE.replace('pop2','nop'),SAMPLE.replace('goto 12','nop')):
   with self.subTest(s=s),self.assertRaises(ValueError):probe.method_flags(s)
 def test_hash_mismatch_prevents_disassembler_execution(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   j=Path(d)/'fixture.jar';j.write_bytes(b'not the expected JAR')
   with patch.object(probe.subprocess,'run',side_effect=AssertionError('javap ran')):
    with self.assertRaisesRegex(ValueError,'SHA-256'):probe.inspect(j,'0'*64,javap='javap')
 def test_check_matches_recorded_evidence_and_rejects_stale(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
   out=Path(d)/'evidence.json';data={'fixture':'yes'};out.write_text(json.dumps(data),encoding='utf-8')
   with patch.object(probe,'OUTPUT',out),patch.object(probe,'inspect',return_value=data),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
    self.assertEqual(probe.main(['--check']),0);out.write_text('{}',encoding='utf-8');self.assertEqual(probe.main(['--check']),1)
if __name__=='__main__':unittest.main()
