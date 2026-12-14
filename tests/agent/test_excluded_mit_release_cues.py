import io,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import excluded_mit_release_cues as m

class FakeResponse(io.BytesIO):
    def geturl(self):return "https://api.modrinth.com/v2/versions"

class FakeClient:
    def __init__(self,data):self.data=data;self.calls=0
    def open(self,*args,**kwargs):self.calls+=1;return FakeResponse(self.data)

class ExcludedCueTests(unittest.TestCase):
    def setUp(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/".tmp");self.cache=Path(self.temp.name)
        self.policy={"record_ids":set(),"sha256":set(),"reason":"fixture"}
        self.row={"record_id":"excluded:000001","sha256":"a"*64,"project":"Abcd1234","version":"Zyxw9876","sha512":"c"*128}
        self.identity={"excluded:000001":{"record_id":"excluded:000001","name":"Fixture","research_list":"excluded","source_link":"x","status":"in_progress"}}
        self.version={"id":"Zyxw9876","project_id":"Abcd1234","version_number":"1","changelog":"Fix crash. https://github.com/example/mod/issues/9","files":[{"hashes":{"sha512":"c"*128}}]}
    def tearDown(self):self.temp.cleanup()

    def test_lexical_cues_do_not_copy_notes_or_claim_a_defect(self):
        cached={"version":self.version,"request_url":"https://api.modrinth.com/v2/versions","observed_at":"2026-12-14T00:00:00Z"}
        (self.cache/"Zyxw9876.json").write_text(json.dumps(cached),encoding="utf-8")
        with patch.object(m.release,"CACHE",self.cache),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy):
            report,batch=m.build([self.row],self.identity,self.policy)
        self.assertEqual(1,report[0]["records_with_cues"])
        self.assertEqual(1,report[1]["categories"]["crash_or_hang"])
        self.assertNotIn("Fix crash",json.dumps(report))
        self.assertIn("unverified",batch[0]["findings"][0]["scope"])

    def test_rights_hold_prevents_cache_lookup(self):
        self.policy["record_ids"].add("excluded:000001")
        with patch.object(m.release,"cache_file") as cache,patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy):
            with self.assertRaises(m.artifact_rights.RightsHoldError):m.build([self.row],self.identity,self.policy)
            cache.assert_not_called()

    def test_mismatched_project_is_reported_and_never_linked(self):
        cached={"version":dict(self.version,project_id="Wrong000"),"request_url":"https://api.modrinth.com/v2/versions","observed_at":"2026-12-14T00:00:00Z"}
        (self.cache/"Zyxw9876.json").write_text(json.dumps(cached),encoding="utf-8")
        with patch.object(m.release,"CACHE",self.cache),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy):
            report,batch=m.build([self.row],self.identity,self.policy)
        self.assertEqual(1,report[0]["provider_mismatch"]);self.assertTrue(report[0]["scan_incomplete"]);self.assertEqual([],batch)

    def test_fetch_caches_only_requested_matching_provider_version(self):
        client=FakeClient(json.dumps([self.version]).encode())
        with patch.object(m.release,"CACHE",self.cache),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy):
            m.fetch([self.row],self.policy,client)
            m.fetch([self.row],self.policy,client)
        self.assertEqual(1,client.calls)
        self.assertEqual("Zyxw9876",json.loads((self.cache/"Zyxw9876.json").read_text(encoding="utf-8"))["version"]["id"])

    def test_fetch_rejects_unexpected_version_and_unsafe_redirect(self):
        client=FakeClient(b'[{"id":"Wrong000"}]')
        with patch.object(m.release,"CACHE",self.cache),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy):
            with self.assertRaisesRegex(ValueError,"unexpected"):m.fetch([self.row],self.policy,client)
        self.assertEqual([],list(self.cache.iterdir()))
        with self.assertRaisesRegex(ValueError,"unsafe"):
            m.SafeAPIRedirect().redirect_request(None,None,302,"",{},"https://evil.example/x")

    def test_oversized_provider_response_is_rejected(self):
        client=FakeClient(json.dumps([self.version]).encode())
        with patch.object(m.release,"CACHE",self.cache),patch.object(m.release,"MAX_RESPONSE",8),patch.object(m.artifact_rights,"load_current_policy",return_value=self.policy):
            with self.assertRaisesRegex(ValueError,"response too large"):m.fetch([self.row],self.policy,client)
        self.assertEqual([],list(self.cache.iterdir()))

    def test_changed_policy_aborts_before_network(self):
        changed={"record_ids":{"excluded:000001"},"sha256":set(),"reason":"fixture"};client=FakeClient(b"[]")
        with patch.object(m.release,"CACHE",self.cache),patch.object(m.artifact_rights,"load_current_policy",return_value=changed):
            with self.assertRaises(m.artifact_rights.RightsHoldError):m.fetch([self.row],self.policy,client)
        self.assertEqual(0,client.calls)

if __name__=="__main__":unittest.main()
