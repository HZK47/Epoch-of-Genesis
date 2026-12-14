"""Reproduce bounded, rights-gated static evidence for three unselected boat candidates."""
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights,jar_audit

CANDIDATES=[
    ('original','manifest:001046','c3085a8ab45025ff581dbdeba334514611b68d41995cb8685264a595029de969','.cache/mod-research/artifacts/manifest-001046--c3085a8ab45025ff581dbdeba334514611b68d41995cb8685264a595029de969.jar','elocindev.boatbreakfix.forge.mixin.BoatMixin'),
    ('alternative','manifest:001046','10a74d8aaf8e1f3e122fc0db32085e49cf37de175f4c07e71ebf02bacb57c280','.cache/mod-research/alternatives/fixboatbreak--10a74d8aaf8e1f3e122fc0db32085e49cf37de175f4c07e71ebf02bacb57c280.jar','none.alchemy.fixboatbreak.mixin.BoatMixin'),
    ('boatload','manifest:001047','c81119184cbb9b31b5046d0fee31be6e3a2d09a6ded94de4afd13d1e8384936d','.cache/mod-research/artifacts/manifest-001047--c81119184cbb9b31b5046d0fee31be6e3a2d09a6ded94de4afd13d1e8384936d.jar','com.teamabnormals.boatload.core.mixin.BoatMixin')]

def verify_mixin(text,kind):
    if len(text)>1000000:raise ValueError('Disassembly output limit exceeded')
    head='fixboatbreak$skipGroundFallBreak' if kind=='alternative' else 'checkFallDamage'
    found=re.search(r'private void '+re.escape(head)+r'\(double, boolean,.*?RuntimeVisibleAnnotations:.*?(?=\n  (?:private|public|protected) |\n\})',text,re.S)
    if not found:raise ValueError('Missing target method')
    method=found.group(0)
    for needle in ('method=["checkFallDamage"]','value="HEAD"','Lnet/minecraft/world/entity/vehicle/Boat;'):
        if needle not in (text if needle.startswith('Lnet/') else method):raise ValueError('Missing Mixin target/injection anchor')
    if kind in ('original','alternative'):
        if not re.search(r'0: iload_3\s+1: ifeq\s+9\s+4: aload\s+6\s+6: invokevirtual[^\n]+CallbackInfo\.cancel:\(\)V\s+9: return',method):raise ValueError('Conditional cancellation changed')
        if 'cancellable=true' not in method:raise ValueError('Cancellation annotation missing')
    else:
        for needle in ('BoatloadConfig$Common.boatFallDamage','resetFallDistance:()V','fallDistance:F'):
            if needle not in method:raise ValueError('Boatload state handling changed')

def verify_config(text):
    if not re.search(r'String Boat fall damage\s+\d+: iconst_0\s+\d+: invokevirtual[^\n]+ModConfigSpec\$Builder\.define:.*?putfield[^\n]+boatFallDamage:',text,re.S):raise ValueError('Boatload default setting changed')

def inspect(root):
    root=root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root/'.git').exists():raise ValueError('Invalid project input root')
    artifact_rights.POLICY_PATH=root/'docs/research/artifact-rights-hold.json'
    artifact_rights.CATALOG_PATH=root/'docs/research/artifact-catalog.jsonl'
    artifact_rights.BACKLOG_PATH=root/'docs/research/artifact-acquisition-backlog.jsonl'
    policy=artifact_rights.load_current_policy();evidence=[]
    for kind,rid,sha,rel,cls in CANDIDATES:
        artifact_rights.assert_allowed({'record_id':rid,'sha256':sha},policy)
        p=(root/rel).resolve()
        if not p.is_relative_to((root/'.cache/mod-research').resolve()) or p.stat().st_size>jar_audit.MAX_ARCHIVE:raise ValueError('Invalid archive path or size')
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=sha:raise ValueError('Candidate SHA-256 mismatch')
        with zipfile.ZipFile(p) as z:
            jar_audit.validate_entries(z.infolist())
            info=z.getinfo(cls.replace('.','/')+'.class')
            class_sha=hashlib.sha256(jar_audit.read_limited(z,info,jar_audit.MAX_CLASS)).hexdigest()
            metadata={}
            if kind=='alternative':
                cfg=json.loads(jar_audit.read_limited(z,z.getinfo('fixboatbreak.mixins.json'),65536))
                metadata={'required':cfg['required'],'refmap':cfg['refmap'],'refmap_present':cfg['refmap'] in z.namelist()}
                if metadata!={'required':True,'refmap':'fixboatbreak.refmap.json','refmap_present':False}:raise ValueError('Alternative Mixin metadata changed')
        def javap(classname):
            res=subprocess.run(['javap','-v','-p','-c','-classpath',str(p),classname],capture_output=True,text=True,timeout=30,check=True)
            return res.stdout
        verify_mixin(javap(cls),kind)
        if kind=='boatload':verify_config(javap('com.teamabnormals.boatload.core.BoatloadConfig$Common'))
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=sha:raise ValueError('Archive changed during inspection')
        evidence.append({'kind':kind,'record_id':rid,'sha256':sha,'class':cls,'class_sha256':class_sha,'metadata':metadata})
    return {'schema':'eog-boat-fall-probe/v1','candidates':evidence,'observation':'All three exact candidate mixins name Boat.checkFallDamage HEAD. Original and separate alternative contain onGround-conditional cancellation; Boatload reads its boat fall damage setting and conditionally calls resetFallDistance. Boatload configuration default is false.','limits':'Unselected candidates; static evidence only. Mixin order, loading and gameplay are unverified. Alternative is a distinct project, not a replacement or identity match; missing refmap is not proof of failure.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--input-root',type=Path,required=True);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');a=p.parse_args()
    try:
        text=json.dumps(inspect(a.input_root),indent=2,sort_keys=True)+'\n';output=ROOT/'docs/research/boat-fall-evidence.json'
        if a.write:output.write_text(text,encoding='utf-8',newline='\n')
        elif output.read_text(encoding='utf-8').replace('\r\n','\n')!=text:raise ValueError('Evidence stale')
        print('Boat-fall static evidence verified.')
        return 0
    except (OSError,ValueError,KeyError,subprocess.SubprocessError,zipfile.BadZipFile) as e:print('ERROR:',e,file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
