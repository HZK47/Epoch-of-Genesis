import hashlib, importlib.util, json, sys, tempfile, unittest, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('variants_probe',ROOT/'tools/agent/artifacts_crafting_variants_probe.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

class VariantProbeTests(unittest.TestCase):
    def test_semantic_comparison_ignores_key_order_and_retains_conditions(self):
        a={'one':{'type':'shaped','key':{'a':{'item':'minecraft:iron_ingot'}},'result':{'id':'artifacts:x'}},
           'only':{'key':{'a':{'tag':'other:tag'}},'neoforge:conditions':[]}}
        b={'one':{'result':{'id':'artifacts:x'},'key':{'a':{'item':'minecraft:iron_ingot'}},'type':'shaped'},
           'new':{'key':{'a':{'item':'minecraft:diamond'}}}}
        report=mod.compare(a,b)
        self.assertEqual(report['structurally_equal_shared_count'],1)
        self.assertEqual(report['standard_only'][0]['ingredient_references'],['tag:other:tag'])
        self.assertTrue(report['standard_only'][0]['conditions_present'])
        self.assertEqual(report['rpg_only'][0]['ingredient_references'],['item:minecraft:diamond'])

    def archive(self,entries):
        root=ROOT/'.tmp';root.mkdir(exist_ok=True)
        temp=tempfile.TemporaryDirectory(prefix='recipe-probe-test-',dir=root);self.addCleanup(temp.cleanup)
        path=Path(temp.name)/'candidate.jar'
        with zipfile.ZipFile(path,'w') as jar:
            jar.writestr('META-INF/neoforge.mods.toml','modLoader="javafml"\nloaderVersion="[1,)"\nlicense="test"\n')
            for name,value in entries:jar.writestr(name,value)
        return path,hashlib.sha256(path.read_bytes()).hexdigest()

    def test_verified_archive_and_hash_mismatch(self):
        p,h=self.archive([('data/x/recipe/one.json','{"type":"minecraft:crafting_shaped"}')])
        recipes,_=mod.read_archive(p,h);self.assertEqual(len(recipes),1)
        with self.assertRaisesRegex(ValueError,'hash mismatch'):mod.read_archive(p,'0'*64)

    def test_duplicate_json_keys_rejected(self):
        p,h=self.archive([('data/x/recipe/one.json','{"type":"one","type":"two"}')])
        with self.assertRaisesRegex(ValueError,'Duplicate JSON key'):mod.read_archive(p,h)

    def test_traversal_and_nonstandard_json_rejected(self):
        p,h=self.archive([('../unsafe','x')])
        with self.assertRaisesRegex(ValueError,'Unsafe archive'):mod.read_archive(p,h)
        p,h=self.archive([('data/x/recipe/one.json','{"v":NaN}')])
        with self.assertRaisesRegex(ValueError,'Invalid JSON constant'):mod.read_archive(p,h)

    def test_changed_shared_recipes_expose_ingredient_delta(self):
        a={'x':{'key':{'a':{'item':'minecraft:iron_ingot'}}}}
        b={'x':{'key':{'a':{'item':'minecraft:diamond'}}}}
        c=mod.compare(a,b)['changed_shared'][0]
        self.assertEqual(c['standard']['ingredient_references'],['item:minecraft:iron_ingot'])
        self.assertEqual(c['rpg']['ingredient_references'],['item:minecraft:diamond'])

if __name__=='__main__':unittest.main()
