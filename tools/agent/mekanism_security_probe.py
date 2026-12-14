"""Inspect exact Mekanism authorization-related bytecode without executing mod code."""
import hashlib, json, re, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights
RID="manifest:000160"
SHA="004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43"
CLASSES=("mekanism.common.network.to_server.PacketAddTrusted","mekanism.common.network.PacketUtils","mekanism.common.tile.TileEntitySecurityDesk")

def section(text,start,end):
    match=re.search(start+r"(.*?)"+end,text,re.MULTILINE|re.DOTALL)
    if not match:raise ValueError("method boundary missing")
    return match.group(1)

def evaluate(outputs):
    handler=section(outputs[0],r"^  public void handle\(",r"^  public final java.lang.String toString\(")
    lookup=section(outputs[1],r"^  public static net.minecraft.world.level.block.entity.BlockEntity blockEntity\(net.neoforged.neoforge.network.handling.IPayloadContext, net.minecraft.core.BlockPos\);",r"^  public static net.minecraft.world.level.block.entity.BlockEntity blockEntity\(net.neoforged.neoforge.network.handling.IPayloadContext, long\);")
    update=section(outputs[2],r"^  public void addTrusted\(java.lang.String\);",r"^  public mekanism.common.lib.security.SecurityFrequency getFreq\(")
    for anchor in ("String.isEmpty","InputValidator.test","PacketUtils.blockEntity","TileEntitySecurityDesk.addTrusted"):
        if anchor not in handler:raise ValueError("handler anchor missing: "+anchor)
    for anchor in ("IPayloadContext.player","Player.level","WorldUtils.getTileEntity"):
        if anchor not in lookup:raise ValueError("lookup anchor missing: "+anchor)
    for anchor in ("GameProfileCache.get","SecurityFrequency.addTrusted"):
        if anchor not in update:raise ValueError("update anchor missing: "+anchor)
    direct_security_terms=("SecurityUtils","canAccess","isOwner","isAuthorized")
    if any(term in handler for term in direct_security_terms):
        raise ValueError("direct handler authorization anchor changed; review required")
    return {"handler_validates_name_and_calls_block_lookup_and_trust_update":True,
            "no_common_direct_authorization_symbols_in_handler":True,
            "lookup_uses_player_level_and_world_lookup":True,
            "desk_update_accepts_name_and_updates_security_frequency":True,
            "scope":"Three exact static method bodies only; packet routing, delegated helpers, caller reachability and runtime authorization are not established."}

def inspect(root):
    rows=[json.loads(x) for x in (root/"docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines()]
    matches=[r for r in rows if r.get("record_id")==RID and r.get("sha256")==SHA]
    if len(matches)!=1:raise ValueError("candidate identity missing or ambiguous")
    row=matches[0]
    policy=artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id":RID,"sha256":SHA},policy)
    path=root/row["path"]
    if path.is_symlink() or not path.resolve().is_relative_to((root/".cache/mod-research/artifacts").resolve()):raise ValueError("unsafe artifact path")
    if path.stat().st_size>100_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=SHA:raise ValueError("candidate hash or size mismatch")
    javap=shutil.which("javap")
    if not javap:raise ValueError("javap unavailable")
    outputs=[]
    for cls in CLASSES:
        if artifact_rights.load_current_policy()!=policy:raise ValueError("rights policy changed")
        result=subprocess.run([javap,"-classpath",str(path),"-c","-p",cls],cwd=root,capture_output=True,text=True,encoding="utf8",errors="replace",timeout=30)
        if result.returncode:raise ValueError("javap failed: "+cls)
        outputs.append(result.stdout)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=SHA or artifact_rights.load_current_policy()!=policy:raise ValueError("candidate or policy changed")
    return evaluate(outputs)

if __name__=="__main__":
    if sys.argv[1:]!=["--check"]:raise SystemExit("usage: python tools/agent/mekanism_security_probe.py --check")
    print(json.dumps(inspect(ROOT),sort_keys=True))
    print("PASS: static method anchors only; no mod or network execution")
