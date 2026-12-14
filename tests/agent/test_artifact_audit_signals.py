import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_audit_signals as signals


class PriorAuditSignalsTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp',prefix='audit-signals-')
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        folder=self.root/'.cache/mod-research/artifacts'
        folder.mkdir(parents=True)
        self.path=folder/'a.audit.json'
        self.row={'record_id':'manifest:000001','sha256':'a'*64,'source_url':'https://example.org/a.jar',
                  'size_bytes':10,'inspection_report':'.cache/mod-research/artifacts/a.audit.json'}
        self.audit={'schema':'eog-static-jar-audit/v1',
                    'artifact':{'record_id_supplied':self.row['record_id'],'sha256':self.row['sha256'],
                                'source_url_supplied':self.row['source_url'],'size_bytes':10},
                    'counts':{'bytecode_classes:networking':2},
                    'indicators':{'bytecode:networking':[{'class':'a/A.class','references':['net/minecraft/network/A']}]},
                    'class_scan':{'attempted':4,'scanned':4,'skipped_due_to_limits':0},'errors':[]}
        self.write()

    def write(self):
        self.path.write_text(json.dumps(self.audit),encoding='utf8')

    def build(self,*rows):
        with patch.object(signals,'ROOT',self.root):
            return signals.build(list(rows))

    def test_bounded_prior_audit_counts_and_sample_limits(self):
        coverage,row=self.build(self.row)
        self.assertEqual(row['categories']['networking']['observed_class_count'],2)
        self.assertTrue(row['categories']['networking']['examples_truncated'])
        self.assertFalse(row['scan_incomplete'])
        self.assertEqual(coverage['status_counts'],{'summarized_prior_audit':1})
        self.assertIn('not loaded registries',coverage['scope'])

    def test_mismatched_source_is_retained_and_incomplete(self):
        self.audit['artifact']['source_url_supplied']=None
        self.write()
        _,row=self.build(self.row)
        self.assertEqual(row['audit_source_status'],'not_supplied')
        self.assertTrue(row['scan_incomplete'])
        self.assertEqual(row['categories']['networking']['observed_class_count'],2)

    def test_hash_mismatch_and_read_limit_are_explicit(self):
        self.audit['artifact']['sha256']='b'*64
        self.write()
        _,row=self.build(self.row)
        self.assertEqual(row['inspection_status'],'audit_unavailable')
        self.assertIn('identity',row['error'])
        with patch.object(signals,'MAX_TOTAL_AUDIT_BYTES',0):
            _,row=self.build(self.row)
        self.assertIn('limit',row['error'])

    def test_held_record_is_skipped_before_audit_access(self):
        held=dict(self.row,record_id='manifest:000180')
        with patch.object(signals.ingest,'under',side_effect=AssertionError('held audit accessed')):
            coverage,row=self.build(held)
        self.assertEqual(row['inspection_status'],'rights_review_hold')
        self.assertIsNone(row['categories'])
        self.assertEqual(coverage['rights_hold_skipped'][0]['record_id'],'manifest:000180')


if __name__=='__main__':
    unittest.main()
