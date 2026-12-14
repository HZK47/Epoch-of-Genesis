from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import promote_artifact_backlog as promote


class PromoteBacklogTests(unittest.TestCase):
    def item(self,**changes):
        row={'record_id':'manifest:000001','sha256':'a'*64,'status':'verified_candidate_pending_catalog',
             'outer_audit_errors':0,'source_url':'https://example.org/a.jar',
             'checksum_source':'https://example.org/checksum','size_bytes':5,'path':'.cache/a.jar',
             'upstream_checksum':'b'*128,'upstream_checksum_algorithm':'sha512','receipt_path':'.cache/a.json'}
        row.update(changes)
        return row

    def test_held_and_audit_error_do_not_read_candidate(self):
        held=self.item(record_id='manifest:000180')
        error=self.item(record_id='excluded:000149',outer_audit_errors=1,status='verified_candidate_needs_audit_review')
        policy={'record_ids':frozenset({'manifest:000180'}),'sha256':frozenset(),'reason':'test'}
        with patch.object(promote.ingest,'candidate',side_effect=AssertionError('must not read')):
            catalog,remaining,summary=promote.plan(ROOT,{},[],[held,error],policy)
        self.assertEqual(catalog,[])
        self.assertEqual(len(remaining),2)
        self.assertEqual([x['reason'] for x in summary['diagnostics']],['rights_hold','audit_review_required'])

    def test_restart_only_clears_exact_matching_provenance(self):
        row=self.item()
        cat={k:v for k,v in row.items() if k not in ('status','receipt_path','outer_audit_errors')}
        policy={'record_ids':frozenset(),'sha256':frozenset(),'reason':'test'}
        with patch.object(promote.ingest,'candidate',side_effect=AssertionError('must not read')):
            combined,remaining,summary=promote.plan(ROOT,{},[cat],[row],policy)
        self.assertEqual(remaining,[])
        self.assertEqual(summary['added'],0)
        conflict=dict(cat,source_url='https://example.org/other.jar')
        with patch.object(promote.ingest,'candidate',side_effect=AssertionError('must not read')):
            _,remaining,summary=promote.plan(ROOT,{},[conflict],[row],policy)
        self.assertEqual(remaining,[row])
        self.assertEqual(summary['diagnostics'][0]['reason'],'existing_catalog_provenance_mismatch')

    def test_duplicate_backlog_is_rejected(self):
        row=self.item()
        policy={'record_ids':frozenset(),'sha256':frozenset(),'reason':'test'}
        with self.assertRaisesRegex(ValueError,'Duplicate backlog'):
            promote.plan(ROOT,{},[],[row,row],policy)


if __name__=='__main__':
    unittest.main()
