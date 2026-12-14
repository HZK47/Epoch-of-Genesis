import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_tag_replacement as audit


def archive(entries):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for name,content in entries:z.writestr(name,content)
    return out.getvalue()


class TagReplacementTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp',prefix='tag-analysis-')
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.path='data/minecraft/tags/worldgen/biome/has_structure/village_plains.json'

    def candidate(self,rid,data):
        raw=archive([(self.path,data)]);p=self.root/(rid+'.jar');p.write_bytes(raw)
        return {'record_id':rid,'path':str(p),'sha256':hashlib.sha256(raw).hexdigest(),'source_url':'https://example.org/'+rid+'.jar'}

    def test_conditional_literal_difference_is_reported_not_resolved(self):
        first=self.candidate('first',json.dumps({'replace':True,'values':['minecraft:plains','#c:woods']}))
        second=self.candidate('second',json.dumps({'values':['minecraft:plains','mod:biome',{'id':'mod:rare','required':False}]}))
        entries=[{'path':self.path,'participants':[dict(record_id=first['record_id'],sha256=first['sha256'],source_url=first['source_url'],tag_replace=True),dict(record_id=second['record_id'],sha256=second['sha256'],source_url=second['source_url'],tag_replace=False)]}]
        result=audit.build(entries,[first,second]);self.assertEqual(len(result),1)
        comparison=result[0]['comparisons'][0]
        self.assertEqual(comparison['other_literal_values_absent_from_replacement_count'],2)
        self.assertIn('mod:biome',comparison['other_literal_values_absent_examples'])
        self.assertIn({'id':'mod:rare','required':False},comparison['other_literal_values_absent_examples'])
        self.assertIn('order',result[0]['scope'])

    def test_invalid_candidate_is_reported_and_no_overlap_is_inferred(self):
        first=self.candidate('first',json.dumps({'replace':True,'values':['minecraft:plains']}))
        second=self.candidate('second','{bad')
        entries=[{'path':self.path,'participants':[dict(record_id=first['record_id'],sha256=first['sha256'],source_url=first['source_url'],tag_replace=True),dict(record_id=second['record_id'],sha256=second['sha256'],source_url=second['source_url'],tag_replace=False)]}]
        result=audit.build(entries,[first,second]);self.assertIn('error',result[0]['participants'][1]);self.assertEqual(result[0]['comparisons'],[])
        self.assertEqual(audit.build([{'path':self.path,'participants':[entries[0]['participants'][1]]}],[second]),[])


if __name__=='__main__': unittest.main()
