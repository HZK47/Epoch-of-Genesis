import contextlib, hashlib, importlib.util, io, json, struct, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('nested_headers',ROOT/'tools/agent/artifact_nested_java_headers.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def header(major,minor=0):return b'\xca\xfe\xba\xbe'+struct.pack('>HH',minor,major)
def jar_bytes(files):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  for name,data in files.items():z.writestr(name,data)
 return b.getvalue()

class NestedJavaHeaderTests(unittest.TestCase):
 def setUp(self):
  (ROOT/'.tmp').mkdir(exist_ok=True);self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.root=Path(self.temp.name)
 def tearDown(self):self.temp.cleanup()
 def row(self,files):
  p=self.root/'fixture.jar';p.write_bytes(jar_bytes(files));return {'record_id':'manifest:000001','name':'Fixture','sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'path':p.relative_to(ROOT).as_posix(),'source_url':'https://example.org/fixture.jar'}
 def test_headers_preview_versioned_and_deeper_archive_are_reported(self):
  inner=jar_bytes({'A.class':header(65),'META-INF/versions/22/New.class':header(66),'Preview.class':header(65,65535),'Broken.class':b'bad','deeper.jar':jar_bytes({})})
  row=self.row({'META-INF/jarjar/example.jar':inner})
  with patch.object(zipfile.ZipFile,'extract',side_effect=AssertionError('extracted')),patch.object(zipfile.ZipFile,'extractall',side_effect=AssertionError('extracted')):
   summary,parent=m.scan([row],'digest')
  item=parent['nested'][0];self.assertEqual(item['class_entries'],4);self.assertEqual(item['headers_inspected'],4)
  self.assertEqual(item['issue_counts']['newer_than_java_21'],1);self.assertEqual(item['issue_counts']['preview_java_21'],1);self.assertEqual(item['issue_counts']['truncated_header'],1)
  self.assertEqual(item['nested_jars_uninspected'],1);self.assertTrue(parent['scan_incomplete']);self.assertTrue(summary['scan_incomplete'])
  self.assertEqual(next(x for x in item['issue_examples'] if x['path'].endswith('New.class'))['path_scope'],'versioned_directory')
 def test_class_and_nested_limits_are_visible(self):
  inner=jar_bytes({'A.class':header(65),'B.class':header(65),'C.class':header(65)});row=self.row({'nested.jar':inner})
  with patch.dict(m.LIMITS,{'class_headers_total':1}):
   report=m.scan([row],'digest')
  self.assertEqual(report[1]['nested'][0]['classes_skipped'],2);self.assertTrue(report[0]['scan_incomplete'])
  with patch.dict(m.LIMITS,{'nested_bytes_per_file':1}):report=m.scan([row],'digest')
  self.assertTrue(report[1]['nested'][0]['skipped_due_to_limits']);self.assertEqual(report[0]['totals']['embedded_skipped'],1)
 def test_hash_mismatch_and_unsafe_nested_path_are_not_trusted(self):
  row=self.row({'nested.jar':jar_bytes({'../escape.class':header(65)})});bad=dict(row,sha256='0'*64)
  result=m.scan([bad],'digest');self.assertIn('digest differs',result[1]['archive_error']);self.assertEqual(result[1]['nested'],[])
  result=m.scan([row],'digest');self.assertIn('Unsafe',result[1]['nested'][0]['error']);self.assertFalse((self.root.parent/'escape.class').exists())
 def test_catalog_limit_and_version_flags(self):
  row=self.row({'nested.jar':jar_bytes({'A.class':header(65)})})
  with patch.dict(m.LIMITS,{'archive_bytes_total':1}):result=m.scan([row],'digest')
  self.assertIn('limit',result[1]['archive_error']);self.assertTrue(result[0]['scan_incomplete'])
  self.assertEqual(m.outer_headers.header_findings(header(64,65535))[2],['preview_other_java_release'])
 def test_pinned_bulk_skip_never_relaxes_unrelated_hash_or_ratio(self):
  info=zipfile.ZipInfo('native.bin');info.file_size=m.jar_audit.MAX_METADATA+1;info.compress_size=info.file_size
  key=('parent-sha','nested.jar','nested-sha')
  with patch.dict(m.PINNED_BULK,{key:{'native.bin'}},clear=True):
   with self.assertRaisesRegex(ValueError,'safe inspection'):m.validate_inner([info],'other-parent','nested.jar','nested-sha')
   with self.assertRaisesRegex(ValueError,'safe inspection'):m.jar_audit.validate_entries([info])
   expanded,skipped,duplicates=m.validate_inner([info],*key)
   self.assertEqual(expanded,info.file_size);self.assertEqual(skipped,[{'path':'native.bin','size_bytes':info.file_size}]);self.assertEqual(duplicates,[])
   info.compress_size=1
   with self.assertRaisesRegex(ValueError,'expansion-ratio'):m.validate_inner([info],*key)
 def test_pinned_duplicate_directories_only_are_allowed(self):
  one=zipfile.ZipInfo('META-INF/versions/');two=zipfile.ZipInfo('META-INF/versions/');key=('parent-sha','nested.jar','nested-sha')
  with patch.dict(m.PINNED_DUPLICATE_DIRS,{key:{'META-INF/versions/'}},clear=True):
   with self.assertRaisesRegex(ValueError,'duplicate'):m.jar_audit.validate_entries([one,two])
   with self.assertRaisesRegex(ValueError,'duplicate'):m.validate_inner([one,two],'other-parent','nested.jar','nested-sha')
   expanded,skipped,duplicates=m.validate_inner([one,two],*key);self.assertEqual(duplicates,['META-INF/versions/']);self.assertEqual(skipped,[])
   with self.assertRaisesRegex(ValueError,'differ'):m.validate_inner([one],*key)

 def test_deterministic_write_check_and_crlf(self):
  row=self.row({'nested.jar':jar_bytes({'A.class':header(65)})});catalog=self.root/'catalog.jsonl';out=self.root/'report.jsonl'
  catalog.write_text(json.dumps(row)+'\n',encoding='utf-8')
  with patch.object(m,'CATALOG',catalog),patch.object(m,'OUTPUT',out),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
   self.assertEqual(m.main(['--write']),0);raw=out.read_bytes();out.write_bytes(raw.replace(b'\n',b'\r\n'));self.assertEqual(m.main(['--check']),0)
   out.write_bytes(raw+b' ');self.assertEqual(m.main(['--check']),1)
if __name__=='__main__':unittest.main()
