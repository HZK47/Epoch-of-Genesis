import io, sys, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"tools/agent"))
import curseforge_gpl_candidates as m

class Response(io.BytesIO):
    status=200
    def __init__(self,data,url): super().__init__(data);self.url=url
    def geturl(self):return self.url
class Opener:
    def __init__(self,data,url):self.data=data;self.url=url
    def open(self,request,timeout):return Response(self.data,self.url)

class CandidateTests(unittest.TestCase):
    def test_fixed_four_ids_and_padded_cdn_paths(self):
        self.assertEqual(4,len(m.TARGETS))
        _,url,page=m.links(m.TARGETS["excluded:000602"])
        self.assertEqual("https://mediafilez.forgecdn.net/files/10291/36/colonies_at_war-0.4.3.jar",url)
        self.assertTrue(page.endswith("/files/10291036"))
    def test_unexpected_cdn_redirect_rejected(self):
        with self.assertRaisesRegex(ValueError,"redirect"):
            m.NoRedirect().redirect_request(None,None,302,"",{},"https://evil.invalid/file.jar")
    def test_hold_stops_before_network(self):
        policy={"record_ids":{"excluded:000430"},"sha256":set(),"reason":"fixture"}
        with patch.object(m.artifact_rights,"load_current_policy",return_value=policy),patch.object(m.urllib.request,"build_opener") as opener:
            with self.assertRaises(m.artifact_rights.RightsHoldError):m.initial_hash("excluded:000430",m.TARGETS["excluded:000430"])
            opener.assert_not_called()
    def test_size_and_url_mismatch_rejected(self):
        target=list(m.TARGETS["excluded:000430"]);target[5]=3
        _,url,_=m.links(target)
        policy={"record_ids":set(),"sha256":set(),"reason":"fixture"}
        with patch.object(m.artifact_rights,"load_current_policy",return_value=policy):
            with patch.object(m.urllib.request,"build_opener",return_value=Opener(b"abcd",url)):
                with self.assertRaisesRegex(ValueError,"size"):m.initial_hash("excluded:000430",target)
            with patch.object(m.urllib.request,"build_opener",return_value=Opener(b"abc","https://evil.invalid/file")):
                with self.assertRaisesRegex(ValueError,"identity"):m.initial_hash("excluded:000430",target)
    def test_hash_alias_hold_after_download(self):
        import hashlib
        target=list(m.TARGETS["excluded:000430"]);target[5]=3
        _,url,_=m.links(target)
        policy={"record_ids":set(),"sha256":{hashlib.sha256(b"abc").hexdigest()},"reason":"fixture"}
        with patch.object(m.artifact_rights,"load_current_policy",return_value=policy),patch.object(m.urllib.request,"build_opener",return_value=Opener(b"abc",url)):
            with self.assertRaises(m.artifact_rights.RightsHoldError):m.initial_hash("excluded:000430",target)

if __name__=="__main__":unittest.main()
