import json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import excluded_project_discovery as m

class Tests(unittest.TestCase):
    def test_selection_skips_held_slugs_and_already_profiled(self):
        records=[
            {'record_id':'manifest:000001','research_list':'manifest','source_link':'https://modrinth.com/mod/held','findings':[]},
            {'record_id':'excluded:000001','research_list':'excluded','source_link':'https://modrinth.com/mod/held','findings':[]},
            {'record_id':'excluded:000002','research_list':'excluded','source_link':'https://modrinth.com/mod/good','findings':[]},
            {'record_id':'excluded:000003','research_list':'excluded','source_link':'https://modrinth.com/mod/profiled','findings':[{'field':'provider_project_discovery_profile'}]},
            {'record_id':'excluded:000004','research_list':'excluded','source_link':'https://evil.example/mod/good','findings':[]},
        ]
        rows=m.select(records,{'record_ids':{'manifest:000001'},'sha256':set()})
        self.assertEqual(['excluded:000002'],[r['record_id'] for r,s in rows])
    def test_unknown_held_projects_fail_closed(self):
        with self.assertRaisesRegex(ValueError,'incomplete'):
            m.held_projects([],{'record_ids':{'manifest:000001'}})
    def test_prior_held_alias_identity_and_ambiguity(self):
        record={'record_id':'excluded:000001','source_link':'https://modrinth.com/mod/held','findings':[{'field':'provider_excluded_candidate_metadata','source_url':'https://api.modrinth.com/v2/project/held/version?x=1','summary':'Provider project ID Abcd1234, version x'}]}
        policy={'record_ids':{'excluded:000001'}}
        self.assertEqual({'Abcd1234'},m.held_projects([],policy,[record]))
        record['findings'][0]['summary']+=' and project ID Zyxw9876'
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            m.held_projects([],policy,[record])
    def test_known_same_hash_alias_project_is_also_denied(self):
        held={'record_id':'manifest:000001','sha256':'a'*64,'source_url':'https://api.modrinth.com/maven/maven/modrinth/Abcd1234/Zyxw9876/x.jar'}
        alias={'record_id':'excluded:000002','sha256':'a'*64,'source_url':'https://api.modrinth.com/maven/maven/modrinth/Wxyz5678/Zyxw9875/x.jar'}
        policy={'record_ids':{'manifest:000001'},'sha256':{'a'*64}}
        self.assertEqual({'Abcd1234','Wxyz5678'},m.held_projects([held,alias],policy))
    def test_alias_identifier_is_not_retrieved(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
            cache=Path(d)
            m.save(cache,'checks','alias',{'status':'ok','project_id':'Abcd1234'})
            m.save(cache,'checks','safe',{'status':'ok','project_id':'Zyxw9876'})
            rows=[({},'alias'),({},'safe')]
            self.assertEqual({'Zyxw9876'},m.allowed_projects(cache,rows,{'Abcd1234'}))
    def test_version_listing_keeps_only_provider_hashes_and_rejects_other_hosts(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
            cache=Path(d); pid='Abcd1234'
            response=[{'id':'Zyxw9876','project_id':pid,'version_number':'1','date_published':'2026-01-01','loaders':['neoforge'],'game_versions':['1.21.1'],'files':[
                {'filename':'good.jar','url':'https://cdn.modrinth.com/data/Abcd1234/versions/Zyxw9876/good.jar','hashes':{'sha512':'a'*128},'primary':True},
                {'filename':'bad.jar','url':'https://evil.example/x','hashes':{'sha512':'b'*128},'primary':True}]}]
            with patch.object(m,'get_json',return_value=(response,None)):
                m.version_one(cache,pid)
            item=m.read(cache,'versions',pid)
            self.assertEqual(1,item['total']); self.assertEqual(['good.jar'],[f['filename'] for f in item['versions'][0]['files']])
            self.assertNotIn('sha256',json.dumps(item))
    def test_filter_mismatch_is_not_silently_accepted(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
            response=[{'id':'Zyxw9876','project_id':'Abcd1234','loaders':['fabric'],'game_versions':['1.21.1'],'files':[]}]
            with patch.object(m,'get_json',return_value=(response,None)):
                with self.assertRaisesRegex(ValueError,'filter inconsistency'):
                    m.version_one(Path(d),'Abcd1234')
    def test_bulk_dependencies_are_version_and_project_matched(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
            cache=Path(d); pid='Abcd1234'; vid='Zyxw9876'
            m.save(cache,'versions',pid,{'status':'ok','versions':[{'id':vid}]})
            detail={'id':vid,'project_id':pid,'loaders':['neoforge'],'game_versions':['1.21.1'],'dependencies':[{'project_id':'Abcd9876','version_id':None,'dependency_type':'required'}]}
            with patch.object(m,'get_json',return_value=([detail],None)):
                m.fetch_details(cache,{pid})
            self.assertEqual('required',m.read(cache,'details',vid)['dependencies'][0]['dependency_type'])
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
            cache=Path(d); m.save(cache,'versions',pid,{'status':'ok','versions':[{'id':vid}]})
            bad=dict(detail,project_id='Wrong000')
            with patch.object(m,'get_json',return_value=([bad],None)):
                with self.assertRaisesRegex(ValueError,'identity'):
                    m.fetch_details(cache,{pid})
            self.assertIsNone(m.read(cache,'details',vid))
    def test_zero_versions_stays_successful_lead_not_failure(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        record={'record_id':'excluded:000001','name':'Fixture','research_list':'excluded','source_link':'https://modrinth.com/mod/fixture','status':'in_progress','findings':[]}
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
            cache=Path(d); pid='Abcd1234'
            m.save(cache,'checks','fixture',{'status':'ok','project_id':pid})
            p=m.profiles.profile({'id':pid,'description':'fixture'})
            m.save(cache,'projects',pid,{'profile':p,'observed_at':'2026-12-14T00:00:00Z','request_url':'https://api.modrinth.com/v2/projects'})
            m.save(cache,'versions',pid,{'status':'ok','total':0,'versions':[],'observed_at':'2026-12-14T00:00:00Z','request_url':'https://api.modrinth.com/v2/project/Abcd1234/version'})
            report,batch=m.build(cache,[(record,'fixture')],set())
            self.assertEqual(1,report[0]['version_ok'])
            self.assertEqual('in_progress',batch[0]['status'])
            self.assertIn('not mod-level research failure',batch[0]['findings'][1]['scope'])
if __name__=='__main__':unittest.main()
