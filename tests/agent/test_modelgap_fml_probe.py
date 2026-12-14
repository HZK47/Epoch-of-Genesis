import hashlib, importlib.util, io, json, subprocess, tempfile, unittest, zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
runner=ROOT/'tools/agent/reproduce_modelgap_fml_probe.py'
if not runner.exists(): runner=ROOT/'.tmp/research-batches/reproduce_modelgap_fml_probe.py'
SPEC=importlib.util.spec_from_file_location('modelgap_probe',runner)
probe=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(probe)

class ProbeTests(unittest.TestCase):
 def test_checked_source_accepts_lf_and_rejects_bad_hash_and_escape(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as tmp:
   f=Path(tmp)/'probe.java'; f.write_bytes(b'a\r\nb\r\n')
   item={'path':str(f.relative_to(ROOT)),'sha256_lf':hashlib.sha256(b'a\nb\n').hexdigest()}
   self.assertEqual(probe.checked(item),f)
   with self.assertRaises(ValueError): probe.checked(dict(item,sha256_lf='0'*64))
   with self.assertRaises(ValueError): probe.checked({'path':'../outside','sha256':'0'*64})
 def test_fixture_archive_and_no_mod_jar_on_classpath(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as tmp:
   p=Path(tmp); archive=p/'candidate.jar'; metadata=b'tiny-fixture'
   with zipfile.ZipFile(archive,'w') as z: z.writestr('META-INF/neoforge.mods.toml',metadata)
   ev=p/'result.json'; ev.write_text(json.dumps({'files':[{}]*5,'metadata_sha256':hashlib.sha256(metadata).hexdigest(),'stdout':'expected\n'}))
   stub=subprocess.CompletedProcess([],0,'expected\n','')
   with patch.object(probe,'RESULT',ev),patch.object(probe,'checked',side_effect=[p/'loader',p/'core',p/'toml',p/'source',archive]),patch.object(probe.subprocess,'run',side_effect=[stub,stub]) as run,redirect_stdout(io.StringIO()):
    self.assertEqual(probe.main(),0)
   self.assertEqual(run.call_count,2); call=run.call_args_list[1]; self.assertEqual(call.args[0][-1],str(archive)); self.assertNotIn(str(archive),call.args[0][2]); self.assertEqual(call.kwargs['timeout'],15)
 def test_bad_metadata_rejected_before_execution(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as tmp:
   p=Path(tmp); archive=p/'candidate.jar'
   with zipfile.ZipFile(archive,'w') as z: z.writestr('unrelated','fixture')
   ev=p/'result.json'; ev.write_text(json.dumps({'files':[{}]*5,'metadata_sha256':'0'*64,'stdout':''}))
   with patch.object(probe,'RESULT',ev),patch.object(probe,'checked',side_effect=[p/'loader',p/'core',p/'toml',p/'source',archive]),patch.object(probe.subprocess,'run') as run,redirect_stderr(io.StringIO()):
    self.assertEqual(probe.main(),1); run.assert_not_called()
 def test_timeout_fails_closed(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as tmp:
   p=Path(tmp); archive=p/'candidate.jar'; data=b'fixture'
   with zipfile.ZipFile(archive,'w') as z:z.writestr('META-INF/neoforge.mods.toml',data)
   ev=p/'result.json'; ev.write_text(json.dumps({'files':[{}]*5,'metadata_sha256':hashlib.sha256(data).hexdigest(),'stdout':''}))
   with patch.object(probe,'RESULT',ev),patch.object(probe,'checked',side_effect=[p/'loader',p/'core',p/'toml',p/'source',archive]),patch.object(probe.subprocess,'run',side_effect=subprocess.TimeoutExpired('javac',15)),redirect_stderr(io.StringIO()):self.assertEqual(probe.main(),1)
if __name__=='__main__':unittest.main()
