import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_recipe_overlap as audit


def archive(entries):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for name,content in entries:z.writestr(name,content)
    return out.getvalue()


class RecipeOverlapTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp',prefix='recipe-overlap-')
        self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.path='data/example/recipe/sample.json'

    def candidate(self,rid,content):
        raw=archive([(self.path,content)]);p=self.root/(rid+'.jar');p.write_bytes(raw)
        return {'record_id':rid,'path':str(p),'sha256':hashlib.sha256(raw).hexdigest(),'source_url':'https://example.org/'+rid+'.jar'}

    def overlap(self,rows):
        return {'path':self.path,'byte_relation':'different_bytes','participants':[{'record_id':r['record_id'],'sha256':r['sha256'],'source_url':r['source_url']} for r in rows]}

    def test_formatting_only_differs_but_structure_matches(self):
        a=self.candidate('a','{"type":"minecraft:smelting","result":{"id":"example:item"}}')
        b=self.candidate('b','{ "result": { "id": "example:item" }, "type": "minecraft:smelting" }')
        report=audit.build([self.overlap([a,b])],[a,b]);row=report[1]
        self.assertEqual(row['structural_relation'],'same_structural_json')
        self.assertEqual(row['participants'][0]['recipe']['result'],{'id':'example:item'})
        self.assertEqual(report[0]['eligible_paths'],1)

    def test_different_recipe_and_conditional_state_are_recorded(self):
        a=self.candidate('a',json.dumps({'type':'minecraft:smelting','result':{'id':'example:one'}}))
        b=self.candidate('b',json.dumps({'type':'minecraft:smelting','result':{'id':'example:two'},'neoforge:conditions':[{'type':'neoforge:false'}]}))
        row=audit.build([self.overlap([a,b])],[a,b])[1]
        self.assertEqual(row['structural_relation'],'different_structural_json')
        self.assertTrue(row['participants'][1]['recipe']['conditions_present'])
        self.assertTrue(row['participants'][1]['recipe']['explicit_neoforge_false'])

    def test_malformed_or_truncated_comparison_is_unknown(self):
        a=self.candidate('a','{"type":"minecraft:smelting"}')
        b=self.candidate('b','{bad')
        overlap=self.overlap([a,b]);row=audit.build([overlap],[a,b])[1]
        self.assertEqual(row['structural_relation'],'unknown');self.assertIn('error',row['participants'][1])
        with patch.object(audit,'MAX_PARTICIPANTS',1):row=audit.build([overlap],[a,b])[1]
        self.assertEqual(row['structural_relation'],'unknown');self.assertEqual(row['participants_skipped'],1)


if __name__=='__main__':unittest.main()
