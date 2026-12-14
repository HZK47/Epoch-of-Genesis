import hashlib,io,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT
sys.path.insert(0,str(ROOT/"tools/agent"))
import excluded_spdx_acquire as m

class SpdxTests(unittest.TestCase):
    def setUp(self):
        (BASE/".tmp").mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=BASE/".tmp")
        self.path=Path(self.temp.name)
        self.cache=self.path/"artifacts";self.cache.mkdir()
        self.receipts=self.path/"markers";self.receipts.mkdir()
        self.policy={"record_ids":set(),"sha256":set(),"reason":"fixture"}
        self.file={"filename":"file.jar","url":"https://cdn.modrinth.com/data/Abcd1234/versions/Zyxw9876/file.jar","primary":True,"sha512":"c"*128}
        self.row={"record_id":"excluded:000001","status":"ok","project_id":"Abcd1234","profile":{"id":"Abcd1234","license_id":"Apache-2.0"},"versions":[{"id":"Zyxw9876","version_number":"1","loaders":["neoforge"],"game_versions":["1.21.1"],"files":[self.file]}]}
        self.identity={"excluded:000001":{"record_id":"excluded:000001","name":"Fixture","research_list":"excluded","source_link":"https://modrinth.com/mod/fixture","status":"in_progress"}}
    def tearDown(self):self.temp.cleanup()

    def test_selection_preserves_license_and_rejects_holds(self):
        with patch.object(m,"RECEIPTS",self.receipts):
            rows=m.select([self.row],self.policy,set(),set(),self.identity,set(),cache=self.cache)
            self.assertEqual("Apache-2.0",rows[0]["provider_license_id"])
            self.assertEqual("Apache-2.0",self.row["profile"]["license_id"])
            self.assertEqual([],m.select([self.row],self.policy,{"Abcd1234"},set(),self.identity,set(),cache=self.cache))
            self.assertEqual([],m.select([self.row],self.policy,set(),{"c"*128},self.identity,set(),cache=self.cache))
            self.assertEqual([],m.select([dict(self.row,profile={"id":"Abcd1234","license_id":"MIT"})],self.policy,set(),set(),self.identity,set(),cache=self.cache))

    def test_qualified_or_missing_jar_license_is_flagged_without_legal_conclusion(self):
        r={"provider_project_license_id":"Apache-2.0","source_url":self.file["url"],"observed_at":"2026-12-14T00:00:00Z","summary":{"declared_license":"Apache-2.0"}}
        self.assertIsNone(m.license_finding(r,"a"))
        r["summary"]["declared_license"]="All Rights Reserved"
        self.assertIn("not a legal conclusion",m.license_finding(r,"a")["summary"])
        r["summary"]={}
        self.assertIn("did not establish",m.license_finding(r,"a")["summary"])

    def test_pinned_helper_digests_are_sha256_values(self):
        for digest in m.HELPER_HASHES.values():
            self.assertRegex(digest,r"^[a-f0-9]{64}$")

    def test_guarded_helper_drift_is_rejected(self):
        left=self.path/"left"
        folder=left/"tools/agent";folder.mkdir(parents=True)
        path=folder/"jar_audit.py";path.write_text("safe",encoding="utf-8")
        expected={"jar_audit.py":hashlib.sha256(b"safe").hexdigest()}
        with patch.object(m,"BASE",left),patch.object(m,"HELPER_HASHES",expected):
            m.verify_toolchain()
            path.write_text("changed",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"helper differs"):m.verify_toolchain()

    def test_build_verifies_receipt_and_preserves_attribution(self):
        data=io.BytesIO()
        with zipfile.ZipFile(data,"w") as z:z.writestr("META-INF/MANIFEST.MF","Manifest-Version: 1.0\n")
        payload=data.getvalue();sha=hashlib.sha256(payload).hexdigest()
        self.file["sha512"]=hashlib.sha512(payload).hexdigest()
        jar=self.cache/"artifact.jar";jar.write_bytes(payload)
        item={"record_id":"excluded:000001","project_id":"Abcd1234","version_id":"Zyxw9876","version_number":"1","provider_license_id":"Apache-2.0","file":self.file}
        receipt={"record_id":item["record_id"],"name":"Fixture","project_id":item["project_id"],"version_id":item["version_id"],"version":"1","source_url":self.file["url"],"checksum_source":"https://api.modrinth.com/v2/version/Zyxw9876","sha256":sha,"sha512":self.file["sha512"],"size_bytes":len(payload),"path":jar.relative_to(BASE).as_posix(),"provider_project_license_id":"Apache-2.0","observed_at":"2026-12-14T00:00:00Z","audit_status":"unavailable","audit_error":"fixture","audit_path":None,"audit_sha256":None,"summary":{},"scope":"Provider project license Apache-2.0; no selection."}
        receiptpath=self.cache/"receipt.json";receiptpath.write_text(json.dumps(receipt),encoding="utf-8")
        (self.receipts/"excluded-000001.json").write_text(json.dumps({"receipt":receiptpath.relative_to(BASE).as_posix(),"sha256":sha,"version_id":"Zyxw9876"}),encoding="utf-8")
        original=m.core.license_review_finding
        with patch.object(m,"BASE",BASE),patch.object(m,"RECEIPTS",self.receipts),patch.object(m.core,"ROOT",BASE),patch.object(m.core,"CACHE",self.cache),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy):
            result=m.build([item],self.policy,self.identity)
            self.assertEqual("excluded_spdx_artifact_static_audit",result[0]["findings"][0]["field"])
            self.assertIn("Apache-2.0",result[0]["findings"][0]["scope"])
            self.assertEqual(2,len(result[0]["findings"]))
            receipt["provider_project_license_id"]="MIT";receiptpath.write_text(json.dumps(receipt),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"provider license mismatch"):m.build([item],self.policy,self.identity)
        self.assertIs(original,m.core.license_review_finding)

if __name__=="__main__":unittest.main()
