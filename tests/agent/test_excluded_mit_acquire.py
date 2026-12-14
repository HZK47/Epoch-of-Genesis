import hashlib,io,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import excluded_mit_acquire as m

class Response(io.BytesIO):
    def geturl(self):return "https://cdn.modrinth.com/data/Abcd1234/versions/Zyxw9876/file.jar"

class Client:
    def __init__(self,data):self.data=data;self.calls=0
    def open(self,*args,**kwargs):self.calls+=1;return Response(self.data)

class AcquireTests(unittest.TestCase):
    def setUp(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/".tmp")
        self.path=Path(self.temp.name)
        self.policy={"record_ids":set(),"sha256":set(),"reason":"fixture"}
        self.file={"filename":"file.jar","url":"https://cdn.modrinth.com/data/Abcd1234/versions/Zyxw9876/file.jar","primary":True,"sha512":"c"*128}
        self.item={"record_id":"excluded:000001","project_id":"Abcd1234","version_id":"Zyxw9876","version_number":"1","file":self.file}
        self.identity={"excluded:000001":{"record_id":"excluded:000001","name":"Fixture","research_list":"excluded","source_link":"https://modrinth.com/mod/fixture","status":"in_progress"}}
    def tearDown(self):self.temp.cleanup()

    def test_selection_skips_held_projects_hashes_and_non_mit(self):
        row={"record_id":"excluded:000001","status":"ok","project_id":"Abcd1234","profile":{"id":"Abcd1234","license_id":"MIT"},"versions":[{"id":"Zyxw9876","version_number":"1","loaders":["neoforge"],"game_versions":["1.21.1"],"files":[self.file]}]}
        with patch.object(m,"RECEIPTS",self.path/"receipts"):
            self.assertEqual(1,len(m.select([row],self.policy,set(),set(),self.identity,set(),cache=self.path)))
            self.assertEqual([],m.select([row],self.policy,{"Abcd1234"},set(),self.identity,set(),cache=self.path))
            self.assertEqual([],m.select([row],self.policy,set(),{"c"*128},self.identity,set(),cache=self.path))
            self.assertEqual([],m.select([row],self.policy,set(),set(),self.identity,{"excluded:000001"},cache=self.path))
            self.assertEqual([],m.select([dict(row,profile={"id":"Abcd1234","license_id":"LicenseRef-All-Rights-Reserved"})],self.policy,set(),set(),self.identity,set(),cache=self.path))

    def test_provider_identity_file_hash_and_size_must_match(self):
        data={"id":"Zyxw9876","project_id":"Abcd1234","version_number":"1","loaders":["neoforge"],"game_versions":["1.21.1"],"files":[{"filename":"file.jar","url":self.file["url"],"primary":True,"hashes":{"sha512":"c"*128},"size":12}]}
        self.assertEqual(12,m.verify_provider(self.item,data))
        self.file["filename"]="file name.jar"
        normalized=dict(data,files=[dict(data["files"][0],filename="file  name.jar")])
        self.assertEqual(12,m.verify_provider(self.item,normalized))
        self.file["filename"]="file.jar"
        for bad in (dict(data,project_id="Other000"),dict(data,id="Other000"),dict(data,version_number="2"),dict(data,files=[dict(data["files"][0],size=m.MAX_FILE+1)])):
            with self.assertRaises(ValueError):m.verify_provider(self.item,bad)

    def zip_bytes(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:z.writestr("META-INF/MANIFEST.MF","Manifest-Version: 1.0\n")
        return buf.getvalue()

    def test_download_checks_provider_hash_before_storing(self):
        content=self.zip_bytes();self.file["sha512"]=hashlib.sha512(content).hexdigest()
        with patch.object(m,"CACHE",self.path/"artifacts"),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy):
            path,sha,size=m.download(self.item,len(content),self.policy,set(),set(),Client(content))
            self.assertEqual(hashlib.sha256(content).hexdigest(),sha);self.assertEqual(len(content),size);self.assertTrue(path.is_file())
        self.file["sha512"]="c"*128
        with patch.object(m,"CACHE",self.path/"bad"),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy):
            with self.assertRaisesRegex(ValueError,"SHA-512 mismatch"):m.download(self.item,len(content),self.policy,set(),set(),Client(content))
            self.assertEqual([],list((self.path/"bad").iterdir()))

    def test_hold_and_changed_policy_stop_download_or_inspection(self):
        content=self.zip_bytes();self.file["sha512"]=hashlib.sha512(content).hexdigest()
        held={"record_ids":{"excluded:000001"},"sha256":set(),"reason":"fixture"}
        client=Client(content)
        with patch.object(m,"CACHE",self.path/"held"):
            with self.assertRaises(m.artifact_rights.RightsHoldError):m.download(self.item,len(content),held,set(),set(),client)
        self.assertEqual(0,client.calls)
        with patch.object(m,"CACHE",self.path/"heldalias"):
            with self.assertRaises(m.artifact_rights.RightsHoldError):m.download(self.item,len(content),self.policy,{"Abcd1234"},set(),client)
            with self.assertRaises(m.artifact_rights.RightsHoldError):m.download(self.item,len(content),self.policy,set(),{self.file["sha512"]},client)
        self.assertEqual(0,client.calls)
        with patch.object(m,"CACHE",self.path/"changed"),patch.object(m.artifact_rights,"load_current_policy",return_value=held):
            with self.assertRaisesRegex(ValueError,"policy changed"):m.download(self.item,len(content),self.policy,set(),set(),Client(content))
            self.assertEqual([],list((self.path/"changed").iterdir()))

    def test_redirect_outside_official_cdn_is_rejected(self):
        handler=m.SafeRedirect()
        with self.assertRaisesRegex(ValueError,"unsafe"):
            handler.redirect_request(None,None,302,"",{}, "https://evil.example/a.jar")

    def test_batch_limit_counts_unavailable_attempts(self):
        second=dict(self.item,record_id="excluded:000002")
        with patch.object(m,"RECEIPTS",self.path/"receipts"),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy),patch.object(m.discovery,"get_json",return_value=(None,"HTTP 404")) as request:
            m.fetch([self.item,second],self.policy,set(),set(),self.identity,1)
        self.assertEqual(1,request.call_count)

    def test_expanded_audit_preserves_original_and_replaces_receipt_atomically(self):
        cache=self.path/"cache";cache.mkdir();receipts=self.path/"receipts";receipts.mkdir()
        jar=cache/"sample.jar";jar.write_bytes(b"fixture")
        digest=hashlib.sha256(b"fixture").hexdigest()
        previous=cache/"original.audit.json";previous.write_text("original",encoding="utf-8")
        receipt={"record_id":"excluded:000001","sha256":digest,"path":"cache/sample.jar","source_url":self.file["url"],"audit_status":"partial","summary":{"class_scan":{"skipped_due_to_limits":2},"audit_errors":[]},"audit_path":"cache/original.audit.json","audit_sha256":"a"*64}
        receiptpath=cache/"receipt.json";receiptpath.write_text(json.dumps(receipt),encoding="utf-8")
        marker=receipts/"excluded-000001.json";marker.write_text(json.dumps({"receipt":"cache/receipt.json"}),encoding="utf-8")
        audit={"artifact":{"sha256":digest},"loader_metadata":{},"archive":{"entries":1},"counts":{},"indicators":{},"errors":[],"class_scan":{"skipped_due_to_limits":0}}
        with patch.object(m,"ROOT",self.path),patch.object(m,"CACHE",cache),patch.object(m,"RECEIPTS",receipts),patch.object(m,"build"),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy),patch.object(m.jar_audit,"inspect",return_value=audit):
            m.expand_audits([self.item],self.policy,self.identity,1)
        result=json.loads(receiptpath.read_text(encoding="utf-8"))
        self.assertEqual("complete",result["audit_status"])
        self.assertEqual("cache/original.audit.json",result["previous_audit_path"])
        self.assertEqual("original",previous.read_text(encoding="utf-8"))
        self.assertTrue((self.path/result["audit_path"]).is_file())

    def test_expanded_audit_refuses_changed_policy_before_inspection(self):
        cache=self.path/"cache";cache.mkdir();receipts=self.path/"receipts";receipts.mkdir()
        receipt={"record_id":"excluded:000001","sha256":"a"*64,"audit_status":"partial","summary":{"class_scan":{"skipped_due_to_limits":1}}}
        (cache/"receipt.json").write_text(json.dumps(receipt),encoding="utf-8")
        (receipts/"excluded-000001.json").write_text(json.dumps({"receipt":"cache/receipt.json"}),encoding="utf-8")
        held={"record_ids":{"excluded:000001"},"sha256":set(),"reason":"fixture"}
        with patch.object(m,"ROOT",self.path),patch.object(m,"CACHE",cache),patch.object(m,"RECEIPTS",receipts),patch.object(m.artifact_rights,"load_current_policy",return_value=held),patch.object(m.jar_audit,"inspect") as inspect:
            with self.assertRaises(m.artifact_rights.RightsHoldError):m.expand_audits([self.item],self.policy,self.identity,1)
            inspect.assert_not_called()

    def test_license_labels_are_flagged_without_legal_conclusions(self):
        receipt={"source_url":self.file["url"],"observed_at":"2026-12-14T00:00:00Z","summary":{"declared_license":"MIT"}}
        self.assertIsNone(m.license_review_finding(receipt,"a"))
        receipt["summary"]["declared_license"]="MIT (CODE) AND CC-BY-NC-4.0 (ASSETS)"
        out=m.license_review_finding(receipt,"a")
        self.assertIn("not a legal conclusion",out["summary"])
        receipt["summary"]={}
        self.assertIn("did not establish",m.license_review_finding(receipt,"a")["summary"])

    def test_previous_audit_chain_requires_digest_and_improved_coverage(self):
        cache=self.path/"cache";cache.mkdir()
        original={"artifact":{"sha256":"a"*64},"class_scan":{"skipped_due_to_limits":2}}
        data=json.dumps(original).encode()
        old=cache/"old.json";old.write_bytes(data)
        receipt={"previous_audit_path":"cache/old.json","previous_audit_sha256":hashlib.sha256(data).hexdigest(),"sha256":"a"*64,"summary":{"class_scan":{"skipped_due_to_limits":0}}}
        with patch.object(m,"ROOT",self.path),patch.object(m,"CACHE",cache):
            m.validate_previous_audit(receipt)
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                m.validate_previous_audit(dict(receipt,previous_audit_sha256="0"*64))
            with self.assertRaisesRegex(ValueError,"did not improve"):
                m.validate_previous_audit(dict(receipt,summary={"class_scan":{"skipped_due_to_limits":2}}))

    def test_receipt_source_tampering_is_rejected(self):
        cache=self.path/"cache";cache.mkdir();receipts=self.path/"receipts";receipts.mkdir()
        content=self.zip_bytes();digest=hashlib.sha256(content).hexdigest()
        jar=cache/"a.jar";jar.write_bytes(content)
        receipt={"record_id":"excluded:000001","project_id":"Abcd1234","version_id":"Zyxw9876","version":"1","sha256":digest,"sha512":self.file["sha512"],"source_url":"https://evil.example/a.jar","checksum_source":"https://api.modrinth.com/v2/version/Zyxw9876","name":"Fixture","path":"cache/a.jar","size_bytes":len(content),"audit_status":"unavailable","summary":{},"audit_path":None,"audit_sha256":None}
        (cache/"a.json").write_text(json.dumps(receipt),encoding="utf-8")
        (receipts/"excluded-000001.json").write_text(json.dumps({"receipt":"cache/a.json","sha256":digest,"version_id":"Zyxw9876"}),encoding="utf-8")
        with patch.object(m,"ROOT",self.path),patch.object(m,"CACHE",cache),patch.object(m,"RECEIPTS",receipts),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy):
            with self.assertRaisesRegex(ValueError,"receipt identity mismatch"):m.build([self.item],self.policy,self.identity)

if __name__=="__main__":unittest.main()
