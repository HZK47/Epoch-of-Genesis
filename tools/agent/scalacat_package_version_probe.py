"""Test the pinned loader's package-version helper with inert manifests, not mod code."""
from __future__ import annotations
import argparse, hashlib, json, os, subprocess, sys, tempfile, xml.etree.ElementTree as ET, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights, jar_audit

RID="manifest:001344"
SHA="48cc7a8b4448d539aa7f4b56ae899b1484ec40ed8481af56818416726ee01193"
MANIFEST_SHA="be0b5929da94ffd4a2e516ce766edcf8c0207bca51842f89a421143d666515a9"
SEC_BINARY=".tools/gradle/caches/modules-2/files-2.1/cpw.mods/securejarhandler/3.0.8/c0ef95cecd8699a0449053ac7d9c160748d902cd/securejarhandler-3.0.8.jar"
SEC_SHA="945c63d6deafc821616b0380c23867d9b8c2852438f8a6df72732ab933fc587d"
SEC_SRC=".cache/mod-research/references/securejarhandler-3.0.8-sources--a08fff82e5f907434ad3c210d05b39b946994f245959b3eb6ca018f220fb676f.jar"
SEC_SRC_SHA="a08fff82e5f907434ad3c210d05b39b946994f245959b3eb6ca018f220fb676f"
NF_MODULE=".tools/gradle/caches/modules-2/files-2.1/net.neoforged/neoforge/21.1.268/f10cc0af12cf0c15a1a5e8a74efcc4bc3ab326f1/neoforge-21.1.268.module"
NF_MODULE_SHA="35f06271562878cb0938a41add4c86bdef9c76fc33b7392ad55f8661fbe5eb1a"
FML_POM=".tools/gradle/caches/modules-2/files-2.1/net.neoforged.fancymodloader/loader/4.0.45/c65a176a8b16f8f6d24f16dcf42f0a53af682642/loader-4.0.45.pom"
FML_POM_SHA="25bf9d8368bb90e34d7aba0cf45b652ee4ece8a9e5e4723e1a951c59fa8fdf5e"
OUTPUT=ROOT/"docs/research/scalacat-package-version-evidence.json"
FIXTURE=ROOT/"tools/agent/ScalaPackageProbe.java"
MAX_ARCHIVE=32*1024*1024
EXPECTED={"actual_main":"3.7.1-build-11","actual_package_override":"<null>",
          "actual_helper":"3.7.1-build-11","missing_control":"<null>",
          "override_control":"9.8.7","already_defined_control":"3.7.1-build-11"}


def checked(root,relative,expected,limit=MAX_ARCHIVE):
    path=(root/relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size>limit:
        raise ValueError("Input outside project or too large")
    with path.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=expected:
            raise ValueError("Input SHA-256 mismatch: "+str(relative))
    return path


def parse_output(raw):
    output={}
    for line in raw.splitlines():
        if line.count("\t")!=1:raise ValueError("Unexpected probe output")
        key,value=line.split("\t",1)
        if key in output:raise ValueError("Duplicate probe result")
        output[key]=value
    if output!=EXPECTED:raise ValueError("Package helper controls or manifest results changed")
    return output


def inspect(input_root):
    root=input_root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root/".git").exists():
        raise ValueError("Input must contain the project worktree and Git repository")
    artifact_rights.POLICY_PATH=root/"docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH=root/"docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH=root/"docs/research/artifact-acquisition-backlog.jsonl"
    policy=artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id":RID,"sha256":SHA},policy)
    provider=checked(root,".cache/mod-research/artifacts/manifest-001344--"+SHA+".jar",SHA)
    binary=checked(root,SEC_BINARY,SEC_SHA)
    source=checked(root,SEC_SRC,SEC_SRC_SHA)
    nfmeta=checked(root,NF_MODULE,NF_MODULE_SHA,2*1024*1024)
    fmlpom=checked(root,FML_POM,FML_POM_SHA,2*1024*1024)
    with zipfile.ZipFile(provider) as z:
        jar_audit.validate_entries(z.infolist())
        manifest=jar_audit.read_limited(z,z.getinfo("META-INF/MANIFEST.MF"),1024*1024)
        if hashlib.sha256(manifest).hexdigest()!=MANIFEST_SHA:raise ValueError("Provider manifest hash changed")
    with zipfile.ZipFile(source) as z:
        jar_audit.validate_entries(z.infolist())
        helper=jar_audit.read_limited(z,z.getinfo("cpw/mods/cl/ProtectionDomainHelper.java"),131072).decode("utf-8")
        loader=jar_audit.read_limited(z,z.getinfo("cpw/mods/cl/ModuleClassLoader.java"),262144).decode("utf-8")
        for token in ("classLoader.getDefinedPackage(pname)","trustedEntries.apply(path)","implVersion = attr.getValue(Attributes.Name.IMPLEMENTATION_VERSION)","if (implVersion == null)","definePackage.apply"):
            if token not in helper:raise ValueError("Pinned helper source anchor missing")
        for token in ("ProtectionDomainHelper.tryDefinePackage(this, name","modroot.jar().getManifest().getAttributes(t)","defineClass(name, bytes"):
            if token not in loader:raise ValueError("Pinned classloader source anchor missing")
    info=json.loads(nfmeta.read_text(encoding="utf-8"))
    names=sorted(v["name"] for v in info["variants"] if any(
        d.get("group")=="cpw.mods" and d.get("module")=="securejarhandler" and d.get("version",{}).get("requires")=="3.0.8"
        for d in v.get("dependencies",[])))
    if "modDevRuntimeElements" not in names:raise ValueError("NeoForge dependency anchor changed")
    tree=ET.fromstring(fmlpom.read_bytes())
    ns={"m":"http://maven.apache.org/POM/4.0.0"}
    deps=[{"version":dep.findtext("m:version",namespaces=ns),"scope":dep.findtext("m:scope",namespaces=ns)}
          for dep in tree.findall("m:dependencies/m:dependency",ns)
          if dep.findtext("m:groupId",namespaces=ns)=="cpw.mods" and dep.findtext("m:artifactId",namespaces=ns)=="securejarhandler"]
    if deps!=[{"version":"3.0.7","scope":"runtime"}]:raise ValueError("FML POM dependency anchor changed")
    if not FIXTURE.is_file() or not FIXTURE.resolve().is_relative_to(ROOT):raise ValueError("Missing fixture")
    tmp=ROOT/".tmp";tmp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="scala-package-version-",dir=tmp) as directory:
        temp=Path(directory);path=temp/"provider-manifest.mf";path.write_bytes(manifest)
        compile_result=subprocess.run(["javac","-proc:none","-encoding","UTF-8","-cp",str(binary),"-d",str(temp),str(FIXTURE)],
                                      capture_output=True,text=True,timeout=30,check=True)
        run=subprocess.run(["java","-Xmx128m","--add-opens=java.base/java.lang.invoke=ALL-UNNAMED",
                            "-cp",str(temp)+os.pathsep+str(binary),"cpw.mods.cl.ScalaPackageProbe",str(path)],
                           capture_output=True,text=True,encoding="utf-8",timeout=30,check=True)
        if len(run.stdout)>4096 or len(run.stderr)>65536:raise ValueError("Probe output limit exceeded")
        observed=parse_output(run.stdout)
    checked(root,".cache/mod-research/artifacts/manifest-001344--"+SHA+".jar",SHA)
    checked(root,SEC_BINARY,SEC_SHA)
    return {"schema":"eog-scalacat-package-version/v1",
            "provider":{"record_id":RID,"sha256":SHA,"manifest_sha256":MANIFEST_SHA},
            "securejarhandler":{"version":"3.0.8","binary_sha256":SEC_SHA,"source_sha256":SEC_SRC_SHA},
            "neoforge_module":{"version":"21.1.268","sha256":NF_MODULE_SHA,"variants_requiring_securejarhandler_3_0_8":names},
            "fml_pom":{"version":"4.0.45","sha256":FML_POM_SHA,"declared_securejarhandler":"3.0.7","scope":"runtime"},
            "observations":observed,
            "scope":"Only the pinned helper executed in an inert Java fixture using the exact manifest; no provider class, mod or game code ran.",
            "limits":["Assumes this candidate's provider class is first to define the package using this manifest in this classloader.",
                      "Existing package definitions, alternative module roots, transformations, provider discovery and actual loader runtime are not established.",
                      "NeoForge module and FML POM declare different dependency versions; actual runtime resolution is not established.",
                      "Package override and already-defined controls demonstrate why manifest main attributes alone do not prove runtime version."]}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--input-root",type=Path,required=True)
    group=p.add_mutually_exclusive_group(required=True);group.add_argument("--write",action="store_true");group.add_argument("--check",action="store_true")
    args=p.parse_args()
    try:
        result=inspect(args.input_root)
        if args.write:OUTPUT.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",encoding="utf-8",newline="\n")
        elif json.loads(OUTPUT.read_text(encoding="utf-8"))!=result:raise ValueError("Saved evidence differs")
        print("PASS: pinned package helper and Scala provider manifest observations");return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.SubprocessError) as exc:
        print("FAIL:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
