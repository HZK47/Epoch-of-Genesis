"""Inspect exact Cataclysm rift claim checks without running mod code."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights
import jar_audit

CANDIDATES = (
    ("manifest:000003", "371956d0c2e3b56729ee93b955e936875d210e372fe734cdb74326d89ef79875"),
    ("manifest:000576", "46e66d47204a5e4d68e146b23920255d6958a22b10371f7365716b427c75d290"),
)
RIFT = "com.github.L_Ender.cataclysm.entity.AnimationMonster.BossMonsters.The_Leviathan.Dimensional_Rift_Entity"
EVENT = "net.acetheeldritchking.cataclysm_spellbooks.events.ServerEvents"
WRAPPER = "net.acetheeldritchking.cataclysm_spellbooks.compat.FTBChunksCompat"
IMPL = "net.acetheeldritchking.cataclysm_spellbooks.compat.FTBChunksCompatImpl"
CLASSES = {
    RIFT: "3e38396046cae7e8110226a0aaba76d7cd8b2fada3f948ecb0b50de7e09bd78b",
    EVENT: "da50f14844025aadac81e5fe27ab1f129334f22db0cd3c8eae3645e140a594dd",
    WRAPPER: "d792e4646e4865f1f286ad2c260c057b03f656392e642715f66fbc37217a6a79",
    IMPL: "96eab49ca14e2937cb33adeba522ef6c7d6b3fe35a7a184561ad0a10e549e48e",
}
OUT = ROOT / "docs/research/cataclysm-rift-claim-evidence.json"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def method(text, name):
    pattern = (r"(?ms)^  [^\n]*\b" + re.escape(name) +
               r"\([^\n]*\);\s*\n(.*?)(?=^  (?:(?:public|private|protected|static)\b|\})|\Z)")
    matches = re.findall(pattern, text)
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous method: " + name)
    return matches[0]


def ordered(text, tokens):
    pos = 0
    for token in tokens:
        found = text.find(token, pos)
        if found < 0:
            raise ValueError("Missing or reordered instruction: " + token)
        pos = found + len(token)


def validate_disassembly(rift, event, wrapper, impl):
    tick = method(rift, "tick")
    breaking = method(rift, "berserkBlockBreaking")
    handler = method(event, "onEntityGrief")
    direct = method(wrapper, "canModifyBlock")
    detail = method(impl, "canModifyBlock")
    ordered(tick, ("259: aload_0", "260: bipush        15", "262: bipush        15",
                   "264: bipush        15", "266: invokevirtual", "berserkBlockBreaking:(III)V"))
    ordered(breaking, ("Level.isClientSide:Z", "42: invokestatic", "EventHooks.canEntityGrief:",
                      "45: ifeq          323", "48: iload_1", "49: ineg", "52: iload",
                      "55: if_icmpgt", "58: iload_3", "59: ineg", "65: if_icmpgt",
                      "68: iload_2", "69: ineg", "75: if_icmpgt", "99: new", "BlockPos",
                      "BlockState.is:", "RandomSource.nextInt:", "Level.removeBlock:",
                      "Level.setBlock:", "320: goto", "323: return"))
    if breaking.count("EventHooks.canEntityGrief:") != 1 or "canModifyBlock:" in breaking:
        raise ValueError("Unexpected direct protection calls in block loop")
    ordered(handler, ("Entity.hasData:", "Entity.getData:", "Boolean.booleanValue:", "ServerLevel",
                     "Dimensional_Rift_Entity", "Dimensional_Rift_Entity.blockPosition:",
                     "Dimensional_Rift_Entity.getOwner:", "FTBChunksCompat.canModifyBlock:",
                     "EntityMobGriefingEvent.setCanGrief:", "SubscribeEvent"))
    if handler.count("FTBChunksCompat.canModifyBlock:") != 1:
        raise ValueError("Unexpected direct FTB check count in event handler")
    ordered(direct, ("0: getstatic", "LOADED:Z", "3: ifne          8", "6: iconst_1",
                     "7: ireturn", "FTBChunksCompatImpl.canModifyBlock:", "14: ireturn"))
    ordered(detail, ("FTBChunksAPI.api:", "ChunkDimPos", 'ChunkDimPos."<init>":',
                     "ClaimedChunkManager.getChunk:", "ServerPlayer",
                     "FTBChunksWorldConfig.noWilderness:", "ClaimedChunkManager.getBypassProtection:",
                     "FTBChunksProperties.BLOCK_EDIT_MODE:", "ChunkTeamData.canPlayerUse:", "92: iconst_0",
                     "93: ireturn"))
    return {
        "rift_tick_passes_radius_15_on_each_axis": True,
        "single_direct_grief_hook_precedes_offset_loop_and_block_writes": True,
        "spell_marked_rift_handler_checks_rift_position_and_owner": True,
        "ftb_disabled_wrapper_returns_true": True,
        "ftb_enabled_wrapper_uses_chunk_at_supplied_position": True,
    }


def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").exists():
        raise ValueError("Input must contain this project checkout")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    policy = artifact_rights.load_current_policy()
    javap = shutil.which("javap")
    if not javap:
        raise ValueError("Activate the project Java 21 toolchain")
    texts = {}
    for record, expected in CANDIDATES:
        artifact_rights.assert_allowed({"record_id": record, "sha256": expected}, policy)
        path = (root / ".cache/mod-research/artifacts" /
                (record.replace(":", "-") + "--" + expected + ".jar")).resolve(strict=True)
        if not path.is_relative_to(root) or path.stat().st_size > 100_000_000:
            raise ValueError("Candidate path or size invalid")
        if sha(path) != expected:
            raise ValueError("Candidate SHA-256 mismatch: " + record)
        classes = (RIFT,) if record == "manifest:000003" else (EVENT, WRAPPER, IMPL)
        with zipfile.ZipFile(path) as archive:
            jar_audit.validate_entries(archive.infolist())
            for name in classes:
                data = jar_audit.read_limited(archive, archive.getinfo(name.replace(".", "/") + ".class"), jar_audit.MAX_CLASS)
                if hashlib.sha256(data).hexdigest() != CLASSES[name]:
                    raise ValueError("Class SHA-256 mismatch: " + name)
        for name in classes:
            try:
                proc = subprocess.run([javap, "-c", "-p", "-v", "-classpath", str(path), name],
                                      capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
            except subprocess.TimeoutExpired as exc:
                raise ValueError("javap timed out") from exc
            if proc.returncode or len(proc.stdout) > 2_000_000:
                raise ValueError("javap failed or exceeded output limit")
            texts[name] = proc.stdout
        if sha(path) != expected:
            raise ValueError("Candidate changed during inspection: " + record)
    return {
        "schema": "eog-cataclysm-rift-claim/v1", "candidates": dict(CANDIDATES),
        "class_sha256": CLASSES, "flags": validate_disassembly(texts[RIFT], texts[EVENT], texts[WRAPPER], texts[IMPL]),
        "limits": [
            "Exact unselected candidate static bytecode only; no game, loader or mod code executed.",
            "The hook and event handler may not run or be last; other listeners or protection layers can change the result.",
            "Block eligibility, random checks, claim permissions, gamerule, entity owner and effective runtime configurations remain unverified.",
            "A center-position permission check does not establish that out-of-claim blocks were modified, or that a protection breach occurs.",
            "The true-return path when FTB Chunks is absent is an event/gamerule interaction lead, not proof that a specific server overrides its rules.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        result = inspect(args.input_root)
        if args.write:
            OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(OUT.read_text(encoding="utf-8")) != result:
            raise ValueError("Saved evidence differs")
        print("PASS: exact dimensional rift claim-scope evidence")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
