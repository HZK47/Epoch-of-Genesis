import contextlib, hashlib, importlib.util, io, json, sys, tempfile, unittest, warnings, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('legacy_paths',ROOT/'tools/agent/artifact_legacy_datapack_paths.py')
scan=importlib.util.module_from_spec(spec);spec.loader.exec_module(scan)

class LegacyDatapackPathTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.root=Path(self.temp.name)
        self.jar=self.root/'candidate.jar'
    def tearDown(self):self.temp.cleanup()
    def make(self,entries):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            with zipfile.ZipFile(self.jar,'w') as z:
                for name,data in entries:z.writestr(name,data)
        sha=hashlib.sha256(self.jar.read_bytes()).hexdigest()
        return {'record_id':'manifest:000001','name':'Fixture','sha256':sha,
                'source_url':'https://example.org/candidate.jar','path':str(self.jar)}
    def test_only_documented_paths_and_expected_extensions_are_mapped(self):
        expected={'structures/fort.nbt':'structure/fort.nbt','advancements/a.json':'advancement/a.json',
          'recipes/a.json':'recipe/a.json','loot_tables/a.json':'loot_table/a.json',
          'predicates/a.json':'predicate/a.json','item_modifiers/a.json':'item_modifier/a.json',
          'functions/a.mcfunction':'function/a.mcfunction','tags/functions/a.json':'tags/function/a.json',
          'tags/items/a.json':'tags/item/a.json','tags/blocks/a.json':'tags/block/a.json',
          'tags/entity_types/a.json':'tags/entity_type/a.json','tags/fluids/a.json':'tags/fluid/a.json',
          'tags/game_events/a.json':'tags/game_event/a.json'}
        for old,new in expected.items():
            with self.subTest(old=old):self.assertEqual(scan.mapped('data/x/'+old)[1],'data/x/'+new)
        for other in ('assets/x/recipes/a.json','data/x/recipes/a.txt','data/x/tags/custom/a.json',
                      'data/x/worldgen/biome/a.json','data/x/structure/a.nbt'):
            with self.subTest(other=other):self.assertIsNone(scan.mapped(other))
    def test_pairs_missing_different_identical_and_nested_are_explicit(self):
        r=self.make([('data/x/recipes/a.json',b'1'),('data/x/recipe/a.json',b'1'),
          ('data/x/recipes/b.json',b'2'),('data/x/recipe/b.json',b'3'),
          ('data/x/recipes/c.json',b'4'),('lib/nested.jar',b'not opened')])
        report=scan.build([r],'fixture');summary,item=report
        self.assertEqual((item['legacy_entries'],item['same_jar_counterparts'],item['without_same_jar_counterpart']),(3,2,1))
        self.assertEqual((item['paired_identical_bytes'],item['paired_different_bytes']),(1,1))
        self.assertEqual(item['nested_jars_uninspected'],1);self.assertTrue(item['scan_incomplete'])
        self.assertEqual(summary['totals']['legacy_entries'],3)
        self.assertIn('not absent from other mods',summary['limitations'][1])
    def test_global_pair_budget_skips_comparison_without_hiding_path(self):
        r=self.make([('data/x/tags/items/a.json',b'a'),('data/x/tags/item/a.json',b'a')])
        with patch.dict(scan.LIMITS,{'pair_attempts':0}):report=scan.build([r],'fixture')
        item=report[1];self.assertEqual(item['legacy_entries'],1)
        self.assertEqual(item['paired_uncompared'],1);self.assertTrue(item['scan_incomplete'])
        self.assertEqual(item['mappings'][0]['examples'][0]['comparison'],'pair_read_limit')
    def test_example_limit_does_not_hide_counts(self):
        r=self.make([('data/x/recipes/'+str(i)+'.json',b'{}') for i in range(3)])
        with patch.dict(scan.LIMITS,{'examples_per_mapping':1}):item=scan.build([r],'fixture')[1]
        self.assertEqual(item['legacy_entries'],3);self.assertEqual(len(item['mappings'][0]['examples']),1)
        self.assertTrue(item['mappings'][0]['examples_truncated']);self.assertTrue(item['scan_incomplete'])
    def test_tampered_duplicate_and_unsafe_archive_are_not_silently_scanned(self):
        for entries in [[('data/x/recipes/a.json',b'1'),('data/x/recipes/a.json',b'2')],
                        [('../escape',b'1')]]:
            r=self.make(entries);item=scan.build([r],'fixture')[1]
            self.assertTrue(item['archive_error']);self.assertTrue(item['scan_incomplete']);self.assertEqual(item['legacy_entries'],0)
        r=self.make([('data/x/recipes/a.json',b'1')]);r['sha256']='0'*64
        self.assertIn('digest differs',scan.build([r],'fixture')[1]['archive_error'])
    def test_total_archive_budget_is_recorded_as_incomplete(self):
        r=self.make([('data/x/recipes/a.json',b'1')])
        with patch.dict(scan.LIMITS,{'archive_bytes_total':1}):item=scan.build([r],'fixture')[1]
        self.assertIn('limit',item['archive_error']);self.assertTrue(item['scan_incomplete'])
    def test_write_check_and_crlf_equivalence(self):
        r=self.make([('data/x/recipes/a.json',b'1')]);catalog=self.root/'catalog.jsonl';out=self.root/'report.jsonl'
        catalog.write_text(json.dumps(r)+'\n',encoding='utf-8')
        with patch.object(scan,'CATALOG',catalog),patch.object(scan,'OUTPUT',out):
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(scan.main(['--write']),0)
            raw=out.read_bytes();out.write_bytes(raw.replace(b'\n',b'\r\n'))
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(scan.main(['--check']),0)
            out.write_bytes(raw+b' ')
            with contextlib.redirect_stderr(io.StringIO()):self.assertEqual(scan.main(['--check']),1)

if __name__=='__main__':unittest.main()
