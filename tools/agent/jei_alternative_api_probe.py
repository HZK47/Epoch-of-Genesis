"""Recheck four JEI integration descriptors against two exact alternate candidates."""
import argparse, json, sys, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import jei_integration_api_probe as base
OUTPUT=ROOT/'docs/research/jei-alternative-api-evidence.json'
ALTERNATIVES={
 '19.27.0.340':'8aaf547432f1b4958239b036356b910692fe40f858c3073d996f56bbf7c99826',
 '19.64.0.455':'f7a9de3d7ee07eed8d293a1a1a0f6afaac556eb43c103523457bd07ebb551e7b',
}
def inspect(root):
 results={}
 for version,sha in ALTERNATIVES.items():
  rel='.cache/mod-research/artifacts/manifest-001303--'+sha+'.jar'
  with patch.dict(base.JARS,{'jei':('manifest:001303',sha,rel)}):
   results[version]=base.inspect(root)
 return {'schema':'eog-jei-alternative-api/v1','alternatives':results,'limits':['Four descriptor observations per exact unselected alternative only; no full API linkage or runtime proof.','All alternatives declare a range excluding literal Minecraft 1.21.1; the pinned FML model can use 1.21 fallback.','Other dependencies, actual selection, loading and feature behavior remain unverified.']}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input-root',required=True,type=Path)
 g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');a=p.parse_args()
 try:
  result=inspect(a.input_root)
  if a.write:OUTPUT.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
  elif json.loads(OUTPUT.read_text(encoding='utf-8'))!=result:raise ValueError('Recorded evidence differs')
  print('PASS: alternate JEI candidate API observations');return 0
 except (OSError,ValueError,KeyError,zipfile.BadZipFile) as exc:print('FAIL:',exc,file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
