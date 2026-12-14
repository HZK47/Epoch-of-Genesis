import hashlib,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_recipe_namespaces as probe
import artifact_rights

class RecipeNamespaceTests(unittest.TestCase):
    def make_candidate(self, entries):
        base=ROOT/'.tmp';base.mkdir(exist_ok=True)
        tmp=tempfile.TemporaryDirectory(prefix='recipe-ns-test-',dir=base);self.addCleanup(tmp.cleanup)
        path=Path(tmp.name)/'candidate.jar'
        with zipfile.ZipFile(path,'w') as jar:
            for name,body in entries:jar.writestr(name,body)
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        return {'record_id':'manifest:000001','sha256':digest,'path':path.relative_to(ROOT).as_posix(),
                'source_url':'https://example.org/candidate.jar','mod_ids':['ownmod']}

    def test_only_literal_ingredient_fields_and_common_tags(self):
        obj={'key':{'a':{'item':'unknown:part'},'b':{'tag':'c:ingots/iron'},'c':{'tag':'outside:alloy'}},
             'result':{'item':'resultmod:output'},'tool':{'item':'tools:knife'},'type':'custom:serializer',
             'ingredients':[{'item':'minecraft:iron_ingot'},{'item':'known:gear'}]}
        refs=probe.unobserved(probe.literal_references(obj),{'minecraft','known'})
        self.assertEqual(refs,[('item','tools:knife'),('item','unknown:part'),('tag','outside:alloy')])

    def test_namespace_counts_distinguish_root_condition_markers(self):
        a={'type':'minecraft:crafting_shaped','key':{'a':{'item':'other:part'}},'result':{'id':'ownmod:item'}}
        b={'ingredients':[{'item':'other:part'}],'neoforge:conditions':[]}
        row=self.make_candidate([('data/ownmod/recipe/a.json',json.dumps(a)),('data/ownmod/recipe/b.json',json.dumps(b))])
        totals={'files':0,'bytes':0};r=probe.scan(row,artifact_rights.load_policy(),{'minecraft','ownmod'},totals)
        lead=r['namespace_leads'][0]
        self.assertEqual((lead['namespace'],lead['recipe_files'],lead['files_with_recognized_root_condition'],lead['files_without_recognized_root_condition']),('other',2,1,1))
        self.assertEqual(totals['files'],2);self.assertFalse(r['scan_incomplete'])

    def test_strict_parse_and_limits_are_visible(self):
        row=self.make_candidate([('data/x/recipe/a.json','{"ingredient":{"item":"x:a"},"ingredient":{}}'),
                                 ('data/x/recipe/b.json','{"ingredient":{"item":"x:b"}}')])
        with patch.object(probe,'MAX_FILES',1):
            r=probe.scan(row,artifact_rights.load_policy(),{'minecraft'},{'files':0,'bytes':0})
        self.assertEqual(r['parse_errors'],1);self.assertEqual(r['skipped_due_to_limits'],1);self.assertTrue(r['scan_incomplete'])

    def test_hash_mismatch_is_rejected_before_zip_inspection(self):
        row=self.make_candidate([('data/x/recipe/a.json','{}')]);row['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'SHA-256 mismatch'):
            probe.scan(row,artifact_rights.load_policy(),{'minecraft'},{'files':0,'bytes':0})

    def test_rights_hold_is_not_opened_or_used_as_provider(self):
        policy=artifact_rights.load_policy();held=next(iter(policy['record_ids']))
        row={'record_id':held,'sha256':next(iter(policy['sha256'])),'source_url':'https://example.org/held.jar','path':'missing.jar','mod_ids':['heldmod']}
        with patch.object(probe.jar_audit,'local_path',side_effect=AssertionError('held content opened')):
            report=probe.build([row])
        self.assertEqual(report[0]['rights_hold_count'],1)
        self.assertEqual(report[1]['status'],'rights_review_hold')
        self.assertEqual(report[0]['observed_mod_ids'],2)

    def test_duplicate_catalog_identity_rejected(self):
        row=self.make_candidate([])
        with self.assertRaisesRegex(ValueError,'Duplicate catalog'):probe.build([row,row])

if __name__=='__main__':unittest.main()
