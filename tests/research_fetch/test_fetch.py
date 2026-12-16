import hashlib, importlib.util, io, json, tempfile, unittest, zipfile, sys
from unittest.mock import patch
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('research_fetch',ROOT/'tools/agent/research_fetch.py')
fetch=importlib.util.module_from_spec(spec); spec.loader.exec_module(fetch)

class Response(io.BytesIO):
    def geturl(self): return 'https://example.org/mod.jar'
class Opener:
    def __init__(self,data): self.data=data; self.calls=0
    def open(self,request,timeout): self.calls+=1; return Response(self.data)

class FetchTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp'); self.root=Path(self.tmp.name)
        (self.root/'docs/research').mkdir(parents=True)
        (self.root/'docs/spec/csv').mkdir(parents=True)
        (self.root/'docs/spec/csv/mod_manifest.csv').write_text('Mod,Link\nExample,https://example.org\n',encoding='utf-8')
        (self.root/'docs/research/artifact-catalog.jsonl').write_text('',encoding='utf-8')
        (self.root/'docs/research/artifact-acquisition-backlog.jsonl').write_text('',encoding='utf-8')
        data=io.BytesIO()
        with zipfile.ZipFile(data,'w') as z: z.writestr('META-INF/neoforge.mods.toml','modLoader="javafml"')
        self.data=data.getvalue(); self.digest=hashlib.sha256(self.data).hexdigest()
        self.row=dict(record_id='manifest:000001',name='Example',version='1',url='https://example.org/mod.jar',sha256=self.digest,checksum_source='https://example.org/mod.jar.sha256',scope='test fixture')
    def tearDown(self): self.tmp.cleanup()
    def test_verified_download_and_idempotent_reuse(self):
        opener=Opener(self.data); result=fetch.fetch(self.row,root=self.root,opener=opener)
        self.assertFalse(result['reused']); self.assertEqual(opener.calls,1); self.assertEqual(result['sha256'],self.digest)
        path=self.root/result['path']; self.assertEqual(path.read_bytes(),self.data)
        second=fetch.fetch(self.row,root=self.root,opener=opener); self.assertTrue(second['reused']); self.assertEqual(opener.calls,1)
        self.assertEqual(json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))['record_id'],'manifest:000001')
    def test_rights_held_id_or_hash_is_rejected_before_network_or_cache(self):
        policy={'record_ids':frozenset({'manifest:000001'}),'sha256':frozenset(),'reason':'fixture'}
        opener=Opener(self.data)
        with patch.object(fetch.artifact_rights,'load_policy',return_value=policy):
            with self.assertRaisesRegex(ValueError,'rights review hold'):
                fetch.fetch(self.row,root=self.root,opener=opener)
        self.assertEqual(opener.calls,0)
        self.assertFalse((self.root/'.cache').exists())
        policy={'record_ids':frozenset(),'sha256':frozenset({self.digest}),'reason':'fixture'}
        with patch.object(fetch.artifact_rights,'load_policy',return_value=policy):
            with self.assertRaisesRegex(ValueError,'rights review hold'):
                fetch.fetch(self.row,root=self.root,opener=opener)
        self.assertEqual(opener.calls,0)
        self.assertFalse((self.root/'.cache').exists())

    def test_same_hash_alias_from_held_catalog_entry_is_blocked(self):
        held={'record_id':'manifest:000180','sha256':self.digest}
        (self.root/'docs/research/artifact-catalog.jsonl').write_text(json.dumps(held)+'\n',encoding='utf-8')
        opener=Opener(self.data)
        with self.assertRaisesRegex(ValueError,'rights review hold'):
            fetch.fetch(self.row,root=self.root,opener=opener)
        self.assertEqual(opener.calls,0)
        self.assertFalse((self.root/'.cache').exists())

    def test_missing_rights_context_fails_before_network(self):
        (self.root/'docs/research/artifact-catalog.jsonl').unlink()
        opener=Opener(self.data)
        with self.assertRaises(OSError):
            fetch.fetch(self.row,root=self.root,opener=opener)
        self.assertEqual(opener.calls,0)
        self.assertFalse((self.root/'.cache').exists())

    def test_hash_mismatch_removes_partial(self):
        bad=dict(self.row,sha256='0'*64)
        with self.assertRaisesRegex(ValueError,'SHA-256 mismatch'): fetch.fetch(bad,root=self.root,opener=Opener(self.data))
        cache=self.root/'.cache/mod-research/artifacts'; self.assertEqual(list(cache.iterdir()),[])
    def test_size_limit_removes_partial(self):
        with self.assertRaisesRegex(ValueError,'size limit'): fetch.fetch(self.row,root=self.root,opener=Opener(self.data),max_bytes=10)
        self.assertEqual(list((self.root/'.cache/mod-research/artifacts').iterdir()),[])
    def test_explicit_large_limit_is_bounded_and_default_is_unchanged(self):
        self.assertEqual(fetch.DEFAULT_LIMIT, 128 * 1024 * 1024)
        result=fetch.fetch(self.row,root=self.root,opener=Opener(self.data),max_bytes=512 * 1024 * 1024)
        self.assertEqual(result['sha256'], self.digest)
        with self.assertRaisesRegex(ValueError, 'Invalid size or time limit'):
            fetch.fetch(self.row,root=self.root,opener=Opener(self.data),max_bytes=512 * 1024 * 1024 + 1)
    def test_invalid_identity_and_insecure_urls_rejected(self):
        for row in (dict(self.row,name='Other'),dict(self.row,url='http://example.org/mod.jar'),dict(self.row,url='https://u:p@example.org/mod.jar'),dict(self.row,checksum_source='https://example.org/a?token=secret')):
            with self.subTest(row=row), self.assertRaises(ValueError): fetch.fetch(row,root=self.root,opener=Opener(self.data))
        self.assertFalse((self.root/'.cache').exists())
    def test_existing_corrupt_cache_not_overwritten(self):
        result=fetch.fetch(self.row,root=self.root,opener=Opener(self.data)); path=self.root/result['path']; path.write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError,'refusing to replace'): fetch.fetch(self.row,root=self.root,opener=Opener(self.data))
        self.assertEqual(path.read_bytes(),b'corrupt')
    def test_cached_receipt_preserves_provenance(self):
        result=fetch.fetch(self.row,root=self.root,opener=Opener(self.data)); receipt=(self.root/result['path']).with_suffix('.json')
        original=receipt.read_text(encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'provenance differs'):
            fetch.fetch(dict(self.row,url='https://other.example/mod.jar'),root=self.root,opener=Opener(self.data))
        self.assertEqual(receipt.read_text(encoding='utf-8'),original)
        receipt.unlink()
        with self.assertRaisesRegex(ValueError,'no provenance receipt'):
            fetch.fetch(self.row,root=self.root,opener=Opener(self.data))
    def test_non_jar_rejected_even_with_matching_hash(self):
        data=b'not a zip'; row=dict(self.row,sha256=hashlib.sha256(data).hexdigest())
        with self.assertRaisesRegex(ValueError,'not a ZIP/JAR'): fetch.fetch(row,root=self.root,opener=Opener(data))
        self.assertEqual(list((self.root/'.cache/mod-research/artifacts').iterdir()),[])

if __name__=='__main__': unittest.main()
