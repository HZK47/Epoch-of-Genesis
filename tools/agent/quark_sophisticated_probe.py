"""Inspect Quark's default screen eligibility and Sophisticated candidate screen declarations."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights

PINS = {
    "manifest:000636": "adb7445c1a7a0fdf27b5d5ab36e5b691303cbb477de274211935ab6cca912a29",
    "manifest:000141": "3d5d0bc3912b3a340431fbee6540152a73f78d17c5e32b3f2e717e3a0d743988",
    "manifest:000143": "a9d488f07a4951f131c3144c2f7d3678f69e6272584d15b1fa5b746b87268b19",
    "manifest:000142": "cdaa3d6e62ed490c3ae8ec517cb4f1cd194d2d5b2bdb0e1cfc9c7ae69a027688",
}
SCREENS = (
    "net.p3pp3rf1y.sophisticatedbackpacks.client.gui.BackpackScreen",
    "net.p3pp3rf1y.sophisticatedstorage.client.gui.StorageScreen",
)
MAX_JAR = 80_000_000
MAX_OUTPUT = 2_000_000

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def canonical(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()

def configure(base):
    base = Path(base).resolve(strict=True)
    if not ROOT.is_relative_to(base) or not (base / ".git").exists():
        raise ValueError("input root must enclose this worktree")
    for name in ("artifact-rights-hold.json", "artifact-catalog.jsonl", "artifact-acquisition-backlog.jsonl"):
        if canonical(ROOT / "docs/research" / name) != canonical(base / "docs/research" / name):
            raise ValueError("input root and worktree policy or catalog differ")
    artifact_rights.POLICY_PATH = base / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = base / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = base / "docs/research/artifact-acquisition-backlog.jsonl"
    return base

def method(output, name):
    pattern = r"(?ms)^  (?:public|private|protected) [^\n]*\b" + re.escape(name) + r"\([^\n]*\);\n.*?(?=^  (?:public|private|protected|static) |\n\})"
    match = re.search(pattern, output)
    if not match:
        raise ValueError("method body missing: " + name)
    return match.group(0)

def assess(config, handler, screen_headers):
    stat = config.split("  static {};", 1)
    if len(stat) != 2:
        raise ValueError("static initializer missing")
    init = stat[1]
    allow_prefix = init.split("Field STATIC_ALLOWED_SCREENS:", 1)
    if len(allow_prefix) != 2:
        raise ValueError("static allow list missing")
    allowed_names = re.findall(r"// String ([^\r\n]+)", allow_prefix[0])
    allow_default = bool(re.search(r"Lists\.newArrayList:\(\)Ljava/util/ArrayList;\s*\n\s*\d+:\s+putstatic[^\n]*Field allowedScreens:", init))
    blacklist_default_false = bool(re.search(r"iconst_0\s*\n\s*\d+:\s+putstatic[^\n]*Field useScreenListBlacklist:", init))
    eligibility = method(config, "isScreenAllowed")
    init_gui = method(handler, "initGui")
    return {
        "default_extra_allowed_screens_empty": allow_default,
        "default_blacklist_mode_false": blacklist_default_false,
        "screens_absent_from_static_allowlist": all(x not in allowed_names for x in SCREENS),
        "eligibility_reads_class_and_lists": all(s in eligibility for s in (
            "java/lang/Class.getName", "java/lang/String.startsWith", "Field STATIC_ALLOWED_SCREENS",
            "Field STATIC_DENIED_SCREENS", "Field allowedScreens", "Field useScreenListBlacklist")),
        "button_init_checks_marker_or_eligibility": all(s in init_gui for s in (
            "class org/violetmoon/quark/api/IQuarkButtonAllowed", "QuarkGeneralConfig.isScreenAllowed",
            "InventoryTransferHandler.accepts", "Method applyProviders")),
        "screens_have_common_storage_superclass": all("sophisticatedcore.client.gui.StorageScreenBase" in x for x in screen_headers),
        "screen_declarations_do_not_directly_name_quark_marker": all("IQuarkButtonAllowed" not in x for x in screen_headers),
        "static_allowed_screen_names": allowed_names,
    }

def inspect(base):
    base = configure(base)
    rows = [json.loads(x) for x in (ROOT / "docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines() if x]
    policy = artifact_rights.load_current_policy()
    artifacts = {}
    for rid, sha in PINS.items():
        found = [r for r in rows if r.get("record_id") == rid and r.get("sha256") == sha]
        if len(found) != 1:
            raise ValueError("candidate missing or ambiguous: " + rid)
        row = found[0]
        artifact_rights.assert_allowed(row, policy)
        path = base / row["path"]
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to((base / ".cache/mod-research/artifacts").resolve()):
            raise ValueError("unsafe artifact path")
        if path.stat().st_size > MAX_JAR or digest(path) != sha:
            raise ValueError("candidate hash or size mismatch")
        artifacts[rid] = (row, path)
    def javap(rid, klass):
        result = subprocess.run(["javap", "-c", "-p", "-classpath", str(artifacts[rid][1]), klass],
                                text=True, encoding="utf8", errors="replace", capture_output=True, timeout=30, check=True)
        if len(result.stdout) > MAX_OUTPUT:
            raise ValueError("disassembly output budget exceeded")
        return result.stdout
    config = javap("manifest:000636", "org.violetmoon.quark.base.config.QuarkGeneralConfig")
    handler = javap("manifest:000636", "org.violetmoon.quark.base.client.handler.InventoryButtonHandler")
    backpack = javap("manifest:000141", SCREENS[0])
    storage = javap("manifest:000143", SCREENS[1])
    base_screen = javap("manifest:000142", "net.p3pp3rf1y.sophisticatedcore.client.gui.StorageScreenBase")
    headers = [x.splitlines()[1] for x in (backpack, storage, base_screen)]
    result = assess(config, handler, headers[:2])
    result["storage_base_extends_vanilla_screen"] = "net.minecraft.client.gui.screens.inventory.AbstractContainerScreen" in headers[2]
    result["storage_base_does_not_directly_name_quark_marker"] = "IQuarkButtonAllowed" not in headers[2]
    if not all(v for k, v in result.items() if k != "static_allowed_screen_names"):
        raise ValueError("expected static anchors differ")
    for rid, (_, path) in artifacts.items():
        if digest(path) != PINS[rid]:
            raise ValueError("candidate changed during inspection")
    if artifact_rights.load_current_policy() != policy:
        raise ValueError("rights policy changed")
    return {"anchors": result, "screen_declarations": headers,
            "candidates": {rid: {"version": row["version"], "sha256": PINS[rid], "source_url": row["source_url"]}
                           for rid, (row, _) in artifacts.items()},
            "scope": "Static defaults and direct declarations only; runtime config, transformed interfaces, screen instances, other mods, and actual item conservation are unverified."}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root", default="C:/EoG")
    p.add_argument("--check", action="store_true", required=True)
    args = p.parse_args()
    print(json.dumps(inspect(args.input_root), sort_keys=True))
    print("PASS: candidate screen and config bytecode anchors only")

if __name__ == "__main__":
    main()
