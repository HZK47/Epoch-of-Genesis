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
import artifact_data_inventory as inventory


def archive(entries):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for name,content in entries: z.writestr(name,content)
    return out.getvalue()


class DataInventoryTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp',prefix='data-inventory-')
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'fixture.jar'

    def row(self,content):
        self.path.write_bytes(content)
        return {'record_id':'manifest:000001','path':str(self.path),'sha256':hashlib.sha256(content).hexdigest(),'source_url':'https://example.org/a.jar'}

    def test_data_categories_recipe_types_and_replace_flags(self):
        entries=[('data/example/recipe/ore.json',json.dumps({'type':'minecraft:smelting','result':{'id':'example:ingot'},'neoforge:conditions':[]})),
                 ('data/example/tags/item/metals.json',json.dumps({'replace':True,'values':['example:ingot']})),
                 ('data/example/worldgen/biome/woods.json','{}'),
                 ('assets/example/textures/item/ingot.png',b'not opened'),
                 ('assets/example/models/item/ingot.json','{}'),
                 ('musicpack/music/test.mp3',b'not opened')]
        row=self.row(archive(entries));original=zipfile.ZipFile.open
        def guarded(z,member,*args,**kwargs):
            name=member.filename if isinstance(member,zipfile.ZipInfo) else member
            if name.endswith(('.png','.mp3')): raise AssertionError('unrelated binary opened')
            return original(z,member,*args,**kwargs)
        with patch.object(zipfile.ZipFile,'open',new=guarded): result=inventory.inspect(row)
        self.assertEqual(result['data_categories'],{'recipes':1,'tags':1,'world_generation':1})
        self.assertEqual(result['recipe_types'],[{'value':'minecraft:smelting','count':1}])
        self.assertEqual(result['recipe_results'],[{'value':'example:ingot','count':1}])
        self.assertEqual(result['conditional_recipe_or_tag_files'],1)
        self.assertEqual(result['replace_true_tags'],1)
        self.assertEqual(result['item_assets'],{'item_models':1,'item_textures':1})
        self.assertEqual(result['json_scan']['parsed'],2)
        self.assertEqual(result['worldgen_or_modifier_examples'],['data/example/worldgen/biome/woods.json'])

    def test_partial_scan_and_invalid_json_are_explicit(self):
        row=self.row(archive([('data/a/recipe/a.json','{bad'),('data/a/recipe/b.json','{"type":"minecraft:crafting"}')]))
        with patch.object(inventory,'MAX_JSON_FILES',1): result=inventory.inspect(row)
        self.assertEqual(result['json_scan']['attempted'],1)
        self.assertEqual(result['json_scan']['errors'],1)
        self.assertEqual(result['json_scan']['skipped_due_to_limits'],1)
        self.assertEqual(result['recipe_types'],[])

    def test_hash_mismatch_and_unsafe_names_rejected(self):
        row=self.row(archive([('data/a/recipe/a.json','{}')]))
        row['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'hash mismatch'): inventory.inspect(row)
        row=self.row(archive([('../escape','bad')]))
        with self.assertRaisesRegex(ValueError,'Unsafe'): inventory.inspect(row)


if __name__=='__main__': unittest.main()
