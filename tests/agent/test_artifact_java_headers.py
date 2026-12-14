import contextlib, hashlib, importlib.util, io, json, sys, tempfile, unittest, warnings, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('java_headers',ROOT/'tools/agent/artifact_java_headers.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def header(major,minor=0):
    return b'\xca\xfe\xba\xbe'+minor.to_bytes(2,'big')+major.to_bytes(2,'big')


class HeaderTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp')
        self.base=Path(self.temp.name);self.jar=self.base/'sample.jar'
    def tearDown(self): self.temp.cleanup()
    def make(self,entries):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            with zipfile.ZipFile(self.jar,'w') as z:
                for name,data in entries:z.writestr(name,data)
        return {'record_id':'manifest:000001','name':'fixture','sha256':hashlib.sha256(self.jar.read_bytes()).hexdigest(),
            'path':str(self.jar),'source_url':'https://example.org/fixture.jar'}
    def test_header_versions_preview_and_invalid(self):
        row=self.make([('A.class',header(65)),('B.class',header(65,65535)),('C.class',header(64,65535)),
            ('META-INF/versions/22/D.class',header(66)),('E.class',header(65,1)),('F.class',b'bad')])
        with patch.object(zipfile.ZipFile,'extract',side_effect=AssertionError('extract called')):
            report=m.scan([row],'fixture')
        item=report[1]
        self.assertEqual(item['headers_inspected'],6)
        self.assertEqual(item['issue_counts'],{'invalid_minor_for_major':1,'newer_than_java_21':1,
            'preview_java_21':1,'preview_other_java_release':1,'truncated_header':1})
        newer=next(x for x in item['issue_examples'] if 'newer_than_java_21' in x['issues'])
        self.assertEqual((newer['versioned_directory'],newer['path_scope']),(22,'versioned_directory'))
        self.assertTrue(item['scan_incomplete'])
    def test_only_class_headers_read_and_nested_jar_incomplete(self):
        row=self.make([('A.class',header(65)+b'body'),('assets/no-touch.png',b'not-class'),('META-INF/jarjar/inner.jar',b'nested')])
        original=zipfile.ZipFile.open
        def safe_open(archive,name,*args,**kwargs):
            self.assertTrue(isinstance(name,zipfile.ZipInfo))
            self.assertTrue(name.filename.endswith('.class'))
            return original(archive,name,*args,**kwargs)
        with patch.object(zipfile.ZipFile,'open',safe_open):r=m.scan([row],'fixture')[1]
        self.assertEqual(r['nested_jars_uninspected'],1);self.assertEqual(r['headers_inspected'],1)
        self.assertTrue(r['scan_incomplete'])
    def test_hash_mismatch_and_duplicate_paths_are_errors(self):
        row=self.make([('A.class',header(65))]);row['sha256']='0'*64
        r=m.scan([row],'fixture')[1];self.assertIn('digest differs',r['archive_error']);self.assertTrue(r['scan_incomplete'])
        row=self.make([('A.class',header(65)),('a.class',header(65))])
        r=m.scan([row],'fixture')[1];self.assertIn('case-colliding',r['archive_error'])
    def test_budgets_and_examples_are_explicit(self):
        row=self.make([('A.class',header(66)),('B.class',header(66))])
        with patch.dict(m.LIMITS,{'classes_per_candidate':1,'examples_per_candidate':0}):r=m.scan([row],'fixture')[1]
        self.assertEqual((r['headers_inspected'],r['classes_skipped']),(1,1));self.assertTrue(r['examples_truncated'])
        self.assertTrue(r['scan_incomplete'])
        with patch.dict(m.LIMITS,{'archive_bytes_total':1}):r=m.scan([row],'fixture')[1]
        self.assertIn('aggregate archive',r['archive_error'])
    def test_zip_entry_budget_rejects_archive_before_header_reads(self):
        row=self.make([('A.class',header(65)),('B.class',header(65))])
        with patch.dict(m.LIMITS,{'zip_entries_total':1}), patch.object(zipfile.ZipFile,'open',side_effect=AssertionError('header should not be read')):
            summary,item=m.scan([row],'fixture')
        self.assertIn('aggregate ZIP entry limit',item['archive_error'])
        self.assertEqual(item['headers_attempted'],0)
        self.assertEqual(summary['totals']['archive_errors'],1)
        self.assertTrue(summary['scan_incomplete'])

    def test_catalog_size_guard_runs_before_read(self):
        catalog=self.base/'catalog.jsonl';catalog.write_bytes(b'{}\n')
        with patch.object(m,'CATALOG',catalog),patch.dict(m.LIMITS,{'catalog_bytes':1}),patch.object(sys,'argv',['test']):
            with patch.object(Path,'read_bytes',side_effect=AssertionError('unexpected read')):
                with contextlib.redirect_stderr(io.StringIO()):self.assertEqual(m.main(),1)

    def test_write_check_lf_canonical_and_stale_detection(self):
        row=self.make([('A.class',header(65))]);catalog=self.base/'catalog.jsonl';out=self.base/'out.jsonl'
        catalog.write_text(json.dumps(row)+'\n',encoding='utf-8')
        with patch.object(m,'CATALOG',catalog),patch.object(m,'OUTPUT',out),patch.object(sys,'argv',['test','--write']):
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(m.main(),0)
        original=out.read_bytes();out.write_bytes(original.replace(b'\n',b'\r\n'))
        with patch.object(m,'CATALOG',catalog),patch.object(m,'OUTPUT',out),patch.object(sys,'argv',['test','--check']):
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(m.main(),0)
            out.write_bytes(original+b' ')
            with contextlib.redirect_stderr(io.StringIO()):self.assertEqual(m.main(),1)
            self.assertEqual(out.read_bytes(),original+b' ')

if __name__=='__main__':unittest.main()
