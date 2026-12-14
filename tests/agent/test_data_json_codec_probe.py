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
import data_json_codec_probe as probe

class DataJsonCodecProbeTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='json-codec-test-',dir=ROOT/'.tmp')
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name).resolve()

    def test_duplicate_member_order_and_equal_values(self):
        raw=b'{"tool":{"x":1},"tool":[1,2],"nested":{"amount":250,"amount":250}}'
        found=probe.duplicate_keys(raw)
        self.assertIn({'key':'tool','count':2,'ordered_kinds':['object','array'],'all_values_equal':False},found)
        self.assertIn({'key':'amount','count':2,'ordered_kinds':['number','number'],'all_values_equal':True},found)
        self.assertEqual([],probe.duplicate_keys(b'{"tool":[1,2],"nested":{"amount":250}}'))

    def test_malformed_and_nonstandard_json_are_not_duplicates(self):
        for raw in (b'{"k":1} garbage',b'{"k":NaN}',b'{"k":}'):
            with self.assertRaises(ValueError):probe.duplicate_keys(raw)

    def test_held_candidate_rejected_before_artifact_access(self):
        row={'record_id':'manifest:000001','sha256':'a'*64,'source_url':'https://example.org/a.jar'}
        case={**row,'entry':'data/a/recipe/example.json','mode':'recipe','reason':'duplicate_json_key'}
        with (patch.object(probe.artifact_rights,'assert_allowed',side_effect=ValueError('held')),
              patch.object(probe,'read_entry',side_effect=AssertionError('opened held input'))):
            with self.assertRaisesRegex(ValueError,'held'):probe.select_cases([case],[row],{})

    def test_duplicate_case_and_source_mismatch_rejected(self):
        row={'record_id':'manifest:000001','sha256':'a'*64,'source_url':'https://example.org/a.jar'}
        case={**row,'entry':'data/a/recipe/example.json','mode':'recipe','reason':'duplicate_json_key'}
        with patch.object(probe.artifact_rights,'assert_allowed'):
            with self.assertRaisesRegex(ValueError,'Duplicate case'):probe.select_cases([case,case],[row],{})
            with self.assertRaisesRegex(ValueError,'source mismatch'):probe.select_cases([{**case,'source_url':'https://example.org/other'}],[row],{})

    def test_archive_path_hash_and_unsafe_members(self):
        path=self.base/'candidate.jar'
        with zipfile.ZipFile(path,'w') as z:z.writestr('data/a/recipe/example.json','{}')
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(b'{}',probe.read_entry(self.base,{'path':'candidate.jar','sha256':digest},'data/a/recipe/example.json'))
        with self.assertRaisesRegex(ValueError,'checksum mismatch'):probe.read_entry(self.base,{'path':'candidate.jar','sha256':'0'*64},'data/a/recipe/example.json')
        outside=self.base.parent/(self.base.name+'-outside');outside.write_bytes(b'x');self.addCleanup(outside.unlink)
        with self.assertRaisesRegex(ValueError,'escapes project'):probe.checked(self.base,'../'+outside.name,'0'*64)
        with zipfile.ZipFile(path,'w') as z:z.writestr('../escape','x')
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError,'Unsafe archive'):probe.read_entry(self.base,{'path':'candidate.jar','sha256':digest},'data/a/recipe/example.json')

    def test_recorded_cases_preserve_real_codec_nuance(self):
        report=json.loads(probe.OUTPUT.read_text(encoding='utf-8'))
        results=report['results'];self.assertEqual(28,len(results))
        sable=next(r for r in results if r['entry']=='data/sable/tags/block/bouncy.json')
        self.assertEqual('rejected',sable['reader_result']['codec'])
        comments=next(r for r in results if r['entry']=='data/sable/tags/block/float_05.json')
        self.assertEqual(('accepted',0),(comments['reader_result']['codec'],comments['reader_result']['values']))
        e=[r for r in results if r['record_id']=='manifest:001115']
        self.assertEqual(10,len(e));self.assertTrue(all(r['reader_result']['tool_kind']=='array' for r in e))
        self.assertTrue(all(r['duplicate_members'][0]['ordered_kinds']==['object','array'] for r in e))
        d=[r for r in results if r['record_id']=='manifest:000460']
        self.assertEqual(2,len(d));self.assertTrue(all(r['reader_result']['numeric_amounts']==[250] for r in d))
        self.assertTrue(all(r['duplicate_members'][0]['all_values_equal'] for r in d))

if __name__=='__main__':unittest.main()
