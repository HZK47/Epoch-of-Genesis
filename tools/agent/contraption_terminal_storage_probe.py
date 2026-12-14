"""Inspect an exact unselected Create terminal / Tom's Storage candidate pair.

This bounded static probe does not launch Minecraft, load mod classes or prove Mixin
application, cross-mod binary compatibility, inventory conservation or crash absence.
"""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys, tomllib, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights, jar_audit

CANDIDATES={
 'addon':('manifest:000953','ce67a1d5543a1629460bcfd530f595e024fc89ebb7861bf1094aa398df19d9ee'),
 'storage':('manifest:000979','a703e28391b914298223a515238c8729007606f2f967a83b65b8d5cb39e0789d'),
}
CLASSES={
 'addon':[
  'com.tom.createterminal.menu.ITerminal$ITerminalImpl',
  'com.tom.createterminal.mixin.StorageTerminalBlockEntityAccessor',
  'com.tom.createterminal.mixin.CraftingTerminalBlockEntityAccessor'],
 'storage':[
  'com.tom.storagemod.util.WorldStates',
  'com.tom.storagemod.inventory.IInventoryAccess$IInventoryChangeTracker',
  'com.tom.storagemod.block.entity.StorageTerminalBlockEntity',
  'com.tom.storagemod.block.entity.CraftingTerminalBlockEntity'],
}
REPORT=ROOT/'docs/research/contraption-terminal-storage-static-evidence.json'
MAX_META=65536

def check_anchors(outputs):
    """Check a narrow set of literal declaration and annotation anchors."""
    calls=outputs['addon:com.tom.createterminal.menu.ITerminal$ITerminalImpl']
    tracker='(Lnet/neoforged/neoforge/items/IItemHandler;)Lcom/tom/storagemod/inventory/IInventoryAccess$IInventoryChangeTracker;'
    if 'com/tom/storagemod/util/WorldStates.getTracker:'+tracker not in calls:
        raise ValueError('Addon tracker invocation missing')
    if 'com/tom/storagemod/inventory/IInventoryAccess$IInventoryChangeTracker.streamWrappedStacks:(Z)Ljava/util/stream/Stream;' not in calls:
        raise ValueError('Addon stream invocation missing')
    world=outputs['storage:com.tom.storagemod.util.WorldStates']
    inv=outputs['storage:com.tom.storagemod.inventory.IInventoryAccess$IInventoryChangeTracker']
    if not re.search(r'\bgetTracker\([^\n]*\);\s+descriptor: '+re.escape(tracker),world):
        raise ValueError('Storage tracker declaration missing')
    if not re.search(r'\bstreamWrappedStacks\(boolean\);\s+descriptor: \(Z\)Ljava/util/stream/Stream;',inv):
        raise ValueError('Storage stream declaration missing')
    targets=[('StorageTerminalBlockEntityAccessor','StorageTerminalBlockEntity',{'slotCount':'I','freeCount':'I'}),
             ('CraftingTerminalBlockEntityAccessor','CraftingTerminalBlockEntity',{'craftingCooldown':'I'})]
    for mixin,target,fields in targets:
        accessor=outputs['addon:com.tom.createterminal.mixin.'+mixin]
        obj=outputs['storage:com.tom.storagemod.block.entity.'+target]
        if 'value=[class Lcom/tom/storagemod/block/entity/'+target+';]' not in accessor or 'remap=false' not in accessor:
            raise ValueError('Mixin target annotation missing')
        for field,desc in fields.items():
            setter='set'+field[0].upper()+field[1:]
            pattern=r'public abstract void '+setter+r'\(int\);\s+descriptor: \(I\)V(?:(?!\n\s*public abstract).)*?org\.spongepowered\.asm\.mixin\.gen\.Accessor'
            if not re.search(pattern,accessor,re.S):raise ValueError('Accessor declaration missing: '+setter)
            if not re.search(r'private int '+field+r';\s+descriptor: '+desc,obj):raise ValueError('Target field missing: '+field)
    return {'tracker_reference_and_declaration':True,'stream_reference_and_declaration':True,
            'mixin_target_and_selected_field_descriptors':True}

def read_archive(root,record,sha,classes,policy):
    artifact_rights.assert_allowed({'record_id':record,'sha256':sha},policy)
    path=(root/'.cache/mod-research/artifacts'/(record.replace(':','-')+'--'+sha+'.jar')).resolve()
    if not path.is_relative_to((root/'.cache/mod-research/artifacts').resolve()):raise ValueError('Artifact path escapes cache')
    if path.stat().st_size>jar_audit.MAX_ARCHIVE:raise ValueError('Archive size exceeds guard')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError('Candidate SHA-256 mismatch')
    hashes={};metadata={}
    with zipfile.ZipFile(path) as archive:
        jar_audit.validate_entries(archive.infolist())
        for cls in classes:
            info=archive.getinfo(cls.replace('.','/')+'.class')
            hashes[cls]=hashlib.sha256(jar_audit.read_limited(archive,info,jar_audit.MAX_CLASS)).hexdigest()
        if record=='manifest:000953':
            metadata['toml']=tomllib.loads(jar_audit.read_limited(archive,archive.getinfo('META-INF/neoforge.mods.toml'),MAX_META).decode('utf-8'))
            metadata['mixin']=json.loads(jar_audit.read_limited(archive,archive.getinfo('cct.mixins.json'),MAX_META))
    return path,hashes,metadata

def inspect(root):
    root=root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root/'.git').exists():raise ValueError('Input root must contain this worktree and its Git repository')
    artifact_rights.POLICY_PATH=root/'docs/research/artifact-rights-hold.json'
    artifact_rights.CATALOG_PATH=root/'docs/research/artifact-catalog.jsonl'
    artifact_rights.BACKLOG_PATH=root/'docs/research/artifact-acquisition-backlog.jsonl'
    policy=artifact_rights.load_current_policy()
    artifacts={};outputs={}
    for name,(record,sha) in CANDIDATES.items():
        path,hashes,metadata=read_archive(root,record,sha,CLASSES[name],policy)
        artifacts[name]={'record_id':record,'sha256':sha,'class_sha256':hashes}
        if name=='addon':
            toml=metadata['toml']; config=metadata['mixin']
            deps={d['modId']:d for d in toml['dependencies']['createcontraptionterminals']}
            if [(m['modId'],m['version']) for m in toml['mods']]!=[('createcontraptionterminals','1.4.0')]:raise ValueError('Addon metadata version changed')
            if deps['toms_storage']['versionRange']!='[2.4.1,)' or deps['toms_storage']['type']!='required':raise ValueError('Storage dependency changed')
            if deps['create']['versionRange']!='[6.0.9,)' or deps['create']['type']!='required':raise ValueError('Create dependency changed')
            if {'config':'cct.mixins.json'} not in toml.get('mixins',[]):raise ValueError('Mixin config not declared')
            if config.get('package')!='com.tom.createterminal.mixin' or config.get('required') is not True or not {'StorageTerminalBlockEntityAccessor','CraftingTerminalBlockEntityAccessor'}.issubset(config.get('mixins',[])):
                raise ValueError('Expected required Mixin accessors not declared')
        for cls in CLASSES[name]:
            verbose='Accessor' in cls
            result=subprocess.run(['javap','-v' if verbose else '-c','-p','-s','-classpath',str(path),cls],capture_output=True,text=True,timeout=30,check=True)
            if len(result.stdout)>1000000:raise ValueError('Disassembly output exceeds guard')
            outputs[name+':'+cls]=result.stdout
        if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError('Candidate changed during inspection')
    return {'schema':'eog-contraption-terminal-storage-static/v1','candidates':artifacts,
            'declared_addon_version':'1.4.0','declared_required_create':'[6.0.9,)',
            'declared_required_toms_storage':'[2.4.1,)','anchors':check_anchors(outputs),
            'limits':'Two unselected exact candidates. Selected literal method and Mixin field anchors only; no full linkage, Mixin application, runtime crash or inventory-conservation result.'}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-root',type=Path,required=True)
    mode=parser.add_mutually_exclusive_group(required=True);mode.add_argument('--write',action='store_true');mode.add_argument('--check',action='store_true')
    args=parser.parse_args()
    try:
        data=inspect(args.input_root)
        if args.write:REPORT.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
        elif json.loads(REPORT.read_text(encoding='utf-8'))!=data:raise ValueError('Evidence differs from static probe')
        print('Static exact-candidate anchors verified; runtime remains untested.')
        return 0
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,zipfile.BadZipFile) as exc:
        print('ERROR:',exc,file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
