"""Compare exact Thirst/Jade Mixin target bytecode without running either mod."""
from __future__ import annotations
import argparse,hashlib,json,subprocess,sys,zipfile
from pathlib import Path
import artifact_rights
import jar_audit

ROOT=Path(__file__).resolve().parents[2]
OUTPUT=ROOT/'docs/research/thirst-jade-bytecode-evidence.json'
THIRST={'record_id':'excluded:000189','sha256':'f9442733b66b112ea5503caba31e321e8ca8767e2c5a9a4aea8976eea0eba87e',
        'path':'.cache/mod-research/artifacts/excluded-000189--f9442733b66b112ea5503caba31e321e8ca8767e2c5a9a4aea8976eea0eba87e.jar'}
JADE={'record_id':'manifest:000110','sha256':'940af75d04513b07774ae29f3427cb45d2f13a89e6ab7c114415c2dc066ae984',
      'path':'.cache/mod-research/artifacts/manifest-000110--940af75d04513b07774ae29f3427cb45d2f13a89e6ab7c114415c2dc066ae984.jar'}
TARGET='snownee/jade/util/CommonProxy.getFluidName:(Lsnownee/jade/api/fluid/JadeFluidObject;)Lnet/minecraft/network/chat/Component;'
ANNOTATION='Lsnownee/jade/util/CommonProxy;getFluidName(Lsnownee/jade/api/fluid/JadeFluidObject;)Lnet/minecraft/network/chat/Component;'


def compare(thirst_output,jade_output):
    if ('org.spongepowered.asm.mixin.injection.Redirect(' not in thirst_output
        or 'method=["readDefault"]' not in thirst_output
        or 'target="'+ANNOTATION+'"' not in thirst_output
        or 'value=[class Lsnownee/jade/api/view/FluidView;]' not in thirst_output):
        raise ValueError('Expected Thirst Redirect annotation not found')
    sections=[s for s in jade_output.split('  public static ') if s.startswith('snownee.jade.api.view.FluidView readDefault(')]
    if not sections:raise ValueError('Jade readDefault methods not found')
    matching=[s for s in sections if any('invokestatic' in line and ('Method '+TARGET) in line for line in s.splitlines())]
    return {'jade_readDefault_overloads':len(sections),'overloads_with_literal_target_invocation':len(matching)}


def checked(row,policy,member):
    artifact_rights.assert_allowed(row,policy)
    path=jar_audit.local_path(row['path'])
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=row['sha256']:raise ValueError('artifact digest mismatch')
        f.seek(0)
        with zipfile.ZipFile(f) as z:
            infos=z.infolist();jar_audit.validate_entries(infos)
            matches=[x for x in infos if x.filename==member]
            if len(matches)!=1 or matches[0].file_size>2*1024*1024:raise ValueError('missing, ambiguous or oversized class')
    return path


def build():
    catalog=[json.loads(x) for x in (ROOT/'docs/research/artifact-catalog.jsonl').read_text(encoding='utf8').splitlines() if x]
    policy=artifact_rights.load_policy(catalog+[THIRST,JADE])
    thirst=checked(THIRST,policy,'dev/ghen/thirst/foundation/mixin/jade/MixinFluidView.class')
    jade=checked(JADE,policy,'snownee/jade/api/view/FluidView.class')
    outputs=[]
    for path,args in [(thirst,['-v','-p','dev.ghen.thirst.foundation.mixin.jade.MixinFluidView']),
                      (jade,['-c','-p','snownee.jade.api.view.FluidView'])]:
        p=subprocess.run(['javap',*args[:-1],'-classpath',str(path),args[-1]],
                         capture_output=True,text=True,encoding='utf8',timeout=30)
        if p.returncode:raise ValueError('javap failed: '+p.stderr[-500:])
        outputs.append(p.stdout.replace('\r\n','\n'))
    result=compare(*outputs)
    return {'schema':'eog-thirst-jade-bytecode-probe/v1','thirst':THIRST,'jade':JADE,'observed':result,
            'thirst_mixin_target':'snownee.jade.api.view.FluidView',
            'thirst_redirect_method_selector':'readDefault',
            'thirst_redirect_invocation':ANNOTATION,
            'scope':'Unselected excluded Thirst 2.1.5 and unselected Jade 15.11.0 candidate hashes only. Literal bytecode occurrence is not proof that the Mixin is selected, matches at runtime, applies correctly, or that other versions are compatible. No Minecraft or mod code was run.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__);m=parser.add_mutually_exclusive_group(required=True);m.add_argument('--write',action='store_true');m.add_argument('--check',action='store_true');args=parser.parse_args()
    try:
        result=build()
        if args.write:
            OUTPUT.write_text(json.dumps(result,sort_keys=True,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
            print('Wrote exact Thirst/Jade static bytecode evidence.')
        else:
            if json.loads(OUTPUT.read_text(encoding='utf8'))!=result:raise ValueError('Recorded evidence differs')
            print('Thirst/Jade static bytecode evidence matches exact candidate JARs.')
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as e:
        print('ERROR: '+str(e),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
