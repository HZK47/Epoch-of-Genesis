import io, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import provider_project_profiles as m

class FakeResponse(io.BytesIO):
    def geturl(self): return 'https://api.modrinth.com/v2/projects'

class ProfileTests(unittest.TestCase):
    def test_safe_urls_and_quoted_excerpt(self):
        item={'id':'Abcd1234','description':' '.join('word%d'%i for i in range(24)),
              'source_url':'https://github.com/example/project', 'issues_url':'https://evil.example/?token=x',
              'wiki_url':'http://example.org', 'license':{'id':'MIT','url':'https://example.org/license'}}
        info=m.profile(item)
        self.assertEqual(20,len(info['description_excerpt'].split()))
        self.assertTrue(info['description_truncated'])
        self.assertEqual('https://github.com/example/project',info['source_url'])
        self.assertIsNone(info['issues_url']); self.assertIsNone(info['wiki_url'])
        self.assertEqual('MIT',info['license_id'])
    def test_unsafe_url_credentials_or_fragment_are_rejected(self):
        for url in ('https://user:pass@example.org/a','https://example.org/#secret','file:///tmp/x','https://example.org/?q=secret'):
            self.assertIsNone(m.valid_url(url))
    def test_fetch_validates_response_ids_and_only_caches_whitelisted_fields(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d, patch.object(m,'CACHE',Path(d)):
            payload=json.dumps([{'id':'Abcd1234','title':'X','body':'not for cache'}]).encode()
            with patch.object(m.urllib.request,'urlopen',return_value=FakeResponse(payload)):
                m.fetch([{'project':'Abcd1234'}])
            result=json.loads((Path(d)/'Abcd1234.json').read_text(encoding='utf-8'))
            self.assertEqual('X',result['profile']['title']); self.assertNotIn('body',json.dumps(result))
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d, patch.object(m,'CACHE',Path(d)):
            with patch.object(m.urllib.request,'urlopen',return_value=FakeResponse(b'[{"id":"Wrong000"}]')):
                with self.assertRaisesRegex(ValueError,'unexpected'):m.fetch([{'project':'Abcd1234'}])
            self.assertEqual([],list(Path(d).iterdir()))
    def test_selection_includes_reserve_and_excluded_but_skips_rights_hold(self):
        def row(rid, sha):
            return {'record_id':rid,'sha256':sha,'path':'x.jar','source_url':'https://api.modrinth.com/maven/maven/modrinth/Abcd1234/Zyxw9876/x.jar','upstream_checksum_algorithm':'sha512','upstream_checksum':'c'*128}
        rows=[row('manifest:000001','a'*64),row('reserve:000001','b'*64),row('excluded:000001','d'*64),row('manifest:000002','e'*64)]
        selected,held=m.select_all(rows,{'record_ids':{'manifest:000002'},'sha256':set()})
        self.assertEqual(1,held)
        self.assertEqual({'manifest:000001','reserve:000001','excluded:000001'}, {r['record_id'] for r in selected})

    def test_hash_mismatch_stops_before_provider_cache_read(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
            fixture=Path(d); folder=fixture/'.cache/mod-research/artifacts'; folder.mkdir(parents=True)
            (folder/'x.jar').write_bytes(b'wrong content')
            row={'record_id':'manifest:000001','sha256':'a'*64,'path':'.cache/mod-research/artifacts/x.jar','project':'Abcd1234','version':'Zyxw9876','sha512':'c'*128}
            with patch.object(m,'ROOT',fixture), patch.object(m.release,'read_jsonl',return_value=[row]), \
                 patch.object(m,'select_all',return_value=([row],0)), \
                 patch.object(m.artifact_rights,'load_current_policy',return_value={}), \
                 patch.object(m.artifact_rights,'assert_allowed'), \
                 patch.object(m.release,'cache_file') as version_cache:
                with self.assertRaisesRegex(ValueError,'SHA-256 mismatch'):
                    m.selected_and_verified()
                version_cache.assert_not_called()

    def test_build_deduplicates_project_evidence_and_reports_missing_coverage(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d, patch.object(m,'CACHE',Path(d)):
            (Path(d)/'Abcd1234.json').write_text(json.dumps({'profile':m.profile({'id':'Abcd1234','description':'fixture'}),'observed_at':'2026-12-14T00:00:00Z','request_url':'https://api.modrinth.com/v2/projects'}),encoding='utf-8')
            row={'record_id':'manifest:000001','sha256':'a'*64,'project':'Abcd1234','version':'Zyxw9876'}
            rows=[row,dict(row,sha256='b'*64,version='Zyxw9875')]
            identity={'record_id':row['record_id'],'name':'Fixture','research_list':'manifest','source_link':'x','status':'in_progress'}
            with patch.object(m.release,'read_jsonl',return_value=[identity]):
                report,batch=m.build(rows,1,2,3,0,0)
            self.assertEqual(2,report[0]['candidate_rows']); self.assertEqual(6,report[0]['catalog_candidates'])
            self.assertTrue(report[0]['scan_incomplete']); self.assertEqual(1,len(batch)); self.assertEqual(1,len(batch[0]['findings']))
            self.assertIn('not a legal grant',batch[0]['findings'][0]['scope'])

if __name__=='__main__':unittest.main()
