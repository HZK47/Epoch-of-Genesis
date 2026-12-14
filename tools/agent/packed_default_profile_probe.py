"""Static profile-initialization anchors for two exact unselected candidates.

No Minecraft or mod code is executed. Mixin application and runtime ordering
remain unverified.
"""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights,jar_audit

CANDIDATES={
    "packed":("manifest:000888","10c6f4dc6ce09961e282113b9994da6b28806952f2962c199d6c2159dd026478"),
    "defaults":("manifest:000736","d12790dc1f0857778d282c00ad5be56882ac6fce44769c1f012be09b5604874a"),
}
CLASSES={
    "packed":["io.github.fishstiz.packed_packs.transform.mixin.overrides.OptionsMixin",
              "io.github.fishstiz.packed_packs.config.DevConfig",
              "io.github.fishstiz.packed_packs.config.DevConfig$ResourcePacks",
              "io.github.fishstiz.packed_packs.config.VersionState"],
    "defaults":["net.blay09.mods.defaultoptions.mixin.OptionsMixin",
                "net.blay09.mods.defaultoptions.resources.DefaultResourcePacksHandler"],
}
REPORT=ROOT/"docs/research/packed-default-profile-evidence.json"

def section(text,signature):
    start=text.find(signature)
    if start<0:raise ValueError("Missing method: "+signature)
    end=re.search(r"\n  (?:public |private |protected |static \{\})|\n\}",text[start+len(signature):])
    return text[start:] if end is None else text[start:start+len(signature)+end.start()]

def ordered(text,pattern,message):
    if not re.search(pattern,text,re.S):raise ValueError(message)

def check_anchors(outputs):
    packed=outputs["packed:io.github.fishstiz.packed_packs.transform.mixin.overrides.OptionsMixin"]
    apply=section(packed,"  private void applyDefaultProfile(")
    ordered(apply,r"File\.exists:\(\)Z.*?ifeq\s+22.*?packed_packs\$shouldCheckVersion:\(\)Z.*?ifeq\s+83.*?VersionState\.getPreviousVersion:\(\)I.*?ifne\s+83.*?ProfileManager\.clientResources:.*?ProfileManager\.getDefault:.*?ifnull\s+83.*?java/util/List\.clear:.*?Profile\.getPackIds:.*?java/util/List\.reversed:.*?java/util/List\.addAll:", "Packed Packs default-profile branch changed")
    ordered(apply,r"org\.spongepowered\.asm\.mixin\.injection\.Inject\(\s+method=\[\"<init>\"\].*?value=\"TAIL\"","Packed Packs constructor injection changed")
    if "value=[class Lnet/minecraft/client/Options;]" not in packed:raise ValueError("Packed Packs target class changed")
    check=section(packed,"  private static boolean packed_packs$shouldCheckVersion(")
    ordered(check,r"getLoadDefaultCondition:.*?NO_OPTIONS_OR_VERSION_FILE:.*?if_acmpne","Packed Packs condition selection changed")
    config=outputs["packed:io.github.fishstiz.packed_packs.config.DevConfig"]
    factory=section(config,"  private static io.github.fishstiz.packed_packs.config.DevConfig lambda$static$0(")
    ordered(factory,r"NO_OPTIONS_OR_VERSION_FILE:.*?setLoadDefaultCondition:","New-config supplier changed")
    ordered(config,r"static \{\};.*?InvokeDynamic #0:get:.*?JsonLoader\.loadOrDefault:.*?BootstrapMethods:.*?REF_invokeStatic io/github/fishstiz/packed_packs/config/DevConfig\.lambda\$static\$0:","Supplier linkage changed")
    resource=outputs["packed:io.github.fishstiz.packed_packs.config.DevConfig$ResourcePacks"]
    ctor=section(resource,"  public io.github.fishstiz.packed_packs.config.DevConfig$ResourcePacks(")
    ordered(ctor,r"NO_OPTIONS_FILE:.*?loadDefaultCondition:","Existing-config field default changed")
    state=outputs["packed:io.github.fishstiz.packed_packs.config.VersionState"]
    if "String __version.json" not in state:raise ValueError("Version-state filename changed")
    clinit=section(state,"  static {};")
    ordered(clinit,r"JsonLoader\.loadOrDefault:.*?getfield.*?version:I.*?putfield.*?previousVersion:I.*?iconst_1.*?putfield.*?version:I","Version-state initialization changed")
    other=outputs["defaults:net.blay09.mods.defaultoptions.resources.DefaultResourcePacksHandler"]
    guard=section(other,"  public boolean shouldLoadDefaults(")
    ordered(guard,r"hasDefaults:.*?ifeq.*?DefaultOptionsJournal\.load:.*?String resource-packs.*?DefaultOptionsJournal\.contains:.*?ifne","Default Options journal guard changed")
    load=section(other,"  public void loadDefaults(")
    ordered(load,r"defaultResourcePacks:.*?resolveConfiguredPacks:.*?PackRepository\.setSelected:.*?Options\.updateResourcePacks:.*?DefaultOptionsJournal\.load:.*?DefaultOptionsJournal\.markApplied:","Default Options application path changed")
    mixin=outputs["defaults:net.blay09.mods.defaultoptions.mixin.OptionsMixin"]
    if "value=[class Lnet/minecraft/client/Options;]" not in mixin:raise ValueError("Default Options target class changed")
    method=section(mixin,"  private void load(")
    ordered(method,r"org\.spongepowered\.asm\.mixin\.injection\.Inject\(\s+method=\[\"load\(\)V\"\].*?value=\"HEAD\"","Default Options load injection changed")
    return {"packed_constructor_conditional_profile_list_replacement":True,
            "packed_new_config_supplier_and_old_condition_field":True,
            "packed_version_state_filename_and_prior_version":True,
            "default_options_journal_guard_and_selection_path":True,
            "declared_options_mixin_anchors":True}

def inspect(root):
    root=root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root/".git").exists():raise ValueError("Input root must contain this worktree and its Git repository")
    artifact_rights.POLICY_PATH=root/"docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH=root/"docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH=root/"docs/research/artifact-acquisition-backlog.jsonl"
    policy=artifact_rights.load_current_policy()
    artifacts={};outputs={}
    for label,(record,sha) in CANDIDATES.items():
        artifact_rights.assert_allowed({"record_id":record,"sha256":sha},policy)
        directory=(root/".cache/mod-research/artifacts").resolve()
        path=(directory/(record.replace(":","-")+"--"+sha+".jar")).resolve()
        if not path.is_relative_to(directory):raise ValueError("Candidate path escapes cache")
        if path.stat().st_size>jar_audit.MAX_ARCHIVE:raise ValueError("Candidate exceeds archive limit")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest()!=sha:raise ValueError("Candidate SHA-256 mismatch")
        hashes={}
        with zipfile.ZipFile(path) as archive:
            jar_audit.validate_entries(archive.infolist())
            for cls in CLASSES[label]:
                info=archive.getinfo(cls.replace(".","/")+".class")
                hashes[cls]=hashlib.sha256(jar_audit.read_limited(archive,info,jar_audit.MAX_CLASS)).hexdigest()
        for cls in CLASSES[label]:
            result=subprocess.run(["javap","-c","-p","-v","-classpath",str(path),cls],capture_output=True,text=True,timeout=30,check=True)
            if len(result.stdout)>1000000:raise ValueError("Disassembly output exceeds guard")
            outputs[label+":"+cls]=result.stdout
        with path.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest()!=sha:raise ValueError("Candidate changed during inspection")
        artifacts[label]={"record_id":record,"sha256":sha,"class_sha256":hashes}
    return {"schema":"eog-packed-default-profile-static/v1","candidates":artifacts,"anchors":check_anchors(outputs),
            "limits":"Exact unselected candidates only. Static branches and annotation targets do not establish Mixin application, startup ordering, effective configuration, runtime profile selection or world behavior."}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--input-root",type=Path,required=True)
    mode=parser.add_mutually_exclusive_group(required=True);mode.add_argument("--write",action="store_true");mode.add_argument("--check",action="store_true")
    args=parser.parse_args()
    try:
        data=inspect(args.input_root)
        if args.write:REPORT.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n",encoding="utf-8",newline="\n")
        elif json.loads(REPORT.read_text(encoding="utf-8"))!=data:raise ValueError("Evidence differs from static probe")
        print("Profile initialization static anchors verified; runtime remains untested.")
        return 0
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,zipfile.BadZipFile) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
