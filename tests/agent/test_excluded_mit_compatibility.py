import hashlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import excluded_mit_compatibility as m

class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/".tmp",prefix="excluded-deps-")
        self.base=Path(self.temp.name)
        (self.base/".cache/mod-research/artifacts").mkdir(parents=True)
        self.policy={"record_ids":set(),"sha256":set(),"reason":"fixture"}
        self.receipt={"record_id":"excluded:000001","sha256":"a"*64,"source_url":"https://example.org/a.jar","audit_status":"complete","audit_path":".cache/mod-research/artifacts/a.audit.json"}
    def tearDown(self):self.temp.cleanup()

    def write_audit(self,meta):
        obj={"artifact":{"sha256":"a"*64},"loader_metadata":{"META-INF/neoforge.mods.toml":meta}}
        data=json.dumps(obj).encode()
        (self.base/self.receipt["audit_path"]).write_bytes(data)
        self.receipt["audit_sha256"]=hashlib.sha256(data).hexdigest()

    def test_metadata_and_legacy_mandatory_stay_conservative(self):
        self.write_audit({"mods":[{"modId":"fixture","version":"1.0"}],"dependencies":{"fixture":[{"modId":"other","mandatory":False,"versionRange":"[2,)"}]}})
        row,reason=m.metadata_row(self.base,self.receipt,self.policy)
        self.assertIsNone(reason)
        self.assertEqual("legacy_mandatory_unknown",row["declared_dependencies"]["fixture"][0]["type"])
        self.assertEqual({"fixture":"1.0"},row["declared_mod_versions"])

    def test_rights_hold_precedes_audit_read(self):
        held={"record_ids":{"excluded:000001"},"sha256":set(),"reason":"fixture"}
        with patch.object(Path,"read_bytes") as opened:
            with self.assertRaises(m.artifact_rights.RightsHoldError):m.metadata_row(self.base,self.receipt,held)
            opened.assert_not_called()

    def test_bad_audit_and_malformed_metadata_are_not_silently_accepted(self):
        self.write_audit({"mods":[{"modId":"fixture","version":"1.0"}],"dependencies":{"fixture":"invalid"}})
        row,reason=m.metadata_row(self.base,self.receipt,self.policy)
        self.assertIsNone(row);self.assertEqual("invalid_dependency_declarations",reason)
        self.receipt["audit_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"digest mismatch"):m.metadata_row(self.base,self.receipt,self.policy)

    def test_exact_pair_and_baseline_ranges_are_unselected_leads(self):
        old={"record_id":"manifest:000001","sha256":"b"*64,"source_url":"https://example.org/b.jar","dependency_metadata_source":"META-INF/neoforge.mods.toml","declared_mod_versions":{"other":"1.0"},"declared_dependencies":{}}
        new={"record_id":"excluded:000001","sha256":"a"*64,"source_url":"https://example.org/a.jar","dependency_metadata_source":"META-INF/neoforge.mods.toml","declared_mod_versions":{"fixture":"1.0"},"declared_dependencies":{"fixture":[{"modId":"other","type":"required","versionRange":"[2,)"},{"modId":"minecraft","type":"required","versionRange":"[1.21.1,1.22)"}]}}
        with patch.object(m.artifact_rights,"load_policy_with_backlog",return_value=self.policy):
            rows=m.compare([old],[new],{"minecraft":"1.21.1","neoforge":"21.1.268"},"f"*64)
        self.assertTrue(any(r["status"]=="outside_declared_range_if_present" for r in rows))
        self.assertTrue(any(r["status"]=="within_baseline_range" for r in rows))
        self.assertTrue(all("runtime" in r["scope"].lower() for r in rows))

if __name__=="__main__":unittest.main()
