from contextlib import redirect_stdout
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("pixel_workflow", ROOT / "tools/agent/pixel_workflow.py")
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)

class PixelWorkflowTests(unittest.TestCase):
    def setUp(self):
        (ROOT / ".tmp").mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / ".tmp")
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)

    def source(self, rows):
        p = self.path / "source.json"
        p.write_text(json.dumps({"palette":{".":[0,0,0,0],"x":[255,0,0,255]},"rows":rows}), encoding="utf-8")
        return M.from_source(p)

    def test_native_source_and_nearest_neighbor(self):
        rows = self.source(["x.", ".x"])
        out = self.path / "test.png"
        M.write_png(out, rows)
        self.assertEqual(M.png_size(out), (2,2))
        image = M.preview(rows, scale=2, repeat=3, background=(40,40,40))
        self.assertEqual((len(image[0]),len(image)), (12,12))
        self.assertEqual(image[0][0], (255,0,0,255))
        self.assertEqual(image[0][2], (40,40,40,255))
        self.assertEqual(image[0][4], image[0][0])
        with self.assertRaises(FileExistsError): M.write_png(out, rows)

    def test_multiple_asset_contact_sheet(self):
        first = self.source(["x.", ".x"])
        second = self.source(["..", "xx"])
        sheet = M.contact_sheet([first, second], scale=2, columns=2, background=(40,40,40))
        self.assertEqual((len(sheet[0]), len(sheet)), (8,4))
        self.assertEqual(sheet[0][0], (255,0,0,255))
        self.assertEqual(sheet[0][4], (40,40,40,255))
        self.assertEqual(sheet[2][4], (255,0,0,255))
        with self.assertRaises(ValueError): M.contact_sheet([first, [[(0,0,0,0)]]])

    def test_animation_and_bad_frames(self):
        png = self.path / "strip.png"
        M.write_png(png, [[(0,0,0,255)]*2 for _ in range(4)])
        meta = self.path / "strip.png.mcmeta"
        meta.write_text(json.dumps({"animation":{"frametime":2,"frames":[0,{"index":1,"time":4}]}}), encoding="utf-8")
        self.assertEqual(M.animation(png,meta)["available_frames"],2)
        horizontal = self.path / "horizontal.png"
        M.write_png(horizontal, [[(0,0,0,255)]*4 for _ in range(2)])
        self.assertEqual(M.animation(horizontal,meta)["available_frames"],2)
        meta.write_text(json.dumps({"animation":{"frames":[2]}}), encoding="utf-8")
        with self.assertRaises(ValueError): M.animation(png,meta)
        meta.write_text(json.dumps({"animation":{"width":3}}), encoding="utf-8")
        with self.assertRaises(ValueError): M.animation(png,meta)

    def test_model_local_texture_alias_and_missing(self):
        assets = self.path / "assets"
        texture = assets / "cdg/textures/item/gem.png"
        texture.parent.mkdir(parents=True)
        M.write_png(texture, [[(255,0,0,255)]])
        model = self.path / "model.json"
        model.write_text(json.dumps({"textures":{"layer0":"cdg:item/gem","particle":"#layer0"},"elements":[{"faces":{"north":{"texture":"#layer0","uv":[0,0,16,16]}}}]}), encoding="utf-8")
        result = M.model(model, assets, "cdg")
        self.assertEqual(result["local_textures_checked"], ["cdg:item/gem"])
        self.assertEqual(result["pending_external_or_inherited"], [])
        model.write_text(json.dumps({"textures":{"a":"cdg:item/missing"}}), encoding="utf-8")
        with self.assertRaises(ValueError): M.model(model, assets, "cdg")
        model.write_text(json.dumps({"textures":{"a":"#b","b":"#a"}}), encoding="utf-8")
        with self.assertRaises(ValueError): M.model(model, assets, "cdg")

    def test_invalid_png_crc_and_source(self):
        p = self.path / "bad.png"
        M.write_png(p, self.source(["xx", "xx"]))
        data = bytearray(p.read_bytes()); data[25] ^= 1; p.write_bytes(data)
        with self.assertRaises(ValueError): M.png_size(p)
        source = self.path / "source.json"
        source.write_text(json.dumps({"palette":{"x":[0,0,0,256]},"rows":["x"]}),encoding="utf-8")
        with self.assertRaises(ValueError): M.from_source(source)
        with self.assertRaises(ValueError): M.local("../outside.png")

if __name__ == "__main__": unittest.main()
