import json,os,subprocess,sys,tempfile,time,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/agent'))
from unittest.mock import patch
import nemotron_terminal_receipt as t
import nemotron_rights_prefilter as rights
import nemotron_rights_state_gate as state_gate


class Tests(unittest.TestCase):
    def setUp(self):
        base=t.PROJECT_ROOT/'.tmp';base.mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='terminal-test-',dir=base);self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        gate_patch=patch.object(state_gate,'PATH',self.root/'rights-state.lock');gate_patch.start();self.addCleanup(gate_patch.stop)
        self.p=t.paths(self.root);self.p['run'].mkdir(parents=True);self.p['results'].mkdir();self.p['scheduler'].parent.mkdir(parents=True);self.p['scheduler'].write_text('# fixture\n')
        docs=self.root/'docs/research';docs.mkdir(parents=True);self.docs=docs
        self.policy={'schema':'eog-artifact-rights-hold/v1','reason':'fixture','record_ids':['manifest:000002'],'sha256':['a'*64],'sources':['https://modrinth.com/mod/held-mod']}
        self.rows=[self.row(1,'https://modrinth.com/mod/good-mod'),self.row(2,'https://modrinth.com/mod/held-mod'),self.row(3,'https://modrinth.com/mod/alias-mod'),self.row(4,'')]
        self.write_json(docs/'artifact-rights-hold.json',self.policy)
        self.write_jsonl(docs/'artifact-catalog.jsonl',[{'record_id':'manifest:000002','sha256':'a'*64,'source_url':'https://cdn.modrinth.com/data/AbCd1234/versions/ZyXw9876/a.jar'},
                                                        {'record_id':'manifest:000003','sha256':'a'*64,'source_url':'https://cdn.modrinth.com/data/AbCd1234/versions/ZyXw9876/a.jar'},
                                                        {'record_id':'manifest:000001','sha256':'b'*64,'source_url':'https://cdn.modrinth.com/data/Good1234/versions/ZyXw9876/a.jar'}])
        self.write_jsonl(docs/'artifact-acquisition-backlog.jsonl',[]);self.write_jsonl(docs/'research-findings.jsonl',self.rows)
        self.write_json(self.p['queue'],{'records':[{k:r[k] for k in ('record_id','name','research_list','source_link')} for r in self.rows]})
        for row in self.rows:
            path=self.p['results']/(row['record_id'].replace(':','-')+'.json')
            # Held and ambiguous bytes are intentionally malformed to prove no parsing.
            path.write_bytes(json.dumps({'record_id':row['record_id'],'status':'needs_source_or_artifact'}).encode() if row['record_id']=='manifest:000001' else b'held or unverified opaque bytes')

    def row(self,n,link):return {'record_id':f'manifest:{n:06}','name':f'Mod {n}','research_list':'manifest','source_link':link,'findings':[]}
    def write_json(self,path,value):path.write_text(json.dumps(value),encoding='utf8')
    def write_jsonl(self,path,values):path.write_text(''.join(json.dumps(x)+'\n' for x in values),encoding='utf8')
    def ready(self):
        start=t.begin_run(self.root);self.write_json(self.p['progress'],{'schema':'eog-nemotron-progress/v1','state':'run_completed','mode':'enrich','run_kind':'full','run_id':start['run_id'],'queue_sha256':t.queue_sha256(self.root),'queue_size':len(self.rows),'all_planned_phases_completed':True,'updated_at':t.utc()})
        return start
    def completed(self):start=self.ready();t.write_control_marker(start['run_id'],self.root);t.finish_run(start['run_id'],self.root);return start

    def test_held_and_unverified_results_are_never_opened(self):
        self.ready();real=t.bounded
        def guarded(root,path,limit):
            if Path(path).parent==self.p['results'] and Path(path).name!='manifest-000001.json':self.fail('held or unverified result opened')
            return real(root,path,limit)
        with patch.object(t,'bounded',side_effect=guarded):
            start=t.parse(real(self.root,self.p['start'],t.MAX_META));t.write_control_marker(start['run_id'],self.root);t.finish_run(start['run_id'],self.root);receipt,entries=t.verify_run(self.root)
        self.assertEqual([x['status'] for x in entries],['allowed','held','held','unverified'])
        self.assertEqual((receipt['allowed_count'],receipt['held_count'],receipt['unverified_count']),(1,2,1))
        self.assertTrue(all(x['sha256'] is None for x in entries[1:]))
        self.assertEqual(entries[0]['item_provenance'],'legacy_unbound')

    def test_new_result_binding_is_exact_legacy_is_not_rewritten(self):
        start=self.ready();result=self.p['results']/'manifest-000001.json';before=result.read_bytes();sha=t.digest(before)
        t.write_result_binding('manifest:000001',sha,self.root)
        # Binding uses an already-known in-memory SHA; it does not open a held result.
        t.write_result_binding('manifest:000002','a'*64,self.root)
        self.assertEqual(result.read_bytes(),before)
        t.write_control_marker(start['run_id'],self.root);t.finish_run(start['run_id'],self.root);_,entries=t.verify_run(self.root)
        self.assertEqual(entries[0]['item_provenance'],'bound');self.assertTrue(entries[0]['binding_sha256'])
        self.assertEqual(entries[1]['item_provenance'],'not_read')

    def test_mismatched_item_binding_is_legacy_and_result_not_deleted(self):
        self.ready();result=self.p['results']/'manifest-000001.json';before=result.read_bytes();t.write_result_binding('manifest:000001',t.digest(before),self.root)
        binding=self.p['bindings']/'manifest-000001.json';data=json.loads(binding.read_text());data['item_identity_sha256']='f'*64;self.write_json(binding,data)
        _,entries=t.inventory(self.root);self.assertEqual(entries[0]['item_provenance'],'legacy_unbound');self.assertEqual(result.read_bytes(),before)

    def test_phase_boundary_or_missing_receipt_never_finishes(self):
        start=t.begin_run(self.root)
        self.write_json(self.p['progress'],{'schema':'eog-nemotron-progress/v1','state':'queue_exhausted','run_id':start['run_id']})
        with self.assertRaises(ValueError):t.write_control_marker(start['run_id'],self.root)
        with self.assertRaises(ValueError):t.finish_run(start['run_id'],self.root)
        with self.assertRaises(ValueError):t.verify_run(self.root)

    def test_new_run_and_retry_only_invalidate_prior_marker(self):
        self.completed();retry=t.begin_run(self.root,'retry_only');self.assertFalse(self.p['complete'].exists());self.assertFalse(self.p['control'].exists())
        with self.assertRaisesRegex(ValueError,'invalid_run_start'):t.write_control_marker(retry['run_id'],self.root)

    def test_bound_inputs_cannot_change(self):
        for target in ('result','queue','progress','scheduler','policy'):
            with self.subTest(target=target):
                self.completed() if not self.p['complete'].exists() else None
                path={'result':self.p['results']/'manifest-000001.json','queue':self.p['queue'],'progress':self.p['progress'],'scheduler':self.p['scheduler'],'policy':self.docs/'artifact-rights-hold.json'}[target]
                original=path.read_bytes();path.write_bytes(original+b' ')
                with self.assertRaises(ValueError):t.verify_run(self.root)
                path.write_bytes(original);self.p['complete'].unlink();self.p['control'].unlink()

    def test_extra_missing_and_malformed_allowed_results_fail(self):
        self.ready();start=t.parse(self.p['start'].read_bytes());t.write_control_marker(start['run_id'],self.root);extra=self.p['results']/'manifest-999999.json';extra.write_text('{}')
        with self.assertRaisesRegex(ValueError,'result_inventory_mismatch'):t.finish_run(start['run_id'],self.root)
        extra.unlink();allowed=self.p['results']/'manifest-000001.json';allowed.unlink()
        with self.assertRaisesRegex(ValueError,'result_inventory_mismatch'):t.finish_run(start['run_id'],self.root)
        allowed.write_text('{"record_id":"manifest:000001","record_id":"manifest:000001"}')
        with self.assertRaisesRegex(ValueError,'duplicate_json_key'):t.finish_run(start['run_id'],self.root)

    def test_same_size_same_mtime_policy_input_change_is_detected_before_read(self):
        snapshot=rights.metadata(self.root);path=self.docs/'artifact-catalog.jsonl';before=path.stat();raw=path.read_bytes()
        altered=raw.replace(b'alias-mod',b'other-mod') if b'alias-mod' in raw else raw.replace(b'AbCd1234',b'AbCd9999')
        self.assertEqual(len(raw),len(altered));path.write_bytes(altered);os.utime(path,ns=(before.st_atime_ns,before.st_mtime_ns))
        with self.assertRaisesRegex(ValueError,'rights_inputs_changed'):rights.check_unchanged(self.root,snapshot)

    @unittest.skipUnless(os.name=='nt','Windows exclusive metadata sharing')
    def test_guard_prevents_metadata_write_and_checks_are_lightweight(self):
        self.rows[0]['padding']='x'*(20*1024*1024);self.write_jsonl(self.docs/'research-findings.jsonl',self.rows)
        with rights.guarded_metadata(self.root) as snapshot:
            with self.assertRaises(OSError):self.docs.joinpath('research-findings.jsonl').write_text('attempted change')
            started=time.monotonic()
            for _ in range(100):rights.check_unchanged(self.root,snapshot)
            print('100_guard_checks_seconds={:.3f}'.format(time.monotonic()-started))

    def test_missing_identity_and_project_ambiguity_deferred(self):
        # Add another distinct provider project to an otherwise explicit record.
        path=self.docs/'artifact-catalog.jsonl';rows=[json.loads(line) for line in path.read_text().splitlines()]
        rows.extend([{'record_id':'manifest:000001','sha256':'b'*64,'source_url':'https://cdn.modrinth.com/data/AbCd1111/versions/ZyXw9876/a.jar'},
                     {'record_id':'manifest:000001','sha256':'c'*64,'source_url':'https://cdn.modrinth.com/data/AbCd2222/versions/ZyXw9876/b.jar'}])
        self.write_jsonl(path,rows);self.assertEqual(rights.metadata(self.root)['statuses']['manifest:000001'],'unverified')

    def test_unmapped_slug_is_unverified(self):
        path=self.docs/'artifact-catalog.jsonl';rows=[json.loads(line) for line in path.read_text().splitlines() if 'manifest:000001' not in line]
        self.write_jsonl(path,rows);self.assertEqual(rights.metadata(self.root)['scopes']['manifest:000001'],'unmapped_modrinth_project')

    def test_eight_character_project_endpoint_could_be_slug(self):
        path=self.docs/'artifact-catalog.jsonl';rows=[json.loads(line) for line in path.read_text().splitlines() if 'manifest:000001' not in line]
        rows.append({'record_id':'manifest:000001','sha256':'b'*64,'source_url':'https://api.modrinth.com/v2/project/AbCd1234'})
        self.write_jsonl(path,rows);self.assertEqual(rights.metadata(self.root)['statuses']['manifest:000001'],'unverified')

    def make_good_capture(self):
        path=self.docs/'artifact-catalog.jsonl';rows=[json.loads(line) for line in path.read_text().splitlines() if 'manifest:000001' not in line];self.write_jsonl(path,rows)
        base=self.root/'.cache/mod-research/source-captures/modrinth';pid='Good1234';vid='ZyXw9876';rid='manifest:000001'
        content=json.dumps({'id':pid,'slug':'good-mod'}).encode();content_sha=t.digest(content)
        project={'record_id':rid,'project_id':pid,'version_id':vid,'source_link':self.rows[0]['source_link'],'source_url':'https://api.modrinth.com/v2/project/'+pid,'lead_key':'modrinth:project:'+pid,'scope':'project','game_version':None,'loader':None,'sha256':content_sha,'size_bytes':len(content),'policy_sha256':'f'*64,'observed_at':t.utc()}
        receipt=json.dumps(project,sort_keys=True,separators=(',',':')).encode();receipt_sha=t.digest(receipt)
        obj=base/'objects'/content_sha[:2]/(content_sha+'.json');obj.parent.mkdir(parents=True);obj.write_bytes(content)
        rec=base/'receipts'/receipt_sha[:2]/(receipt_sha+'.json');rec.parent.mkdir(parents=True);rec.write_bytes(receipt)
        state=base/'state'/('manifest-000001--'+pid+'--'+vid+'.json');state.parent.mkdir(parents=True)
        self.write_json(state,{'identity':dict({k:self.rows[0][k] for k in ('record_id','name','research_list','source_link')},source_slug='good-mod',policy='f'*64),'stages':{'project':dict(project,receipt_sha256=receipt_sha)}})
        return obj,state

    def test_revalidated_source_capture_maps_exact_original_slug(self):
        obj,state=self.make_good_capture();rid='manifest:000001'
        self.assertEqual(rights.metadata(self.root)['statuses'][rid],'allowed')
        obj.write_bytes(b'corrupted')
        self.assertEqual(rights.metadata(self.root)['statuses'][rid],'unverified')

    @unittest.skipUnless(os.name=='nt','Windows atomic replacement interference')
    def test_live_capture_state_replacement_is_not_blocked_and_is_detected(self):
        _,state=self.make_good_capture()
        with rights.guarded_metadata(self.root) as gate:
            script='import os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+".tmp"); t.write_bytes(p.read_bytes()+b" "); os.replace(t,p)'
            proc=subprocess.run([sys.executable,'-c',script,str(state)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
            self.assertEqual(proc.returncode,0,'guard blocked producer replacement')
            with self.assertRaisesRegex(ValueError,'rights_inputs_changed'):rights.check_unchanged(self.root,gate,'manifest:000001')

    def test_held_project_from_capture_filename_is_blocked_before_state_read(self):
        base=self.root/'.cache/mod-research/source-captures/modrinth/state';base.mkdir(parents=True)
        (base/'manifest-000001--AbCd1234--ZyXw9876.json').write_bytes(b'held opaque metadata')
        self.assertEqual(rights.metadata(self.root)['statuses']['manifest:000001'],'held')

    def test_per_record_guard_rejects_any_new_capture_state(self):
        directory=self.root/'.cache/mod-research/source-captures/modrinth/state';directory.mkdir(parents=True)
        with rights.guarded_metadata(self.root) as gate:
            (directory/'manifest-000004--Other123--ZyXw9876.json').write_bytes(b'unrelated')
            with self.assertRaisesRegex(ValueError,'rights_inputs_changed'):rights.check_unchanged(self.root,gate,'manifest:000001')

    def test_new_held_record_state_invalidates_other_record_before_read(self):
        directory=self.root/'.cache/mod-research/source-captures/modrinth/state';directory.mkdir(parents=True)
        with rights.guarded_metadata(self.root) as gate:
            (directory/'manifest-000002--Good1234--ZyXw9876.json').write_bytes(b'new held alias')
            with self.assertRaisesRegex(ValueError,'rights_inputs_changed'):rights.check_unchanged(self.root,gate,'manifest:000001')

    def test_unresolved_held_project_prevents_potential_alias_reads(self):
        path=self.docs/'artifact-catalog.jsonl';rows=[json.loads(line) for line in path.read_text().splitlines() if '"sha256": "'+'a'*64 not in line]
        self.write_jsonl(path,rows);snapshot=rights.metadata(self.root)
        self.assertEqual(snapshot['scopes']['manifest:000001'],'held_project_mapping_unresolved')
        real=t.bounded
        def guarded(root,path,limit):
            if Path(path).parent==self.p['results']:self.fail('potentially held result opened')
            return real(root,path,limit)
        with patch.object(t,'bounded',side_effect=guarded):
            _,entries=t.inventory(self.root)
        self.assertTrue(all(x['sha256'] is None for x in entries))

    def test_attested_held_project_id_resolves_mapping_without_held_read(self):
        path=self.docs/'artifact-catalog.jsonl';rows=[json.loads(line) for line in path.read_text().splitlines() if '"sha256": "'+'a'*64 not in line];self.write_jsonl(path,rows)
        self.rows[1]['findings']=[{'field':'provider_excluded_candidate_metadata','source_url':'https://api.modrinth.com/v2/project/held-mod/version?game_versions=1','summary':'project ID AbCd1234'}]
        self.write_jsonl(self.docs/'research-findings.jsonl',self.rows)
        self.assertEqual(rights.metadata(self.root)['statuses']['manifest:000001'],'allowed')

    def test_blank_link_can_use_exact_source_linked_candidate_receipt(self):
        row=self.rows[3];digest='c'*64;url='https://www.curseforge.com/api/v1/mods/12345/files/222/download'
        row['findings']=[{'source_url':url,'summary':'Candidate SHA-256 '+digest}];self.write_jsonl(self.docs/'research-findings.jsonl',self.rows)
        artifacts=self.root/'.cache/mod-research/artifacts';artifacts.mkdir(parents=True)
        name='manifest-000004--'+digest
        self.write_json(artifacts/(name+'.json'),{'record_id':'manifest:000004','name':'Mod 4','sha256':digest,'source_url':url,'path':'.cache/mod-research/artifacts/'+name+'.jar'})
        (artifacts/(name+'.jar')).write_bytes(b'fixture jar; actual digest verification belongs to the importer')
        result=rights.metadata(self.root);self.assertEqual(result['statuses']['manifest:000004'],'allowed');self.assertEqual(result['scopes']['manifest:000004'],'source_linked_candidate_only')

    def test_mixed_hash_and_identity_aliases_reach_fixed_point(self):
        row5=self.row(5,'https://modrinth.com/mod/source-alias');row6=self.row(6,'https://modrinth.com/mod/hash-alias');self.rows.extend([row5,row6]);self.write_jsonl(self.docs/'research-findings.jsonl',self.rows)
        q=json.loads(self.p['queue'].read_text());q['records'].extend([{k:r[k] for k in ('record_id','name','research_list','source_link')} for r in (row5,row6)]);self.write_json(self.p['queue'],q)
        catalog=[json.loads(x) for x in (self.docs/'artifact-catalog.jsonl').read_text().splitlines()]
        catalog.extend([{'record_id':'manifest:000005','sha256':'d'*64,'source_url':'https://cdn.modrinth.com/data/AbCd1234/versions/ZyXw9876/a.jar'},
                        {'record_id':'manifest:000006','sha256':'d'*64,'source_url':'https://cdn.modrinth.com/data/Other123/versions/ZyXw9876/a.jar'}]);self.write_jsonl(self.docs/'artifact-catalog.jsonl',catalog)
        result=rights.metadata(self.root);self.assertEqual(result['statuses']['manifest:000005'],'held');self.assertEqual(result['statuses']['manifest:000006'],'held')

    def test_held_capture_project_propagates_record_hash_to_next_alias(self):
        # A is held and has project AbCd1234; B names that project only in a
        # capture-state filename; C shares B's other hash. Neither B nor C's
        # result bytes may be opened while constructing the inventory.
        row5=self.row(5,'https://modrinth.com/mod/source-alias');row6=self.row(6,'https://modrinth.com/mod/hash-alias');self.rows.extend([row5,row6]);self.write_jsonl(self.docs/'research-findings.jsonl',self.rows)
        q=json.loads(self.p['queue'].read_text());q['records'].extend([{k:r[k] for k in ('record_id','name','research_list','source_link')} for r in (row5,row6)]);self.write_json(self.p['queue'],q)
        catalog=[json.loads(x) for x in (self.docs/'artifact-catalog.jsonl').read_text().splitlines()]
        catalog.extend([{'record_id':'manifest:000005','sha256':'d'*64,'source_url':'https://cdn.modrinth.com/data/Other555/versions/ZyXw9876/a.jar'},
                        {'record_id':'manifest:000006','sha256':'d'*64,'source_url':'https://cdn.modrinth.com/data/Other666/versions/ZyXw9876/a.jar'}]);self.write_jsonl(self.docs/'artifact-catalog.jsonl',catalog)
        state=self.root/'.cache/mod-research/source-captures/modrinth/state';state.mkdir(parents=True)
        (state/'manifest-000005--AbCd1234--ZyXw9876.json').write_bytes(b'opaque held source metadata')
        for rid in ('manifest-000005','manifest-000006'):(self.p['results']/(rid+'.json')).write_bytes(b'opaque held result')
        real=t.bounded
        def guarded(root,path,limit):
            if Path(path).parent==self.p['results'] and Path(path).name in ('manifest-000005.json','manifest-000006.json'):self.fail('transitively held result opened')
            return real(root,path,limit)
        with patch.object(t,'bounded',side_effect=guarded):
            _,entries=t.inventory(self.root)
        statuses={entry['record_id']:entry['status'] for entry in entries}
        self.assertEqual((statuses['manifest:000005'],statuses['manifest:000006']),('held','held'))

    def test_new_third_record_state_invalidates_target_before_read(self):
        # Snapshot first: A held; B's hash aliases C but no held project yet.
        # A later B state can connect its project to A and thereby hold C.
        row5=self.row(5,'https://modrinth.com/mod/source-alias');row6=self.row(6,'https://modrinth.com/mod/hash-alias');self.rows.extend([row5,row6]);self.write_jsonl(self.docs/'research-findings.jsonl',self.rows)
        q=json.loads(self.p['queue'].read_text());q['records'].extend([{k:r[k] for k in ('record_id','name','research_list','source_link')} for r in (row5,row6)]);self.write_json(self.p['queue'],q)
        catalog=[json.loads(x) for x in (self.docs/'artifact-catalog.jsonl').read_text().splitlines()]
        catalog.extend([{'record_id':'manifest:000005','sha256':'d'*64,'source_url':'https://cdn.modrinth.com/data/Other555/versions/ZyXw9876/a.jar'},
                        {'record_id':'manifest:000006','sha256':'d'*64,'source_url':'https://cdn.modrinth.com/data/Other666/versions/ZyXw9876/a.jar'}]);self.write_jsonl(self.docs/'artifact-catalog.jsonl',catalog)
        directory=self.root/'.cache/mod-research/source-captures/modrinth/state';directory.mkdir(parents=True)
        with rights.guarded_metadata(self.root) as snapshot:
            self.assertEqual(snapshot['statuses']['manifest:000006'],'allowed')
            # Simulate publication occurring after snapshot and before the next
            # protected read; lock order matches the cooperating publisher.
            with state_gate.hold(wait=2):
                (directory/'manifest-000005--AbCd1234--ZyXw9876.json').write_bytes(b'opaque held alias')
            with state_gate.hold(wait=2):
                with self.assertRaisesRegex(ValueError,'rights_inputs_changed'):
                    rights.check_unchanged(self.root,snapshot,'manifest:000006')

    def test_same_name_third_state_atomic_replacement_invalidates_snapshot(self):
        directory=self.root/'.cache/mod-research/source-captures/modrinth/state';directory.mkdir(parents=True)
        state=directory/'manifest-000005--Other555--ZyXw9876.json';state.write_bytes(b'old metadata')
        with rights.guarded_metadata(self.root) as snapshot:
            old=state.stat();old_dir=directory.stat();replacement=directory/'replacement.tmp';replacement.write_bytes(b'new metadata')
            os.utime(replacement,ns=(old.st_atime_ns,old.st_mtime_ns))
            with state_gate.hold(wait=2):
                os.replace(replacement,state)
                os.utime(directory,ns=(old_dir.st_atime_ns,old_dir.st_mtime_ns))
            current=state.stat();self.assertNotEqual(old.st_ino,current.st_ino);self.assertEqual(old.st_size,current.st_size)
            with state_gate.hold(wait=2):
                with self.assertRaisesRegex(ValueError,'rights_inputs_changed'):rights.check_unchanged(self.root,snapshot,'manifest:000001')

    def test_held_rows_related_findings_do_not_claim_other_project_identity(self):
        self.rows[1]['findings']=[{'source_url':'https://github.com/other/project/issues/1'}]
        self.rows[0]['source_link']='https://github.com/other/project';self.write_jsonl(self.docs/'research-findings.jsonl',self.rows)
        q=json.loads(self.p['queue'].read_text());q['records'][0]['source_link']=self.rows[0]['source_link'];self.write_json(self.p['queue'],q)
        self.assertEqual(rights.metadata(self.root)['statuses']['manifest:000001'],'allowed')

    def test_same_record_different_source_is_unverified(self):
        q=json.loads(self.p['queue'].read_text());q['records'][0]['source_link']='https://modrinth.com/mod/different';self.write_json(self.p['queue'],q)
        self.assertEqual(rights.metadata(self.root)['statuses']['manifest:000001'],'unverified')

    def test_queue_duplicate_and_metadata_change_fail_closed(self):
        q=json.loads(self.p['queue'].read_text());q['records'].append(q['records'][0]);self.write_json(self.p['queue'],q)
        with self.assertRaisesRegex(ValueError,'invalid_queue_identity'):t.queue_state(self.root)

    def test_inventory_snapshot_rebuild_is_strictly_bounded(self):
        with patch.object(t,'_inventory_attempt',side_effect=[ValueError('rights_inputs_changed'),ValueError('rights_inputs_changed'),({'ok':True},[])]) as attempt:
            self.assertEqual(t.inventory(self.root),({'ok':True},[]));self.assertEqual(attempt.call_count,3)
        with patch.object(t,'_inventory_attempt',side_effect=ValueError('rights_inputs_changed')) as attempt:
            with self.assertRaisesRegex(ValueError,'rights_inputs_changed'):t.inventory(self.root)
            self.assertEqual(attempt.call_count,3)

    def test_unrelated_overlay_append_does_not_invalidate_receipt(self):
        self.completed();self.rows[0]['findings'].append({'field':'static_observation','source_url':'https://github.com/unrelated/project/issues/1','summary':'A separate source observation.'})
        self.write_jsonl(self.docs/'research-findings.jsonl',self.rows)
        receipt,entries=t.verify_run(self.root);self.assertEqual(receipt['allowed_count'],1);self.assertEqual(entries[0]['status'],'allowed')

    def test_new_held_related_source_invalidates_before_result_read(self):
        self.completed();self.rows[0]['findings'].append({'source_url':'https://modrinth.com/mod/held-mod','summary':'Related source.'})
        self.write_jsonl(self.docs/'research-findings.jsonl',self.rows);real=t.bounded
        def guarded(root,path,limit):
            if Path(path).parent==self.p['results']:self.fail('result opened after held association appeared')
            return real(root,path,limit)
        with patch.object(t,'bounded',side_effect=guarded):
            with self.assertRaisesRegex(ValueError,'inventory_binding_mismatch'):t.verify_run(self.root)


if __name__=='__main__':unittest.main()
