"""Reproduce the bounded chest-recipe collision observation; no game code runs."""
import hashlib, json, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "agent"))
import artifact_rights

PINS = {
    "manifest:000227": "7a840c11dfe7e7819b8a8182000186d95f054c950ce72c829eee6cb2cfc831f2",
    "manifest:000282": "a792db39f3baf8b042b71218600108044299d826c70b8cb531aec5fab820f4b1",
    "manifest:000323": "1bb01fa096c82ce20fc841e658f6e1778d88785a84bd6a28c2733f589b1b83f3",
    "reserve:000157": "6ba2f29803a27cb8c10811f4cb6870ad8af7261898b0601dbdf1ba2d63b7ac44",
}
RECIPE = "data/minecraft/recipe/chest.json"

def read_one(z, path):
    matches = [i for i in z.infolist() if i.filename == path]
    if len(matches) != 1 or matches[0].file_size > 16384:
        raise ValueError("missing, duplicate, or oversized data: " + path)
    return json.loads(z.read(matches[0]))

def inspect(root):
    rows = [json.loads(line) for line in (root / "docs/research/artifact-catalog.jsonl").read_text(encoding="utf-8").splitlines()]
    selected = {}
    policy = artifact_rights.load_current_policy()
    for rid, sha in PINS.items():
        matches = [r for r in rows if r.get("record_id") == rid and r.get("sha256") == sha]
        if len(matches) != 1:
            raise ValueError("missing or ambiguous catalog pin: " + rid)
        row = matches[0]
        artifact_rights.assert_allowed({"record_id": rid, "sha256": sha}, policy)
        path = root / row["path"]
        if path.is_symlink() or not path.resolve().is_relative_to((root / ".cache/mod-research/artifacts").resolve()):
            raise ValueError("unsafe artifact path")
        if path.stat().st_size > 100_000_000:
            raise ValueError("artifact size limit exceeded")
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError("artifact hash mismatch: " + rid)
        artifact_rights.assert_allowed({"record_id": rid, "sha256": sha}, artifact_rights.load_current_policy())
        with zipfile.ZipFile(path) as z:
            value = {"name": row["name"], "version": row["version"], "sha256": sha, "source_url": row["source_url"], "recipe": read_one(z, RECIPE)}
            if rid == "manifest:000282":
                value["normal_item_tag"] = read_one(z, "data/lieonstudios/tags/item/chests/normal.json")
                value["oak_recipe"] = read_one(z, "data/lolmcv/recipe/oak_chest.json")
            selected[rid] = value
    return selected

def require(condition, message):
    if not condition:
        raise ValueError(message)

def check(data):
    m = data["manifest:000282"]
    require(m["recipe"]["type"] == "minecraft:crafting_shapeless", "MCV recipe type changed")
    require(m["recipe"]["ingredients"] == [{"tag": "lieonstudios:chests/normal"}], "MCV ingredient changed")
    require(m["recipe"]["result"]["id"] == "minecraft:chest", "MCV result changed")
    require("lolmcv:oak_chest" in m["normal_item_tag"]["values"], "MCV oak tag entry missing")
    oak = m["oak_recipe"]
    require(oak["result"]["id"] == "lolmcv:oak_chest" and oak["pattern"] == ["###", "# #", "###"] and oak["key"]["#"] == {"item": "minecraft:oak_planks"}, "MCV oak recipe changed")
    for rid, namespace, key in [("manifest:000227", "carved_wood", "P"), ("manifest:000323", "woodworks", "#")]:
        recipe = data[rid]["recipe"]
        require(recipe["type"] == "minecraft:crafting_shaped" and recipe["result"]["id"] == "minecraft:chest", rid + " recipe type or result changed")
        require(recipe["pattern"] == [key * 3, key + " " + key, key * 3] and recipe["key"][key] == {"tag": "minecraft:planks"}, rid + " recipe pattern changed")
        require({"type": namespace + ":config", "value": "wooden_chests", "inverted": True} in recipe["neoforge:conditions"], rid + " condition changed")
    require(data["reserve:000157"]["recipe"]["neoforge:conditions"] == [{"type": "neoforge:false"}], "reserve condition changed")

if __name__ == "__main__":
    if sys.argv[1:] != ["--check"]:
        raise SystemExit("usage: python tools/agent/chest_recipe_probe.py --check")
    result = inspect(ROOT)
    check(result)
    print(json.dumps(result, sort_keys=True, ensure_ascii=True))
    print("PASS: exact candidate data only; no pack order or runtime verified")
