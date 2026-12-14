import hashlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2] / 'tools/agent'))
import cross_host_identity_probe as probe


class CrossHostTests(unittest.TestCase):
    def setUp(self):
        (probe.ROOT / '.tmp').mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=probe.ROOT / '.tmp')
        self.root=Path(self.tmp.name)
        (self.root / '.git').mkdir()
        self.data=b'fixture data'
        self.sha=hashlib.sha256(self.data).hexdigest()
        self.sha512=hashlib.sha512(self.data).hexdigest()
        self.rid='manifest:009999'
        base=self.root / '.cache/mod-research/artifacts'
        base.mkdir(parents=True)
        self.jar=base / (self.rid.replace(':','-')+'--'+self.sha+'.jar')
        self.jar.write_bytes(self.data)
        self.receipt=base / (self.rid.replace(':','-')+'--'+self.sha+'.curseforge.json')
        self.meta={'record_id':self.rid,'sha256':self.sha,'modrinth_sha512':self.sha512,
                   'size_bytes':len(self.data),'source_url':'https://www.curseforge.com/api/v1/mods/1/files/2/download',
                   'modrinth_version_url':'https://api.modrinth.com/v2/version/test',
                   'modrinth_file_url':'https://cdn.modrinth.com/file.jar'}
        self.receipt.write_text(json.dumps(self.meta),encoding='utf-8')
        self.original=(probe.artifact_rights.POLICY_PATH,probe.artifact_rights.CATALOG_PATH,probe.artifact_rights.BACKLOG_PATH)
    def tearDown(self):
        (probe.artifact_rights.POLICY_PATH,probe.artifact_rights.CATALOG_PATH,probe.artifact_rights.BACKLOG_PATH)=self.original
        self.tmp.cleanup()
    def patches(self):
        return (patch.object(probe,'ROOT',self.root), patch.object(probe,'CASES',{self.rid:self.sha}),
                patch.object(probe.artifact_rights,'load_current_policy',return_value={}),
                patch.object(probe.artifact_rights,'assert_allowed'),
                patch.object(probe.jar_audit,'local_path',side_effect=lambda p:p))
    def run_probe(self):
        with self.patches()[0],self.patches()[1],self.patches()[2],self.patches()[3],self.patches()[4]:
            return probe.inspect(self.root)
    def test_digest_success(self):
        result=self.run_probe()
        self.assertEqual(result['candidates'][0]['sha256'],self.sha)
        self.assertEqual(result['candidates'][0]['sha512'],self.sha512)
    def test_changed_bytes_and_receipt_fail(self):
        self.jar.write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError,'differ'):self.run_probe()
        self.jar.write_bytes(self.data)
        self.meta['modrinth_sha512']='0'*128
        self.receipt.write_text(json.dumps(self.meta),encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'differ'):self.run_probe()
    def test_held_candidate_rejected_before_cache_access(self):
        with patch.object(probe,'ROOT',self.root),patch.object(probe,'CASES',{self.rid:self.sha}), \
             patch.object(probe.artifact_rights,'load_current_policy',return_value={}), \
             patch.object(probe.artifact_rights,'assert_allowed',side_effect=ValueError('held')), \
             patch.object(probe.jar_audit,'local_path') as getpath:
            with self.assertRaisesRegex(ValueError,'held'):probe.inspect(self.root)
            getpath.assert_not_called()

if __name__=='__main__':unittest.main()
