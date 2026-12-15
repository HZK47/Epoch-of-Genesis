import importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('modrinth_supplemental_queue',ROOT/'tools/agent/modrinth_supplemental_queue.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def item():return {'record_id':'manifest:000001','name':'Test','research_list':'manifest','source_link':'https://modrinth.com/mod/example-mod','project_id':None,'version_id':None,'lead_origin':'explicit_slug_lookup'}
def queued():return {'schema':'eog-modrinth-supplemental/v1','items':[item()]}


class Response:
    def __init__(self,url,value):self.url=url;self.raw=json.dumps(value).encode();self.at=0
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def geturl(self):return self.url
    def read(self,n):chunk=self.raw[self.at:self.at+n];self.at+=len(chunk);return chunk


class Opener:
    def __init__(self,project,versions):self.project=project;self.versions=versions;self.urls=[]
    def open(self,request,timeout):
        self.urls.append(request.full_url)
        return Response(request.full_url,self.versions if '/version?' in request.full_url else self.project)


class Tests(unittest.TestCase):
    def setUp(self):
        parent=ROOT/'.cache/agent';parent.mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='supplemental-test-',dir=parent);self.addCleanup(self.tmp.cleanup)
        p=patch.object(m,'STATE',Path(self.tmp.name)/'state');p.start();self.addCleanup(p.stop)

    def test_discovery_uses_exact_slug_and_exact_target_labels(self):
        it=item();project={'id':'AbCd1234','slug':'example-mod'}
        versions=[{'id':'ZyXw9876','project_id':'AbCd1234','game_versions':['1.21.1'],'loaders':['neoforge']},
                  {'id':'AbCd9876','project_id':'AbCd1234','game_versions':['1.20.1'],'loaders':['neoforge']}]
        client=Opener(project,versions); stored=[]
        with patch.object(m,'current_identity',return_value={'slug':'example-mod','policy':'p'}),patch.object(m.capture,'identity',return_value={'source_slug':'example-mod'}),patch.object(m.scheduler,'reserve_provider'),patch.object(m,'retain',side_effect=lambda *a:stored.append(a[3])):
            self.assertEqual(m.discover(it,client),('AbCd1234','ZyXw9876'))
        self.assertEqual(stored,['project_slug','version_list']);self.assertEqual(client.urls[0],'https://api.modrinth.com/v2/project/example-mod')

    def test_mismatched_project_or_version_is_not_accepted(self):
        it=item();client=Opener({'id':'AbCd1234','slug':'namesake'},[])
        with patch.object(m,'current_identity',return_value={'slug':'example-mod','policy':'p'}),patch.object(m.scheduler,'reserve_provider'),patch.object(m,'retain') as retain:
            with self.assertRaisesRegex(ValueError,'project_identity_mismatch'):m.discover(it,client)
            retain.assert_not_called()
        client=Opener({'id':'AbCd1234','slug':'example-mod'},[{'id':'ZyXw9876','project_id':'Else9876','game_versions':['1.21.1'],'loaders':['neoforge']}])
        with patch.object(m,'current_identity',return_value={'slug':'example-mod','policy':'p'}),patch.object(m.capture,'identity',return_value={}),patch.object(m.scheduler,'reserve_provider'),patch.object(m,'retain'):
            with self.assertRaisesRegex(ValueError,'no_target_version_candidate'):m.discover(it,client)

    def test_held_project_is_checked_before_retaining_provider_bytes(self):
        client=Opener({'id':'AbCd1234','slug':'example-mod'},[])
        with patch.object(m,'current_identity',return_value={'slug':'example-mod','policy':'p'}),patch.object(m.capture,'identity',side_effect=ValueError('rights_held')),patch.object(m.scheduler,'reserve_provider'),patch.object(m,'retain') as retain:
            with self.assertRaisesRegex(ValueError,'rights_held'):m.discover(item(),client)
            retain.assert_not_called()

    def test_403_and_429_are_deferred_not_failures(self):
        for code,reason in ((403,'provider_blocked'),(429,'provider_rate_limited')):
            class Blocked:
                def open(self,request,timeout):raise HTTPError(request.full_url,code,'blocked',{},None)
            with patch.object(m.scheduler,'reserve_provider'):
                with self.assertRaisesRegex(ValueError,reason):m.fetch('https://api.modrinth.com/v2/project/example-mod',lambda:None,Blocked())

    def test_identity_change_during_request_fails_closed(self):
        client=Opener({'id':'AbCd1234','slug':'example-mod'},[]); calls=[]
        def guard():
            calls.append(1)
            if len(calls)>=3:raise ValueError('record_identity_changed')
        with patch.object(m.scheduler,'reserve_provider'):
            with self.assertRaisesRegex(ValueError,'record_identity_changed'):m.fetch('https://api.modrinth.com/v2/project/example-mod',guard,client)

    def test_work_is_resumable_and_retries_only_transients(self):
        q=queued();calls=[]
        def call(_):
            calls.append(1)
            return {'status':'deferred','reason':'provider_unavailable'} if len(calls)==1 else {'status':'captured','record_id':'manifest:000001','project_id':'AbCd1234','version_id':'ZyXw9876'}
        self.assertEqual(m.work(q,call),'queue_exhausted');self.assertEqual(m.work(q,call),'queue_exhausted')
        self.assertEqual(len(calls),2);result=m.read(m.STATE/'results'/'manifest-000001.json')
        self.assertEqual([x['status'] for x in result['attempts']],['deferred','captured'])

    def test_untrusted_ids_and_source_urls_are_strict(self):
        self.assertEqual(m.cache_source('https://cdn.modrinth.com/data/AbCd1234/versions/ZyXw9876/test.jar'),('AbCd1234','ZyXw9876'))
        self.assertIsNone(m.cache_source('https://evil.example/data/AbCd1234/versions/ZyXw9876/test.jar'))
        q=queued();q['items'][0]['project_id']='../../bad';q['items'][0]['version_id']='ZyXw9876'
        with self.assertRaises(ValueError):m.validate(q)

    def test_prepare_preserves_changed_and_held_records(self):
        first=item();first['deferred_reason']='missing_provider_metadata';first.pop('lead_origin')
        second=dict(first,record_id='manifest:000002',name='Held')
        third=dict(first,record_id='manifest:000003',name='Changed')
        original={'schema':'eog-modrinth-source-queue/v1','items':[first,second,third]}
        source=Path(self.tmp.name)/'original.json';source.write_text(json.dumps(original),encoding='utf8')
        current=[{'record_id':first['record_id'],'name':'Test','research_list':'manifest','source_link':first['source_link']},
                 {'record_id':second['record_id'],'name':'Held','research_list':'manifest','source_link':second['source_link']},
                 {'record_id':third['record_id'],'name':'Changed again','research_list':'manifest','source_link':third['source_link']}]
        def rows(path):return current if path==m.RESEARCH else []
        with patch.object(m,'ORIGINAL',source),patch.object(m,'rows',side_effect=rows),patch.object(m.artifact_rights,'load_current_policy',return_value={}),patch.object(m.scheduler,'held_records',return_value=({'manifest:000002'},set())):
            result=m.queue()
        self.assertEqual([i['lead_origin'] for i in result['items']],['explicit_slug_lookup','rights_held','identity_changed'])

    def test_stop_is_observed(self):
        m.atomic(m.STATE/'stop.requested',{'requested':True})
        self.assertEqual(m.work(queued(),lambda _:self.fail('called despite stop')),'stopped')


if __name__=='__main__':unittest.main()
