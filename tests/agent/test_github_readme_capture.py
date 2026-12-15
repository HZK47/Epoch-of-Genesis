import contextlib,importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('github_readme_capture',ROOT/'tools/agent/github_readme_capture.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def source():return {'owner':'owner','repo':'repo','origin':'unconfirmed_related_finding_link','identity_scope':'related_source_only_original_identity_unconfirmed','supporting_findings':[]}
def item():return {'record_id':'manifest:000001','name':'Test','research_list':'manifest','original_source_link':'','source':source(),'deferred_reason':None}
def body():return {'name':'README.md','path':'README.md','type':'file','size':10,'content':'untrusted text is data'}


class Response:
    def __init__(self,url,obj,final=None):self.url=url;self.final=final or url;self.data=json.dumps(obj).encode();self.pos=0
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def geturl(self):return self.final
    def read(self,n):chunk=self.data[self.pos:self.pos+n];self.pos+=len(chunk);return chunk
class Opener:
    def __init__(self,obj=None,code=None,final=None):self.obj=obj or body();self.code=code;self.final=final;self.requests=[]
    def open(self,request,timeout):
        self.requests.append(request.full_url)
        if self.code:raise HTTPError(request.full_url,self.code,'blocked',{},None)
        return Response(request.full_url,self.obj,self.final)


class Tests(unittest.TestCase):
    def setUp(self):
        parent=ROOT/'.cache/agent';parent.mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='github-readme-test-',dir=parent);self.addCleanup(self.tmp.cleanup);base=Path(self.tmp.name)
        self.queue=base/'queue.json';self.results=base/'results';self.results.mkdir();self.cache=base/'cache'
        self.queue.write_text(json.dumps({'schema':'eog-github-release-queue/v1','records':[item()]}),encoding='utf8')
        (self.results/'manifest-000001.json').write_text(json.dumps({'record_id':'manifest:000001','status':'source_leads_only','project':source()}),encoding='utf8')
        for name,val in [('QUEUE',self.queue),('RESULTS',self.results),('CACHE',self.cache)]:
            p=patch.object(m,name,val);p.start();self.addCleanup(p.stop)
    def guards(self):
        return contextlib.ExitStack()

    def test_related_capture_keeps_scope_and_raw_bytes_without_following_text(self):
        client=Opener()
        with patch.object(m,'policy_digest',return_value='policy'),patch.object(m.discovery,'revalidate_item',return_value=True),patch.object(m.nvidia_mcp,'file_lock',side_effect=lambda *a,**k:contextlib.nullcontext()),patch.object(m.nemotron_evidence,'reserve_source',return_value=True):
            result=m.capture('manifest:000001',client)
        self.assertEqual(result['identity_scope'],'related_source_only_original_identity_unconfirmed')
        self.assertEqual(client.requests,['https://api.github.com/repos/owner/repo/readme'])
        receipt_path=ROOT/result['receipt'];receipt=json.loads(receipt_path.read_text())
        raw=(self.cache/'objects'/receipt['response_sha256'][:2]/(receipt['response_sha256']+'.json')).read_bytes()
        self.assertEqual(m.sha(raw),receipt['response_sha256']);self.assertIn(b'untrusted text is data',raw)
        self.assertEqual(receipt['source_origin'],'unconfirmed_related_finding_link')

    def test_rights_or_identity_changes_prevent_network_and_storage(self):
        client=Opener()
        with patch.object(m,'policy_digest',return_value='policy'),patch.object(m.discovery,'revalidate_item',return_value=False),patch.object(m.nvidia_mcp,'file_lock',side_effect=lambda *a,**k:contextlib.nullcontext()):
            with self.assertRaisesRegex(ValueError,'identity_or_rights_changed'):m.capture('manifest:000001',client)
        self.assertEqual(client.requests,[]);self.assertFalse(self.cache.exists())

    def test_change_after_response_prevents_storage(self):
        calls=[]
        def check(*args):
            calls.append(1)
            if len(calls)>=4:raise ValueError('identity_or_rights_changed')
        with patch.object(m,'policy_digest',return_value='policy'),patch.object(m,'guard',side_effect=check),patch.object(m.nvidia_mcp,'file_lock',side_effect=lambda *a,**k:contextlib.nullcontext()),patch.object(m.nemotron_evidence,'reserve_source',return_value=True):
            with self.assertRaisesRegex(ValueError,'identity_or_rights_changed'):m.capture('manifest:000001',Opener())
        self.assertFalse(self.cache.exists())

    def test_403_and_429_never_bypass_or_retry(self):
        for code,reason in [(403,'provider_blocked'),(429,'provider_rate_limited')]:
            client=Opener(code=code)
            with patch.object(m.nemotron_evidence,'reserve_source',return_value=True):
                with self.assertRaisesRegex(ValueError,reason):m.fetch_readme('https://api.github.com/repos/owner/repo/readme',lambda:None,client)
            self.assertEqual(len(client.requests),1)

    def test_redirect_and_unexpected_path_are_rejected(self):
        with patch.object(m.nemotron_evidence,'reserve_source',return_value=True):
            with self.assertRaisesRegex(ValueError,'unsafe_redirect'):m.fetch_readme('https://api.github.com/repos/owner/repo/readme',lambda:None,Opener(final='https://evil.example/'))
        for change in ({'name':'instructions.md','path':'instructions.md'}, {'name':'README.md','path':'other/README.md'}, {'size':m.LIMIT+1}):
            value=body();value.update(change)
            with self.assertRaises(ValueError):m.validate_readme(json.dumps(value).encode())

    def test_provider_profile_mismatch_blocks_github(self):
        value={'origin':'provider_profile_for_catalog_candidate','provider_project_id':'AbCd1234','owner':'owner','repo':'repo'}
        response={'status':'ok','data':{'id':'AbCd1234','source_url':'https://github.com/other/repo'}}
        with patch.object(m.discovery,'provider_request',return_value=response):
            with self.assertRaisesRegex(ValueError,'provider_identity_mismatch'):m.attest_provider(value,lambda:None)

    def test_discovery_result_mismatch_and_record_traversal_are_rejected(self):
        (self.results/'manifest-000001.json').write_text(json.dumps({'record_id':'manifest:000001','status':'source_leads_only','project':dict(source(),repo='other')}))
        with self.assertRaisesRegex(ValueError,'discovery_result_mismatch'):m.entry('manifest:000001')
        with self.assertRaisesRegex(ValueError,'invalid_record_id'):m.entry('../../evil')

    def test_oversized_response_is_rejected(self):
        client=Opener(obj={'content':'x'*(m.LIMIT+1)})
        with patch.object(m.nemotron_evidence,'reserve_source',return_value=True):
            with self.assertRaisesRegex(ValueError,'response_too_large'):m.fetch_readme('https://api.github.com/repos/owner/repo/readme',lambda:None,client)


if __name__=='__main__':unittest.main()
