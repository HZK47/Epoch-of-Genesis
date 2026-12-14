"""Check exact renderer candidate metadata without loading any mod code."""
import hashlib, json, sys, tomllib, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights

PINS = {
    "manifest:001194": ("24b12daf8cb88b403670976542a029414f68cc4039be0d60f77430c9a8c471d2", "betterblockentities"),
    "manifest:001192": ("b588132ad68c9a2d22b68724dd8ea252449aaa42c159a194c122ea4c4714970e", "betterbeds"),
    "manifest:000778": ("4ea3fa9e7c33abaf9dc135e88b4c07992c6e8f03d61c828b2c6cdfa6be32957c", "vanillin"),
}
def inspect(root):
    catalog = [json.loads(x) for x in (root / "docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines()]
    result = {}
    for rid, (sha, modid) in PINS.items():
        matches = [r for r in catalog if r.get("record_id") == rid and r.get("sha256") == sha]
        if len(matches) != 1:
            raise ValueError("missing or ambiguous candidate " + rid)
        r = matches[0]
        artifact_rights.assert_allowed({"record_id": rid, "sha256": sha}, artifact_rights.load_current_policy())
        path = root / r["path"]
        if path.is_symlink() or not path.resolve().is_relative_to((root / ".cache/mod-research/artifacts").resolve()):
            raise ValueError("unsafe candidate path")
        if path.stat().st_size > 100_000_000 or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError("candidate size or checksum mismatch")
        artifact_rights.assert_allowed({"record_id": rid, "sha256": sha}, artifact_rights.load_current_policy())
        with zipfile.ZipFile(path) as z:
            entries = [i for i in z.infolist() if i.filename == "META-INF/neoforge.mods.toml"]
            if len(entries) != 1 or entries[0].file_size > 65536:
                raise ValueError("missing, duplicate or oversized metadata")
            metadata = tomllib.loads(z.read(entries[0]).decode("utf8"))
        mods = [m for m in metadata.get("mods", []) if m.get("modId") == modid]
        if len(mods) != 1:
            raise ValueError("declared mod ID missing or ambiguous")
        result[rid] = {"name": r["name"], "version": mods[0].get("version"), "sha256": sha,
                       "source_url": r["source_url"], "mod_id": modid,
                       "dependencies": metadata.get("dependencies", {}).get(modid, [])}
    return result

def verify(data):
    deps = data["manifest:001194"]["dependencies"]
    for modid in ("betterbeds", "vanillin"):
        matches = [d for d in deps if d.get("modId") == modid and d.get("type") == "incompatible" and d.get("side") == "CLIENT" and d.get("versionRange") == "[0,)"]
        if len(matches) != 1:
            raise ValueError("expected client-side incompatible declaration absent: " + modid)
    if data["manifest:001192"]["version"] != "1.4.0" or data["manifest:000778"]["version"] != "1.1.3":
        raise ValueError("candidate version changed")

if __name__ == "__main__":
    if sys.argv[1:] != ["--check"]:
        raise SystemExit("usage: python tools/agent/renderer_incompatibility_probe.py --check")
    result = inspect(ROOT)
    verify(result)
    print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    print("PASS: exact candidate metadata only; no selection or runtime verified")
