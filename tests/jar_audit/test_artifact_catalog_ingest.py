import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_catalog_ingest as ingest

class IngestTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp',prefix='catalog-ingest-');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve();self.cache=self.root/ingest.CACHE;self.cache.mkdir(parents=True)
        self.jar=self.cache/'candidate.jar'
        with zipfile.ZipFile(self.jar,'w') as z:z.writestr('test','value')
        data=self.jar.read_bytes();self.hash=hashlib.sha256(data).hexdigest();self.url='https://example.org/candidate.jar'
        self.receipt=self.cache/'candidate.json';self.audit=self.cache/'candidate.audit.json'
        self.r={'record_id':'manifest:1','name':'Fixture','sha256':self.hash,'source_url':self.url,'path':self.jar.relative_to(self.root).as_posix(),'size_bytes':len(data)}
        self.a={'schema':'eog-static-jar-audit/v1','artifact':{'record_id_supplied':'manifest:1','sha256':self.hash,'size_bytes':len(data),'path':self.r['path']},'loader_metadata':{ingest.META:{'mods':[{'modId':'fixture','version':'1.0'}],'dependencies':{}}},'class_scan':{'scanned':0},'errors':[]}
        self.index={'manifest:1':{'name':'Fixture','fresh_research':{'findings':[{'field':'artifact_candidate','source_url':self.url,'summary':'Candidate SHA-256 '+self.hash}]}}}
        self.write()
    def write(self):
        self.receipt.write_text(json.dumps(self.r),encoding='utf-8');self.audit.write_text(json.dumps(self.a),encoding='utf-8')
    def test_valid_receipt_and_audit(self):
        result=ingest.candidate(self.root,self.receipt,self.index)
        self.assertEqual(result['declared_mod_versions'],{'fixture':'1.0'});self.assertEqual(result['inspection_schema'],'eog-static-jar-audit/v1')
    def test_source_backed_alternative_can_be_ingested(self):
        self.index['manifest:1']['fresh_research']['findings'][0].update({'field':'alternative_candidate','scope':'Research-only alternative'})
        self.r['scope']='Research-only alternative';self.write()
        self.assertEqual(ingest.candidate(self.root,self.receipt,self.index)['sha256'],self.hash)
    def test_unlabeled_alternative_rejected(self):
        self.index['manifest:1']['fresh_research']['findings'][0]['field']='alternative_candidate'
        with self.assertRaisesRegex(ValueError,'clearly labeled'):ingest.candidate(self.root,self.receipt,self.index)
    def test_missing_source_backed_finding_rejected(self):
        self.index['manifest:1']['fresh_research']['findings']=[]
        with self.assertRaisesRegex(ValueError,'source-linked'):ingest.candidate(self.root,self.receipt,self.index)
    def test_wrong_checksum_rejected(self):
        self.jar.write_bytes(b'altered')
        with self.assertRaisesRegex(ValueError,'hash or size'):ingest.candidate(self.root,self.receipt,self.index)
    def test_audit_identity_mismatch_rejected(self):
        self.a['artifact']['record_id_supplied']='manifest:2';self.write()
        with self.assertRaisesRegex(ValueError,'Audit does not match'):ingest.candidate(self.root,self.receipt,self.index)
    def test_external_receipt_rejected(self):
        outside=self.root/'outside.json';outside.write_text('{}',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'under'):ingest.candidate(self.root,outside,self.index)
    def test_rights_held_candidate_is_rejected_before_audit_or_jar_read(self):
        policy={'record_ids':frozenset({'manifest:1'}),'sha256':frozenset(),'reason':'test hold'}
        self.audit.unlink()
        self.jar.unlink()
        with self.assertRaisesRegex(ValueError,'rights review hold'):
            ingest.candidate(self.root,self.receipt,self.index,policy)

    def test_rights_held_hash_alias_is_rejected_before_audit_or_jar_read(self):
        policy={'record_ids':frozenset(),'sha256':frozenset({self.hash}),'reason':'test hold'}
        self.audit.unlink()
        self.jar.unlink()
        with self.assertRaisesRegex(ValueError,'rights review hold'):
            ingest.candidate(self.root,self.receipt,self.index,policy)

    def test_default_policy_rejects_catalog_only_held_alias_before_file_access(self):
        # The fixture root still owns the receipt path; policy paths are explicitly
        # patched to an independent fixture instead of the real project catalog.
        catalog=self.root/'catalog.jsonl';backlog=self.root/'backlog.jsonl'
        catalog.write_text(json.dumps({'record_id':'excluded:000161','sha256':self.hash})+'\n',encoding='utf-8')
        backlog.write_text('',encoding='utf-8');self.audit.unlink();self.jar.unlink()
        with patch.object(ingest.artifact_rights,'CATALOG_PATH',catalog),patch.object(ingest.artifact_rights,'BACKLOG_PATH',backlog):
            with self.assertRaises(ingest.artifact_rights.RightsHoldError):
                ingest.candidate(self.root,self.receipt,self.index)

    def test_missing_neoforge_metadata_requires_review(self):
        self.a['loader_metadata']={};self.write()
        with self.assertRaisesRegex(ValueError,'manual review'):ingest.candidate(self.root,self.receipt,self.index)
    def test_malformed_dependency_groups_require_manual_review(self):
        for deps in ({'1':{'21-1':{'10':[{'modId':'neoforge'}]}}}, {'fixture':['not a table']}):
            with self.subTest(deps=deps):
                self.a['loader_metadata'][ingest.META]['dependencies']=deps;self.write()
                with self.assertRaisesRegex(ValueError,'dependency declaration groups'):
                    ingest.candidate(self.root,self.receipt,self.index)

    def test_idempotent_merge_and_conflicting_source(self):
        row=ingest.candidate(self.root,self.receipt,self.index);out,added=ingest.merge([row],[row]);self.assertEqual(added,0);self.assertEqual(len(out),1)
        conflicting=dict(row,source_url='https://other.example/mod.jar')
        with self.assertRaisesRegex(ValueError,'Conflicting provenance'):ingest.merge([row],[conflicting])
    def test_all_candidates_validated_before_merge(self):
        row=ingest.candidate(self.root,self.receipt,self.index)
        out,added=ingest.merge([], [row,row]);self.assertEqual((len(out),added),(1,1))

if __name__=='__main__':unittest.main()
