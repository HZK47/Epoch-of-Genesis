"""Inspect exact historic Insignis gem data and compare candidate asset paths, statically."""
from __future__ import annotations
import argparse,hashlib,json,sys,tomllib,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights,jar_audit
OUTPUT=ROOT/'docs/research/insignis-legacy-data-evidence.json'
HIST=('manifest:000591','e2b44692b707a04eb528fd45ba308793c84b08ff4d8039d94f84f6931a6a6bb4','.cache/mod-research/historical/manifest-000591--e2b44692b707a04eb528fd45ba308793c84b08ff4d8039d94f84f6931a6a6bb4.jar')
APOTH=('manifest:000038','23a8b4a21d0d8744f097c77c8a96fcba14c4b95f3b1bb542412f40dab272872e','.cache/mod-research/artifacts/manifest-000038--23a8b4a21d0d8744f097c77c8a96fcba14c4b95f3b1bb542412f40dab272872e.jar')
ATTR=('manifest:000039','17c42bb6dd5c0d820fe090e1bb5959578cd5ab7b70caf98a2a59b319fcc7e1ba','.cache/mod-research/artifacts/manifest-000039--17c42bb6dd5c0d820fe090e1bb5959578cd5ab7b70caf98a2a59b319fcc7e1ba.jar')
GEMS=('data/zoeygems/gems/core/astral.json','data/zoeygems/gems/core/terror.json','data/zoeygems/gems/the_end/egg.json')


def checked(root,row,policy):
 rid,sha,relative=row;artifact_rights.assert_allowed({'record_id':rid,'sha256':sha},policy);p=(root/relative).resolve(strict=True)
 if not p.is_relative_to(root) or p.stat().st_size>100*1024*1024:raise ValueError('Invalid path or size')
 with p.open('rb') as f:
  if hashlib.file_digest(f,'sha256').hexdigest()!=sha:raise ValueError('Candidate SHA-256 mismatch: '+rid)
 return p


def summarize(doc):
 out={k:doc.get(k) for k in ('weight','quality','dimensions','unique','min_rarity') if k in doc};out['bonuses']=[]
 for b in doc['bonuses']:
  item={k:b[k] for k in ('type','gem_class','attribute','operation','values','blocks','inputs','output','mob_effect','target','modifiers') if k in b}
  out['bonuses'].append(item)
 return out


def inspect(input_root):
 root=input_root.resolve(strict=True)
 if not ROOT.is_relative_to(root) or not (root/'.git').is_dir():raise ValueError('Input must be containing project')
 artifact_rights.POLICY_PATH=root/'docs/research/artifact-rights-hold.json';artifact_rights.CATALOG_PATH=root/'docs/research/artifact-catalog.jsonl';artifact_rights.BACKLOG_PATH=root/'docs/research/artifact-acquisition-backlog.jsonl'
 policy=artifact_rights.load_current_policy();paths={r[0]:checked(root,r,policy) for r in (HIST,APOTH,ATTR)}
 with zipfile.ZipFile(paths[HIST[0]]) as z:
  jar_audit.validate_entries(z.infolist()); m=tomllib.loads(jar_audit.read_limited(z,z.getinfo('META-INF/mods.toml'),131072).decode('utf-8')); pack=json.loads(jar_audit.read_limited(z,z.getinfo('pack.mcmeta'),131072)); docs={}
  for n in GEMS: docs[n]=summarize(json.loads(jar_audit.read_limited(z,z.getinfo(n),131072)))
  hist_assets={i.filename for i in z.infolist() if i.filename.startswith('assets/') and not i.is_dir()}
 if m['mods'][0]['modId']!='zoeygemsin' or m['modLoader']!='lowcodefml' or pack['pack']['pack_format']!=15:raise ValueError('Historical metadata changed')
 with zipfile.ZipFile(paths[APOTH[0]]) as z:
  jar_audit.validate_entries(z.infolist());apoth_assets={i.filename for i in z.infolist() if i.filename.startswith('assets/') and not i.is_dir()}
 with zipfile.ZipFile(paths[ATTR[0]]) as z:
  jar_audit.validate_entries(z.infolist());meta=tomllib.loads(jar_audit.read_limited(z,z.getinfo('META-INF/neoforge.mods.toml'),131072).decode('utf-8'));attr_ids=[x['modId'] for x in meta['mods']]
 for r in (HIST,APOTH,ATTR):checked(root,r,policy)
 return {'schema':'eog-insignis-legacy-data/v1','historical_sha256':HIST[1],'historic_mod_id':'zoeygemsin','historic_loader':'lowcodefml','historic_pack_format':pack['pack']['pack_format'],'historical_dependency_table_keys':sorted(m.get('dependencies',{})),'gems':docs,'historical_apotheosis_asset_paths':sorted(x for x in hist_assets if x.startswith('assets/apotheosis/')),'compared_apotheosis_sha256':APOTH[1],'exact_shared_asset_paths':sorted(hist_assets&apoth_assets),'compared_attribute_mod_sha256':ATTR[1],'compared_attribute_mod_ids':attr_ids,'limits':['Historical 1.20.1 Forge addon only; no 1.21.1 NeoForge candidate identity or compatibility established.','Same/different namespace and asset-path observations do not establish loader interpretation, registry aliases, transitive dependencies or runtime behavior.','No extraction, mod code or game execution.']}


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input-root',type=Path,required=True);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');a=p.parse_args()
 try:
  result=inspect(a.input_root)
  if a.write:OUTPUT.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n',encoding='utf-8',newline='\n')
  elif json.loads(OUTPUT.read_text(encoding='utf-8'))!=result:raise ValueError('Saved evidence differs')
  print('PASS: historic Insignis data and scoped asset comparison');return 0
 except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:print('FAIL:',exc,file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
