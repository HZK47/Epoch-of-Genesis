import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"tools/agent"))
import enchantment_supplement as m

class SupplementalProviderTests(unittest.TestCase):
    def setUp(self):
        self.policy={"record_ids":set(),"sha256":set(),"reason":"fixture"}
        self.f={"filename":m.FILENAME,"primary":False,"url":m.URL,"hashes":{"sha512":m.SHA512},"size":113585}
        self.data={"id":m.VID,"project_id":m.PID,"version_number":"0.4.2","loaders":["neoforge"],"game_versions":["1.21.1"],"files":[self.f]}
    def select(self,data=None,policy=None,denied=None,held=None):
        return m.select_provider(self.data if data is None else data,self.policy if policy is None else policy,denied or set(),held or set())
    def test_accepts_only_the_exact_non_primary_supplement(self):
        item,size=self.select()
        self.assertFalse(item["file"]["primary"])
        self.assertEqual(size,113585)
        self.assertEqual(item["file"]["sha512"],m.SHA512)
    def test_primary_or_ambiguous_is_rejected(self):
        data=copy.deepcopy(self.data);data["files"][0]["primary"]=True
        with self.assertRaisesRegex(ValueError,"metadata mismatch"):self.select(data)
        data=copy.deepcopy(self.data);data["files"].append(copy.deepcopy(data["files"][0]))
        with self.assertRaisesRegex(ValueError,"ambiguous"):self.select(data)
    def test_wrong_source_or_checksum_is_rejected(self):
        for key,value in [("url","https://example.com/incorrect.jar"),("hashes",{"sha512":"0"*128})]:
            data=copy.deepcopy(self.data);data["files"][0][key]=value
            with self.assertRaisesRegex(ValueError,"metadata mismatch"):self.select(data)
    def test_held_record_project_and_checksum_are_rejected(self):
        with self.assertRaises(m.artifact_rights.RightsHoldError):self.select(policy=dict(self.policy,record_ids={m.RID}))
        with self.assertRaises(m.artifact_rights.RightsHoldError):self.select(denied={m.PID})
        with self.assertRaises(m.artifact_rights.RightsHoldError):self.select(held={m.SHA512})
    def test_mismatched_version_or_game_is_rejected(self):
        data=copy.deepcopy(self.data);data["id"]="bad"
        with self.assertRaisesRegex(ValueError,"identity mismatch"):self.select(data)
        data=copy.deepcopy(self.data);data["game_versions"]=["1.20.1"]
        with self.assertRaisesRegex(ValueError,"filter mismatch"):self.select(data)

if __name__=="__main__":unittest.main()
