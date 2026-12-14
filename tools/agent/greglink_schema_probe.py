"""Check exact GregLink and GregTech candidate recipe-schema bytecode anchors."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "agent"))
import artifact_rights

PINS = {
    "manifest:001366": "d6f9c15722d363c7314de5242ef84a9f24910c7a0eb87a1a463ed8a9848c60c8",
    "manifest:001025": "c09a550523e931342a575193cbaad2e4b643e5de2cefe280cd1de540022c6388",
}
TARGET = "com/gregtechceu/gtceu/integration/kjs/recipe/GTShapedRecipeSchema"

def method(output, name):
    match = re.search(r"(?ms)^  (?:public|private|protected) [^\n]*\b" + re.escape(name) + r"\([^\n]*\);\n.*?(?=^  (?:public|private|protected|static) |\n\})", output)
    if not match:
        raise ValueError("method body not found: " + name)
    return match.group(0)

def anchors(transformer, target):
    transform = method(transformer, "transform")
    initializer = method(transformer, "safeClinit")
    result = {
        "target_routes_to_safe_clinit": TARGET in transform and "Method safeClinit:" in transform,
        "rewrite_builds_schema_and_empty_key_array": all(x in initializer for x in (
            "String <clinit>", "String dev/latvian/mods/kubejs/recipe/schema/RecipeSchema",
            "String dev/latvian/mods/kubejs/recipe/RecipeKey", "iconst_3", "sipush        189",
            "String SCHEMA", "Field org/objectweb/asm/tree/MethodNode.instructions")),
        "gt_candidate_declares_schema_and_initializer": bool(re.search(r"\bRecipeSchema SCHEMA;", target)) and "static {};" in target,
    }
    return result

def inspect():
    rows = [json.loads(line) for line in (ROOT / "docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines() if line]
    policy = artifact_rights.load_current_policy()
    artifacts = {}
    for rid, digest in PINS.items():
        found = [row for row in rows if row.get("record_id") == rid and row.get("sha256") == digest]
        if len(found) != 1:
            raise ValueError("candidate missing or ambiguous")
        row = found[0]
        artifact_rights.assert_allowed(row, policy)
        path = ROOT / row["path"]
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to((ROOT / ".cache/mod-research/artifacts").resolve()):
            raise ValueError("unsafe candidate path")
        if path.stat().st_size > 60_000_000 or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("candidate hash or size mismatch")
        artifacts[rid] = (row, path)
    outputs = []
    for rid, klass, mode in (
        ("manifest:001366", "com.gregtechceu.gtceucompat.GTCEuTransformer", ["-c", "-p"]),
        ("manifest:001025", "com.gregtechceu.gtceu.integration.kjs.recipe.GTShapedRecipeSchema", ["-p"]),
    ):
        outputs.append(subprocess.run(["javap", *mode, "-classpath", str(artifacts[rid][1]), klass],
                                      capture_output=True, text=True, encoding="utf8", errors="replace",
                                      timeout=30, check=True).stdout)
    if any(hashlib.sha256(path.read_bytes()).hexdigest() != PINS[rid] for rid, (_, path) in artifacts.items()) or artifact_rights.load_current_policy() != policy:
        raise ValueError("candidate or rights policy changed")
    result = anchors(*outputs)
    if not all(result.values()):
        raise ValueError("expected anchors differ: " + repr(result))
    return {"anchors": result, "candidates": {rid: {"version": row["version"], "sha256": PINS[rid], "source_url": row["source_url"]} for rid, (row, _) in artifacts.items()},
            "scope": "Exact unselected static bytecode anchors only; transformation execution, ordering and recipe behavior are unverified."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", required=True, action="store_true")
    parser.parse_args()
    print(json.dumps(inspect(), sort_keys=True))
    print("PASS: candidate transformation anchors only")

if __name__ == "__main__":
    main()
