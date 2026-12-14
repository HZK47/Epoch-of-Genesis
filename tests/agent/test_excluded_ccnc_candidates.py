import copy,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import excluded_ccnc_candidates as m

class AdditionalArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=Path("C:/EoG")/".tmp")
        root=Path(self.temp.name)
        self.receipts=root/"receipts"
        self.cache=root/"cache"
        self.policy={"record_ids":set(),"sha256":set(),"reason":"fixture"}
        self.identities={}
        self.rows=[]
        for rid,(pid,vid,license_id) in m.TARGETS.items():
            f={"primary":True,"filename":"candidate.jar","sha512":"a"*128,
               "url":"https://cdn.modrinth.com/data/"+pid+"/versions/"+vid+"/candidate.jar"}
            version={"id":vid,"version_number":"fixture","loaders":["neoforge"],"game_versions":["1.21.1"],"files":[f]}
            row={"record_id":rid,"project_id":pid,"status":"ok","profile":{"id":pid,"license_id":license_id},"versions":[version]}
            self.rows.append(row)
            self.identities[rid]={"research_list":"excluded"}
        self.patches=[patch.object(m,"RECEIPTS",self.receipts),patch.object(m.core,"CACHE",self.cache)]
        for p in self.patches:p.start()
    def tearDown(self):
        for p in reversed(self.patches):p.stop()
        self.temp.cleanup()
    def select(self,rows=None,policy=None):
        return m.candidates(self.rows if rows is None else rows,self.policy if policy is None else policy,set(),set(),self.identities,set())
    def test_exact_versions_and_labels_survive(self):
        results=self.select()
        self.assertEqual({r["provider_license_id"] for r in results},{"CC-BY-NC-4.0","CC-BY-NC-SA-4.0","CC-BY-NC-ND-4.0"})
        self.assertEqual({r["version_id"] for r in results},{x[1] for x in m.TARGETS.values()})
    def test_changed_license_fails_closed(self):
        rows=copy.deepcopy(self.rows);rows[0]["profile"]["license_id"]="LicenseRef-All-Rights-Reserved"
        with self.assertRaisesRegex(ValueError,"license changed"):self.select(rows)
    def test_held_record_fails_closed(self):
        policy=dict(self.policy,record_ids={"excluded:000216"})
        with self.assertRaisesRegex(ValueError,"rights policy"):self.select(policy=policy)
    def test_missing_exact_version_fails_closed(self):
        rows=copy.deepcopy(self.rows);rows[0]["versions"][0]["id"]="12345678"
        with self.assertRaisesRegex(ValueError,"release absent"):self.select(rows)
    def test_untrusted_file_url_fails_closed(self):
        rows=copy.deepcopy(self.rows);rows[0]["versions"][0]["files"][0]["url"]="https://example.com/file.jar"
        with self.assertRaisesRegex(ValueError,"rights policy"):self.select(rows)

if __name__=="__main__":unittest.main()
