"""Exercise candidate resource-overlap evidence without executing JAR contents."""
import contextlib
import hashlib
import io
import importlib.util
import json
import struct
import sqlite3
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
spec = importlib.util.spec_from_file_location('artifact_resources', ROOT / 'tools/agent/artifact_resources.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ResourceOverlapTests(unittest.TestCase):
    def setUp(self):
        (ROOT / '.tmp').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / '.tmp')
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def artifact(self, name, record, files):
        p = self.root / (name + '.jar')
        with zipfile.ZipFile(p, 'w') as z:
            for path, data in files.items():
                z.writestr(path, data)
        return {'record_id':record,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
                'source_url':'https://example.org/'+name,'path':p.relative_to(ROOT).as_posix()}

    def test_distinct_candidate_paths_and_tag_replacement(self):
        path='data/minecraft/tags/item/example.json'
        a=self.artifact('a','manifest:000001',{path:'{"replace":true,"values":["a"]}'})
        b=self.artifact('b','manifest:000002',{path:'{"values":["b"]}'})
        report=mod.build([b,a]); self.assertEqual(1, report[0]['overlapping_paths'])
        overlap=report[1]; self.assertEqual('different_bytes',overlap['byte_relation'])
        self.assertEqual([True,False],[x['tag_replace'] for x in overlap['participants']])
        self.assertEqual(report,mod.build([a,b]))
        self.assertIn('not by itself a conflict',report[0]['interpretation'])

    def test_alternative_versions_not_cross_mod_and_missing_is_visible(self):
        path='assets/example/a.png'
        a=self.artifact('a','manifest:000001',{path:'one'})
        b=self.artifact('b','manifest:000001',{path:'two'})
        missing=dict(b,record_id='manifest:000003',path='.tmp/does-not-exist.jar')
        report=mod.build([a,b,missing]); self.assertEqual(0,report[0]['overlapping_paths'])
        self.assertEqual(1,len(report[0]['unavailable']))

    def test_limits_are_explicit_and_do_not_infer_equal_bytes(self):
        path='data/example/recipe/test.json'
        a=self.artifact('a','manifest:000001',{path:'0123456789'})
        b=self.artifact('b','manifest:000002',{path:'0123456789'})
        with patch.object(mod,'MAX_RESOURCE_BYTES',4):
            report=mod.build([a,b])
        self.assertEqual('unknown',report[1]['byte_relation'])
        self.assertEqual(2,len(report[0]['skipped']))
        self.assertTrue(all(x['resource_sha256'] is None for x in report[1]['participants']))

    def test_data_map_key_overlap_and_replacement_are_explicit(self):
        path='data/neoforge/data_maps/item/furnace_fuels.json'
        a=self.artifact('a','manifest:000001',{path:'{"replace":true,"values":{"shared:item":10,"a:item":20}}'})
        b=self.artifact('b','manifest:000002',{path:'{"values":{"shared:item":30,"b:item":40}}'})
        overlap=mod.build([a,b])[1]
        self.assertEqual(['shared:item'],overlap['shared_data_map_keys'])
        self.assertEqual([True,False],[e['data_map_replace'] for e in overlap['participants']])
        self.assertTrue(all(e['data_map_keys_truncated'] is False for e in overlap['participants']))

    def test_unsupported_compression_is_incomplete_evidence(self):
        path='data/test/tags/item/example.json'
        a=self.artifact('a','manifest:000001',{path:'{"values":[]}'})
        b=self.artifact('b','manifest:000002',{path:'{"values":[]}'})
        jar=ROOT / a['path']; raw=bytearray(jar.read_bytes())
        struct.pack_into('<H',raw,8,99)
        central=raw.index(b'PK\x01\x02'); struct.pack_into('<H',raw,central+10,99)
        jar.write_bytes(raw); a['sha256']=hashlib.sha256(raw).hexdigest()
        report=mod.build([a,b])
        self.assertTrue(report[0]['scan_incomplete'])
        self.assertEqual('unknown',report[1]['byte_relation'])
        self.assertEqual('read_error',report[1]['participants'][0]['evidence_status'])
        self.assertEqual('hashed',report[1]['participants'][1]['evidence_status'])

    def test_open_archive_once_per_phase_not_per_overlapping_path(self):
        files={'data/test/tags/item/a.json':'{}','data/test/tags/item/b.json':'{}',
               'data/test/tags/item/c.json':'{}'}
        a=self.artifact('a','manifest:000001',files); b=self.artifact('b','manifest:000002',files)
        real=zipfile.ZipFile
        with patch.object(mod.zipfile,'ZipFile',wraps=real) as opened:
            report=mod.build([a,b])
        self.assertEqual(3,report[0]['overlapping_paths'])
        self.assertEqual(4,opened.call_count)  # Two indexing opens and two grouped-read opens.
        self.assertFalse(report[0]['scan_incomplete'])

    def test_aggregate_index_and_read_attempt_limits_are_visible(self):
        path='assets/example/test.png'
        a=self.artifact('a','manifest:000001',{path:'a'})
        b=self.artifact('b','manifest:000002',{path:'b'})
        with patch.object(mod,'MAX_INDEXED_ENTRIES',1):
            report=mod.build([a,b])
        self.assertTrue(report[0]['scan_incomplete'])
        self.assertIn('aggregate ZIP entry',report[0]['unavailable'][0]['reason'])
        self.assertEqual(0,report[0]['overlapping_paths'])
        with patch.object(mod,'MAX_READ_ATTEMPTS',1):
            report=mod.build([a,b])
        self.assertTrue(report[0]['scan_incomplete'])
        self.assertEqual(1,report[0]['scheduled_read_attempts'])
        self.assertEqual('unknown',report[1]['byte_relation'])
        self.assertEqual(1,len(report[0]['skipped']))

    def test_datapack_resources_are_allocated_before_assets_under_budget(self):
        data='data/example/tags/item/test.json'
        asset='assets/example/large.png'
        files={data:'{}',asset:'0123456789'}
        a=self.artifact('a','manifest:000001',files)
        b=self.artifact('b','manifest:000002',files)
        with patch.object(mod,'MAX_TOTAL_BYTES',4):
            report=mod.build([a,b])
        paths={x['path']:x for x in report[1:]}
        self.assertEqual('identical_bytes',paths[data]['byte_relation'])
        self.assertEqual('unknown',paths[asset]['byte_relation'])
        self.assertEqual([asset,data],[x['path'] for x in report[1:]])
        self.assertIn('data paths first',report[0]['allocation_priority'])
        self.assertTrue(report[0]['scan_incomplete'])

    def test_catalog_limit_is_explicit(self):
        a=self.artifact('a','manifest:000001',{'assets/example/a.png':'a'})
        b=self.artifact('b','manifest:000002',{'assets/example/b.png':'b'})
        with patch.object(mod,'MAX_CATALOG_ARTIFACTS',1):
            report=mod.build([a,b])
        self.assertTrue(report[0]['scan_incomplete'])
        self.assertEqual(1,report[0]['catalog_skipped_due_to_limit'])

    def test_truncated_data_map_keys_mark_scan_incomplete(self):
        path='data/test/data_maps/item/example.json'
        values={'test:item_'+str(i):i for i in range(4097)}
        a=self.artifact('a','manifest:000001',{path:json.dumps({'values':values})})
        b=self.artifact('b','manifest:000002',{path:json.dumps({'values':{'test:item_1':1}})})
        report=mod.build([a,b])
        self.assertTrue(report[0]['scan_incomplete'])
        self.assertEqual(1,report[0]['data_maps_with_truncated_keys'])
        self.assertTrue(report[1]['participants'][0]['data_map_keys_truncated'])

    def test_invalid_json_or_shape_is_not_treated_as_complete_metadata(self):
        path='data/test/tags/item/example.json'
        a=self.artifact('a','manifest:000001',{path:'not json'})
        b=self.artifact('b','manifest:000002',{path:'{"replace":false,"values":"wrong type"}'})
        report=mod.build([a,b])
        self.assertTrue(report[0]['scan_incomplete'])
        self.assertEqual(2,report[0]['resource_json_unknown'])
        self.assertEqual(['hashed_json_parse_unknown','hashed_json_shape_unknown'],
                         [e['evidence_status'] for e in report[1]['participants']])
        self.assertTrue(all(e['tag_replace'] is None for e in report[1]['participants']))

    def test_project_local_database_cleanup_after_success_and_exhaustion(self):
        a=self.artifact('a','manifest:000001',{'assets/example/a.png':'a'})
        before=set((ROOT/'.tmp').glob('resource-index-*'))
        mod.build([a])
        self.assertEqual(before,set((ROOT/'.tmp').glob('resource-index-*')))
        with patch.object(mod,'MAX_INDEX_DB_BYTES',4096):
            with self.assertRaises(sqlite3.DatabaseError):
                mod.build([a])
        self.assertEqual(before,set((ROOT/'.tmp').glob('resource-index-*')))

    def test_index_uses_only_project_local_bounded_database(self):
        a=self.artifact('a','manifest:000001',{'assets/example/a.png':'a'})
        observed={}
        real=sqlite3.connect
        class Audit(sqlite3.Connection):
            def close(self):
                db=Path(self.execute('PRAGMA database_list').fetchone()[2])
                observed['db']=db
                observed['files']=[x.name for x in db.parent.iterdir()]
                observed['bytes']=self.execute('PRAGMA page_count').fetchone()[0]*self.execute('PRAGMA page_size').fetchone()[0]
                observed['max_bytes']=self.execute('PRAGMA max_page_count').fetchone()[0]*self.execute('PRAGMA page_size').fetchone()[0]
                observed['journal']=self.execute('PRAGMA journal_mode').fetchone()[0]
                observed['temp_store']=self.execute('PRAGMA temp_store').fetchone()[0]
                observed['plan']=self.execute('EXPLAIN QUERY PLAN SELECT name, ordinal, size FROM candidates '
                    'WHERE name >= ? AND name < ? ORDER BY name, ordinal',('data/','data0')).fetchall()
                super().close()
        def connect(*args,**kwargs):
            kwargs['factory']=Audit
            return real(*args,**kwargs)
        with patch.object(mod.sqlite3,'connect',side_effect=connect):
            mod.build([a])
        self.assertTrue(observed['db'].is_relative_to(ROOT/'.tmp'))
        self.assertEqual(['candidates.sqlite3'],observed['files'])
        self.assertEqual(mod.MAX_INDEX_DB_BYTES,observed['max_bytes'])
        self.assertLessEqual(observed['bytes'],observed['max_bytes'])
        self.assertEqual('off',observed['journal'])
        self.assertEqual(2,observed['temp_store'])  # SQLite's MEMORY mode.
        self.assertTrue(all('TEMP B-TREE' not in str(row).upper() for row in observed['plan']))
        self.assertFalse(observed['db'].exists())

    def test_cli_index_failure_is_explicit_and_preserves_existing_report(self):
        a=self.artifact('a','manifest:000001',{'assets/example/a.png':'a'})
        catalog=self.root/'catalog.jsonl'; output=self.root/'old.jsonl'
        catalog.write_text(json.dumps(a),encoding='utf-8')
        output.write_text('previous report',encoding='utf-8')
        error=io.StringIO()
        with patch.object(mod,'CATALOG',catalog),patch.object(mod,'OUTPUT',output), \
             patch.object(mod,'MAX_INDEX_DB_BYTES',4096),patch.object(sys,'argv',['scan','--write']), \
             contextlib.redirect_stderr(error):
            self.assertEqual(1,mod.main())
        self.assertIn('INCOMPLETE',error.getvalue())
        self.assertIn('no report written',error.getvalue())
        self.assertEqual('previous report',output.read_text(encoding='utf-8'))

    def test_check_command_round_trip_is_deterministic(self):
        files={'assets/example/z.png':'z','data/example/tags/item/a.json':'{}',
               'assets/example/é.png':'e'}
        a=self.artifact('a','manifest:000001',files)
        b=self.artifact('b','manifest:000002',files)
        catalog=self.root/'catalog.jsonl'
        output=self.root/'overlaps.jsonl'
        catalog.write_text(''.join(json.dumps(r)+'\n' for r in [b,a]),encoding='utf-8')
        with patch.object(mod,'CATALOG',catalog),patch.object(mod,'OUTPUT',output),contextlib.redirect_stdout(io.StringIO()):
            with patch.object(sys,'argv',['scan','--write']):
                self.assertEqual(0,mod.main())
            original=output.read_bytes()
            with patch.object(sys,'argv',['scan','--check']):
                self.assertEqual(0,mod.main())
            catalog.write_text(''.join(json.dumps(r)+'\n' for r in [a,b]),encoding='utf-8')
            with patch.object(sys,'argv',['scan','--write']):
                self.assertEqual(0,mod.main())
            self.assertEqual(original,output.read_bytes())

    def test_corrupted_archive_digest_is_not_trusted(self):
        a=self.artifact('a','manifest:000001',{'assets/example/test.png':'x'})
        a['sha256']='0'*64
        report=mod.build([a])
        self.assertEqual(1,len(report[0]['unavailable']))
        self.assertIn('digest differs',report[0]['unavailable'][0]['reason'])


if __name__=='__main__':
    unittest.main()
