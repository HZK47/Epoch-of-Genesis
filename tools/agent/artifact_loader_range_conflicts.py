"""Identify conditional disjoint simple NeoForge requirements among candidates.

No candidates are selected and no loader or game is executed. Qualified and
union ranges are intentionally not modeled; opposite-side requirements are not
compared. Pinned loader fallback is reported only for the verified toolchain.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path
import artifact_rights
import sys
from artifact_compat import compare, in_range, numeric, NEOFORGE_METADATA, known_declared_owners, unowned_tables
from artifact_baseline import PINNED_MATRIX

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
LOCK=ROOT/'tools/toolchain/lock.json'
OUTPUT=ROOT/'docs/research/artifact-loader-range-conflicts.jsonl'
SIDES={'BOTH':{'CLIENT','SERVER'},'CLIENT':{'CLIENT'},'SERVER':{'SERVER'}}


def bounds(expression):
    if expression is None or expression=='*':return (None,False,None,False)
    if not isinstance(expression,str) or len(expression)>256:return None
    value=expression.strip()
    if len(value)<3 or value[0] not in '[(' or value[-1] not in '])':return None
    body=value[1:-1]
    if ',' not in body:
        x=numeric(body)
        return (x,True,x,True) if x is not None and value[0]=='[' and value[-1]==']' else None
    if body.count(',')!=1:return None
    lo,hi=(x.strip() for x in body.split(','));low=numeric(lo) if lo else None;high=numeric(hi) if hi else None
    if (lo and low is None) or (hi and high is None):return None
    if low is not None and high is not None:
        relation=compare(low,high)
        if relation>0 or (relation==0 and (value[0]=='(' or value[-1]==')')):return None
    return (low,value[0]=='[',high,value[-1]==']')


def disjoint(a,b):
    for high,hi_inc,low,lo_inc in ((a[2],a[3],b[0],b[1]),(b[2],b[3],a[0],a[1])):
        if high is None or low is None:continue
        order=compare(high,low)
        if order<0 or (order==0 and not (hi_inc and lo_inc)):return True
    return False


def pinned_match(expression,baseline):
    direct=in_range(baseline['neoforge'],expression)
    modeled=baseline['minecraft']=='1.21.1' and baseline['neoforge']=='21.1.268'
    fallback=in_range(PINNED_MATRIX['neoforge'],expression) if modeled and direct is False else None
    if direct is True or fallback is True:effective=True
    elif direct is False and modeled and fallback is False:effective=False
    else:effective=None
    return {'direct':direct,'fallback':fallback,'effective_static_model':effective}


def build(rows,baseline):
    policy=artifact_rights.load_policy_with_backlog(rows)
    held=artifact_rights.held_refs(rows,policy)
    rows=[row for row in rows if not artifact_rights.is_held(row,policy)]
    unowned=unowned_tables(rows,policy)
    groups=defaultdict(list);coverage={'declarations':0,'eligible':0,'unsupported_range':0,'unsupported_side':0,'unsupported_loader':0,'unowned_required_declarations':0}
    for row in rows:
        for modid,deps in row.get('declared_dependencies',{}).items():
            for dep in deps:
                if dep.get('modId')!='neoforge' or str(dep.get('type','required')).lower()!='required':continue
                coverage['declarations']+=1
                if modid not in known_declared_owners(row):coverage['unowned_required_declarations']+=1;continue
                if row.get('dependency_metadata_source')!=NEOFORGE_METADATA:coverage['unsupported_loader']+=1;continue
                side=str(dep.get('side','BOTH')).upper()
                if side not in SIDES:coverage['unsupported_side']+=1;continue
                expression=dep.get('versionRange');interval=bounds(expression)
                if interval is None:coverage['unsupported_range']+=1;continue
                coverage['eligible']+=1;groups[(str(expression) if expression is not None else '*',side)].append({'record_id':row['record_id'],'sha256':row['sha256'],'source_url':row['source_url'],'declaring_mod_id':modid,'declared_version':row.get('declared_mod_versions',{}).get(modid),'candidate_scope':row.get('scope','')})
    out=[{'type':'coverage','counts':coverage,'baseline':{'minecraft':baseline['minecraft'],'neoforge':baseline['neoforge']},'scope':'Only required NeoForge dependencies with simple numeric intervals and recognized sides. Unmodeled declarations and unselected candidate artifacts are not resolved.'}]
    out[0]['rights_hold_skipped']=held
    out[0]['unowned_dependency_tables']=unowned
    out[0]['scan_incomplete']=bool(held or unowned or coverage['unsupported_range'] or coverage['unsupported_side'] or coverage['unsupported_loader'])
    for (ka,ga),(kb,gb) in combinations(sorted(groups.items()),2):
        if not (SIDES[ka[1]] & SIDES[kb[1]]) or not disjoint(bounds(ka[0]),bounds(kb[0])):continue
        if not any(a['record_id']!=b['record_id'] or (a['sha256']==b['sha256'] and a['declaring_mod_id']!=b['declaring_mod_id']) for a in ga for b in gb):continue
        ma=pinned_match(ka[0],baseline);mb=pinned_match(kb[0],baseline)
        if ma['effective_static_model'] is True and mb['effective_static_model'] is True:pin='both_match_pinned_loader_model'
        elif ma['effective_static_model'] is False or mb['effective_static_model'] is False:pin='not_both_match_pinned_loader_model'
        else:pin='pinned_loader_model_unknown'
        out.append({'type':'disjoint_direct_ranges','left':{'range':ka[0],'side':ka[1],'pinned_match':ma,'candidates':sorted(ga,key=lambda x:(x['record_id'],x['sha256'],x['declaring_mod_id']))},
                    'right':{'range':kb[0],'side':kb[1],'pinned_match':mb,'candidates':sorted(gb,key=lambda x:(x['record_id'],x['sha256'],x['declaring_mod_id']))},
                    'shared_sides':sorted(SIDES[ka[1]] & SIDES[kb[1]]),'pinned_result':pin,
                    'scope':'Direct numeric interval intersection is empty; candidates are unselected. Loader fallback, side, overrides and actual runtime must be checked. Pinned result is a limited static model, not a game test.'})
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group();g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');args=parser.parse_args()
    try:
        rows=[json.loads(x) for x in CATALOG.read_text(encoding='utf-8').splitlines() if x];baseline=json.loads(LOCK.read_text(encoding='utf-8'))['neoforge_mdk'];out=build(rows,baseline);text=''.join(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for x in out)
        if args.write:OUTPUT.write_text(text,encoding='utf-8',newline='\n');print('Wrote',len(out)-1,'conditional range-group conflicts.');return 0
        if args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:print('Loader range report missing or stale.',file=sys.stderr);return 1
            print('Loader range report matches catalog and lock.');return 0
        print(text,end='');return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:print('ERROR: '+str(exc),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
