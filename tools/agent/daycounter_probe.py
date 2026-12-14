"""Inspect one pinned Typewriter Day Counter candidate without extracting or executing it."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = '.cache/mod-research/artifacts/manifest-000920--a66a3e25d4f9029eb4d9c044bba5718e0aa1b35269e7ece308f509143385150e.jar'
SHA = 'a66a3e25d4f9029eb4d9c044bba5718e0aa1b35269e7ece308f509143385150e'
REPORT = ROOT / 'docs/research/daycounter-static-evidence.json'


def inspect(input_root):
    input_root = input_root.resolve(strict=True)
    if not ROOT.is_relative_to(input_root) or not (input_root/'.git').is_dir():
        raise ValueError('Input root must be this checkout or its containing project')
    sys.path.insert(0, str(input_root/'tools/agent'))
    import artifact_rights
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({'record_id':'manifest:000920','sha256':SHA},policy)
    path = input_root/ARTIFACT
    if path.stat().st_size > 16_000_000:
        raise ValueError('Candidate size limit exceeded')
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest() != SHA:
            raise ValueError('Candidate SHA-256 mismatch')
    with zipfile.ZipFile(path) as jar:
        infos=jar.infolist()
        if len(infos)>1000 or sum(i.file_size for i in infos)>16_000_000 or len({i.filename for i in infos}) != len(infos):
            raise ValueError('ZIP structure exceeds bounds or contains duplicate names')
        index={i.filename:i for i in infos}
        def content(name):
            info=index[name]
            if info.file_size>128_000: raise ValueError('Entry too large')
            return jar.read(info).decode('utf-8')
        pack=json.loads(content('pack.mcmeta'))
        entry=next(x for x in pack['overlays']['entries'] if x['directory']=='1.21-above')
        fmt=entry['formats']
        if not fmt['min_inclusive'] <= 48 <= fmt['max_inclusive']:
            raise ValueError('Target format not in overlay range')
        prefix='1.21-above/data/'
        tags={k:json.loads(content(prefix+'minecraft/tags/function/'+k+'.json')) for k in ('load','tick')}
        for key in tags:
            if 'vanilla_refresh:day_counter/'+key not in tags[key]['values']:
                raise ValueError('Expected function tag reference missing')
        base=prefix+'vanilla_refresh/function/day_counter/'
        lines=[x.strip() for x in content(base+'load.mcfunction').splitlines() if x.strip() and not x.lstrip().startswith('#')]
        guard='execute unless score daycounter_offset refresh_storage matches -2147483648.. run '
        if guard+'time add 1d' not in lines or guard+'scoreboard players set refresh_storage refresh_daycounter 1' not in lines:
            raise ValueError('Expected offset guard and distinct setter not found')
        names=[i.filename for i in infos if i.filename.endswith('.mcfunction')]
        mentions=[]
        for name in names:
            if 'daycounter_offset' in content(name): mentions.append(name)
        expected=['1.21-above/data/vanilla_refresh/function/day_counter/load.mcfunction','data/vanilla_refresh/functions/day_counter/load.mcfunction']
        if sorted(mentions)!=sorted(expected): raise ValueError('Unexpected sentinel mentions')
        tick=content(base+'tick.mcfunction')
        for s in ('if score offline_timestopper refresh_storage matches 1 if entity @a run gamerule doDaylightCycle true','if score offline_timestopper refresh_storage matches 1 unless entity @a run gamerule doDaylightCycle false'):
            if s not in tick: raise ValueError('Expected conditional gamerule command missing')
        if 'scoreboard players set offline_timestopper refresh_storage 1' not in content(base+'timestopper/enable.mcfunction'):
            raise ValueError('Expected optional toggle missing')
        animation=content(base+'animation.mcfunction')
        if 'title @s actionbar' not in animation or '1_splatus_actionbar_disabled' not in animation:
            raise ValueError('Expected actionbar signals missing')
        legacy=tomllib.loads(content('META-INF/mods.toml'))
        if 'META-INF/neoforge.mods.toml' in index: raise ValueError('Unexpected NeoForge metadata')
        mod=legacy['mods'][0]
        if (legacy['modLoader'],mod['modId'],mod['version']) != ('lowcodefml','mr_typewriter_daycounter','1.0'):
            raise ValueError('Legacy metadata differs')
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SHA:
            raise ValueError('Candidate changed during inspection')
    return {'schema':'eog-daycounter-static/v1','record_id':'manifest:000920','provider_version':'1.2','sha256':SHA,
            'overlay':{'directory':'1.21-above','format_min':fmt['min_inclusive'],'format_max':fmt['max_inclusive'],'target_format':48,'load_tag':tags['load'],'tick_tag':tags['tick']},
            'offset':{'guard_score_holder':'daycounter_offset','guard_objective':'refresh_storage','changed_score_holder':'refresh_storage','changed_objective':'refresh_daycounter','increment':'1d','functions_mentioning_guard':sorted(mentions)},
            'offline_timestopper':{'optional':True,'condition':'offline_timestopper refresh_storage = 1','with_players':'doDaylightCycle true','without_players':'doDaylightCycle false'},
            'actionbar':{'uses_actionbar':True,'tags':['1_splatus_actionbar_disabled','1_splatus_actionbar_disabled_2']},
            'legacy_metadata':{'modLoader':legacy['modLoader'],'modId':mod['modId'],'version':mod['version'],'has_neoforge_metadata':False},
            'probe_sha256_lf':hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest(),
            'limits':['Exact unselected candidate only. No extraction or code execution.','Pack or loader activation and runtime execution not established.','Repeated day advancement is conditional on load function execution and an unset externally unmodified guard.']}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-root',type=Path,default=ROOT)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--check',action='store_true')
    args=p.parse_args()
    try:
        result=inspect(args.input_root)
        if args.write:
            REPORT.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
        elif json.loads(REPORT.read_text(encoding='utf-8'))!=result:
            raise ValueError('Recorded evidence differs')
        print('PASS: exact Typewriter Day Counter static evidence')
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:
        print('FAIL:',str(e),file=sys.stderr)
        return 1


if __name__=='__main__':
    raise SystemExit(main())
