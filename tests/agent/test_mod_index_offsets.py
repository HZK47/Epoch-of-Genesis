import contextlib,csv,importlib.util,json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'));STAGE=Path(os.environ.get('EOG_TEST_MOD_OFFSETS',str(ROOT/'tools/agent/mod_index_offsets.py')));BUILDER=Path(os.environ.get('EOG_TEST_MOD_INDEX',str(ROOT/'tools/agent/mod_index.py')))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
o=load('mod_index_offsets',STAGE);b=load('staged_mod_index',BUILDER)
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.t.cleanup);self.root=Path(self.t.name);self.out=self.root/'docs/research';self.out.mkdir(parents=True);self.side=self.root/'.cache/agent/mod-index-offsets.json'
  self.payload=b'{"record_id":"manifest:000001","fresh_research":{}}\n{"record_id":"manifest:000002","fresh_research":{}}\n';self.output={b.OUTPUTS[0]:self.payload,b.OUTPUTS[1]:b'{}\n',b.OUTPUTS[2]:b''}
  for name,data in self.output.items():(self.out/name).write_bytes(data)
  for obj,name,value in [(o,'ROOT',self.root),(o,'SIDECAR',self.side),(b,'ROOT',self.root),(b,'BASE',self.root/'docs/spec/csv'),(b,'OUT',self.out),(b,'generate',lambda:(self.output,{'output_records':2,'unresolved_references':0,'joins':{}}))]:
   p=mock.patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
 def test_generated_offsets_bind_individual_rows(self):
  self.assertTrue(o.publish_generated(self.payload,self.out/b.OUTPUTS[0]));d=json.loads(self.side.read_text());e=d['entries']['manifest:000002'];self.assertEqual(self.payload[e['offset']:e['offset']+e['length']],b'{"record_id":"manifest:000002","fresh_research":{}}\n')
 def test_duplicate_and_unterminated_rows_fail(self):
  for data in (b'{"record_id":"manifest:000001"}\n{"record_id":"manifest:000001"}\n',b'{"record_id":"manifest:000001"}'):
   with self.assertRaises(ValueError):o.entries_from_generated(data)
 def test_check_mode_does_not_publish(self):
  with mock.patch.object(b,'load_offsets_module',return_value=o),contextlib.redirect_stdout(open(os.devnull,'w')):
   self.assertEqual(b._build_locked(check=True),0);self.assertFalse(self.side.exists())
   self.assertEqual(b._build_locked(check=False),0);self.assertFalse(self.side.exists())
 def test_cache_only_build_matches_and_never_writes_index(self):
  index=self.out/b.OUTPUTS[0];before=index.read_bytes();stamp=index.stat().st_mtime_ns
  with mock.patch.object(b,'load_offsets_module',return_value=o),mock.patch.object(b,'research_write_lock',side_effect=lambda _:contextlib.nullcontext()),contextlib.redirect_stdout(open(os.devnull,'w')):
   self.assertEqual(b.build_offsets(),0)
  self.assertTrue(self.side.exists());self.assertEqual(index.read_bytes(),before);self.assertEqual(index.stat().st_mtime_ns,stamp)
 def test_cache_only_build_rejects_same_size_changed_index(self):
  index=self.out/b.OUTPUTS[0];modified=bytearray(self.payload);modified[-3]=ord('x');index.write_bytes(modified);before=index.read_bytes()
  with mock.patch.object(b,'load_offsets_module',return_value=o),mock.patch.object(b,'research_write_lock',side_effect=lambda _:contextlib.nullcontext()):
   with self.assertRaisesRegex(ValueError,'canonical_index_differs'):b.build_offsets()
  self.assertFalse(self.side.exists());self.assertEqual(index.read_bytes(),before)
 def test_real_isolated_cli_loads_adjacent_helper_and_preserves_index(self):
  fixture=self.root/'project';agent=fixture/'tools/agent';agent.mkdir(parents=True);specdir=fixture/'docs/spec/csv';specdir.mkdir(parents=True);out=fixture/'docs/research';out.mkdir(parents=True)
  shutil.copyfile(BUILDER,agent/'mod_index.py');shutil.copyfile(STAGE,agent/'mod_index_offsets.py')
  for filename in b.INPUTS.values():
   with (ROOT/'docs/spec/csv'/filename).open('r',encoding='utf-8-sig',newline='') as source:header=next(csv.reader(source))
   with (specdir/filename).open('w',encoding='utf8',newline='') as dest:csv.writer(dest,lineterminator='\n').writerow(header)
  index=out/'mod-index.jsonl';index.write_bytes(b'');before=index.stat().st_mtime_ns
  completed=subprocess.run([sys.executable,'-I','-B',str(agent/'mod_index.py'),'offsets-build'],cwd=fixture,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
  self.assertEqual(completed.returncode,0,completed.stderr.decode(errors='replace'))
  self.assertEqual(index.read_bytes(),b'');self.assertEqual(index.stat().st_mtime_ns,before);self.assertTrue((fixture/'.cache/agent/mod-index-offsets.json').is_file())
 def test_wrong_size_never_publishes(self):
  (self.out/b.OUTPUTS[0]).write_bytes(b'x')
  self.assertFalse(o.publish_generated(self.payload,self.out/b.OUTPUTS[0]));self.assertFalse(self.side.exists())
 def test_cache_build_detects_changed_input_during_generate(self):
  source=self.out/b.RESEARCH_FILE;source.write_text('old')
  def change():
   source.write_text('new longer');return self.output,{}
  with mock.patch.object(b,'load_offsets_module',return_value=o),mock.patch.object(b,'research_write_lock',side_effect=lambda _:contextlib.nullcontext()),mock.patch.object(b,'generate',side_effect=change):
   with self.assertRaisesRegex(ValueError,'index_inputs_changed'):b.build_offsets()
  self.assertFalse(self.side.exists())
if __name__=='__main__':unittest.main(verbosity=2)