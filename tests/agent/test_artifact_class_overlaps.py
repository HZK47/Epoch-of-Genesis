import contextlib, hashlib, importlib.util, io, json, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
spec = importlib.util.spec_from_file_location('class_overlaps', ROOT / 'tools/agent/artifact_class_overlaps.py')
scan = importlib.util.module_from_spec(spec); spec.loader.exec_module(scan)

class ClassOverlapTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT/'.tmp'); self.root = Path(self.temp.name)
    def tearDown(self): self.temp.cleanup()
    def make(self, name, rid, entries):
        jar = self.root/name
        with zipfile.ZipFile(jar, 'w') as z:
            for key, value in entries: z.writestr(key, value)
        return {'record_id':rid, 'name':rid, 'sha256':hashlib.sha256(jar.read_bytes()).hexdigest(),
                'source_url':'https://example.org/'+name, 'path':str(jar)}
    def test_identical_different_and_scoped_paths(self):
        a=self.make('a.jar','manifest:000001',[('lib/Same.class',b'1'),('lib/Diff.class',b'a'),('META-INF/versions/21/lib/V.class',b'v'),('module-info.class',b'm'),('META-INF/versions/9/module-info.class',b'm'),('nested.jar',b'unread')])
        b=self.make('b.jar','manifest:000002',[('lib/Same.class',b'1'),('lib/Diff.class',b'b'),('META-INF/versions/21/lib/V.class',b'v'),('module-info.class',b'm'),('META-INF/versions/9/module-info.class',b'm'),('lib/Only.class',b'x')])
        with patch.object(zipfile.ZipFile,'extract',side_effect=AssertionError('no extraction')), patch.object(zipfile.ZipFile,'extractall',side_effect=AssertionError('no extraction')):
            report=scan.build([b,a],'fixture')
        summary, *rows=report; by_path={r['path']:r for r in rows}
        self.assertEqual(by_path['lib/Same.class']['relation'],'identical_bytes')
        self.assertEqual(by_path['lib/Diff.class']['relation'],'different_bytes')
        self.assertEqual(by_path['META-INF/versions/21/lib/V.class']['path_scope'],'versioned_jar_path')
        self.assertEqual(by_path['module-info.class']['path_scope'],'root_module_descriptor')
        self.assertEqual(by_path['META-INF/versions/9/module-info.class']['path_scope'],'versioned_module_descriptor')
        self.assertNotIn('lib/Only.class',by_path)
        self.assertEqual(summary['nested_jars_uninspected'],1); self.assertTrue(summary['scan_incomplete'])
        self.assertIn('not proof of a conflict',by_path['lib/Diff.class']['interpretation'])
    def test_alternatives_are_not_silently_discarded(self):
        a=self.make('a.jar','manifest:000001',[('A.class',b'a')])
        b=self.make('b.jar','manifest:000001',[('A.class',b'b')])
        overlap=scan.build([a,b],'fixture')[1]
        self.assertEqual(overlap['distinct_record_ids'],1);self.assertEqual(overlap['participant_count'],2)
        self.assertEqual(overlap['relation'],'different_bytes')
    def test_unavailable_unsafe_or_tampered_are_explicit(self):
        a=self.make('a.jar','manifest:000001',[('../A.class',b'a')])
        report=scan.build([a],'fixture');self.assertEqual(report[0]['counts']['candidates_unavailable'],1)
        self.assertIn('Unsafe',report[0]['unavailable_examples'][0]['reason'])
        a=self.make('b.jar','manifest:000002',[('A.class',b'a')]);a['sha256']='0'*64
        report=scan.build([a],'fixture');self.assertIn('digest differs',report[0]['unavailable_examples'][0]['reason'])
    def test_read_budget_and_participant_limits_keep_unknown_relation(self):
        a=self.make('a.jar','manifest:000001',[('A.class',b'a')])
        b=self.make('b.jar','manifest:000002',[('A.class',b'a')])
        with patch.dict(scan.LIMITS,{'read_attempts':0}):report=scan.build([a,b],'fixture')
        self.assertEqual(report[1]['relation'],'unknown');self.assertEqual(report[0]['counts']['read_skipped'],2)
        self.assertTrue(report[0]['scan_incomplete'])
        with patch.dict(scan.LIMITS,{'participants_per_path':1}):report=scan.build([a,b],'fixture')
        self.assertTrue(report[1]['participants_truncated']);self.assertEqual(report[1]['relation'],'unknown')
    def test_overlap_and_index_limits_are_explicit(self):
        a=self.make('a.jar','manifest:000001',[('A.class',b'a'),('B.class',b'b')])
        b=self.make('b.jar','manifest:000002',[('A.class',b'a'),('B.class',b'b')])
        with patch.dict(scan.LIMITS,{'overlap_paths':1}):report=scan.build([a,b],'fixture')
        self.assertEqual(report[0]['counts']['overlap_paths_omitted'],1);self.assertTrue(report[0]['scan_incomplete'])
        with patch.dict(scan.LIMITS,{'class_entries_total':1}):report=scan.build([a,b],'fixture')
        self.assertEqual(report[0]['counts']['candidates_unavailable'],2);self.assertTrue(report[0]['scan_incomplete'])
    def test_zip_budget_rejects_whole_archive_and_keeps_later_eligible_candidate(self):
        too_large=self.make('large.jar','manifest:000001',[('A.class',b'a'),('B.class',b'b')])
        fits=self.make('small.jar','manifest:000002',[('C.class',b'c')])
        with patch.dict(scan.LIMITS,{'zip_entries_total':1}):
            summary, *overlaps=scan.build([too_large,fits],'fixture')
        self.assertEqual(summary['counts']['candidates_unavailable'],1)
        self.assertEqual(summary['counts']['candidates_indexed'],1)
        self.assertEqual(summary['budget_used']['zip_entries'],1)
        self.assertIn('aggregate ZIP entry limit exceeded',summary['unavailable_examples'][0]['reason'])
        self.assertEqual(overlaps,[])
        self.assertTrue(summary['scan_incomplete'])

    def test_cli_write_check_and_crlf(self):
        a=self.make('a.jar','manifest:000001',[('A.class',b'a')]);b=self.make('b.jar','manifest:000002',[('A.class',b'a')])
        catalog=self.root/'catalog.jsonl';output=self.root/'report.jsonl';catalog.write_text(json.dumps(a)+'\n'+json.dumps(b)+'\n',encoding='utf-8')
        with patch.object(scan,'CATALOG',catalog),patch.object(scan,'OUTPUT',output):
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(scan.main(['--write']),0)
            raw=output.read_bytes();output.write_bytes(raw.replace(b'\n',b'\r\n'))
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(scan.main(['--check']),0)
            output.write_bytes(raw+b' ')
            with contextlib.redirect_stderr(io.StringIO()):self.assertEqual(scan.main(['--check']),1)

if __name__=='__main__': unittest.main()
