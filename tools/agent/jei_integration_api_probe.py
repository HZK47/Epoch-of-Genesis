"""Compare selected exact static API references; never load mod classes."""
from __future__ import annotations
import argparse,hashlib,json,re,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights,jar_audit
OUTPUT=ROOT/'docs/research/jei-integration-api-evidence.json'
JARS={
 'ftb':('manifest:000844','141b02587d71a6591e71c1ed50de5ddd5b297bb580e26aabf1273bb6fbdbe6dd','.cache/mod-research/artifacts/manifest-000844--141b02587d71a6591e71c1ed50de5ddd5b297bb580e26aabf1273bb6fbdbe6dd.jar'),
 'integration':('manifest:000943','2989c5d762d3f14a58b4db6519daaff81e719dff3445a2b39328948ac23e548b','.cache/mod-research/artifacts/manifest-000943--2989c5d762d3f14a58b4db6519daaff81e719dff3445a2b39328948ac23e548b.jar'),
 'ae2':('manifest:000131','219cbf2b3e677567d843ddeea568eda75db35dea545b04b7b904c8587c264077','.cache/mod-research/artifacts/manifest-000131-appliedenergistics2-19.2.20.jar'),
 'jei':('manifest:001303','792672a26e6f301916d2e234ca90311a3d9bc4ca2681fb2e4b967b07a97f0554','.cache/mod-research/artifacts/manifest-001303--792672a26e6f301916d2e234ca90311a3d9bc4ca2681fb2e4b967b07a97f0554.jar'),
}
CLASSES={
 'ftb':['dev.ftb.mods.ftbjeiextras.extendedae.ExtendedAePlugin'],
 'integration':['tamaized.ae2jeiintegration.integration.modules.jei.JEIPlugin'],
 'ae2':['appeng.core.AEConfig'],
 'jei':['mezz.jei.api.registration.IRecipeCategoryRegistration','mezz.jei.api.registration.IRecipeTransferRegistration'],
}
CHECKS=[
 ('ftb','jei','IRecipeCategoryRegistration.addRecipeCategories:([Lmezz/jei/api/recipe/category/IRecipeCategory;)V','addRecipeCategories','([Lmezz/jei/api/recipe/category/IRecipeCategory;)V'),
 ('integration','jei','IRecipeCategoryRegistration.addRecipeCategories:([Lmezz/jei/api/recipe/category/IRecipeCategory;)V','addRecipeCategories','([Lmezz/jei/api/recipe/category/IRecipeCategory;)V'),
 ('integration','jei','IRecipeTransferRegistration.addRecipeTransferHandler:(Lmezz/jei/api/recipe/transfer/IRecipeTransferHandler;Lmezz/jei/api/recipe/RecipeType;)V','addRecipeTransferHandler','(Lmezz/jei/api/recipe/transfer/IRecipeTransferHandler;Lmezz/jei/api/recipe/RecipeType;)V'),
 ('integration','ae2','AEConfig.isEnableFacadeRecipesInRecipeViewer:()Z','isEnableFacadeRecipesInRecipeViewer','()Z'),
]
def verify(texts):
 for caller,provider,call,name,descriptor in CHECKS:
  opcode='invokevirtual' if provider=='ae2' else 'invokeinterface'
  invoke=r'(?m)^\s*\d+:\s+'+opcode+r'\s+[^\n]*// (?:InterfaceMethod|Method) [^\n]*'+re.escape(call)+r'$'
  if not re.search(invoke,texts[caller]):raise ValueError('Missing invocation: '+call)
  pattern=r'(?m)^  public [^\n]*\b'+re.escape(name)+r'\([^\n]*\);\s*\n    descriptor: '+re.escape(descriptor)+r'$'
  if not re.search(pattern,texts[provider]):raise ValueError('Missing public provider descriptor: '+name+descriptor)
 return {'matched_checked_invocations':len(CHECKS),'ftb_and_ae2_integration_category_method':True,'ae2_integration_transfer_overload':True,'ae2_facade_config_method':True}
def inspect(root):
 root=root.resolve(strict=True)
 if not ROOT.is_relative_to(root) or not (root/'.git').exists():raise ValueError('Input must contain the project checkout')
 artifact_rights.POLICY_PATH=root/'docs/research/artifact-rights-hold.json'
 artifact_rights.CATALOG_PATH=root/'docs/research/artifact-catalog.jsonl'
 artifact_rights.BACKLOG_PATH=root/'docs/research/artifact-acquisition-backlog.jsonl'
 policy=artifact_rights.load_current_policy()
 hashes={};paths={}
 for group,(rid,sha,relative) in JARS.items():
  artifact_rights.assert_allowed({'record_id':rid,'sha256':sha},policy)
  p=(root/relative).resolve(strict=True)
  if not p.is_relative_to(root) or p.stat().st_size>30_000_000:raise ValueError('Invalid JAR path or size')
  with p.open('rb') as f:
   if hashlib.file_digest(f,'sha256').hexdigest()!=sha:raise ValueError('Candidate hash mismatch '+group)
  with zipfile.ZipFile(p) as z:
   jar_audit.validate_entries(z.infolist())
   for cls in CLASSES[group]:
    data=jar_audit.read_limited(z,z.getinfo(cls.replace('.','/')+'.class'),jar_audit.MAX_CLASS)
    hashes[cls]=hashlib.sha256(data).hexdigest()
  paths[group]=p
 texts={}
 for group,classes in CLASSES.items():
  args=['javap','-s','-p'] if group in ('ae2','jei') else ['javap','-c','-p']
  try:r=subprocess.run(args+['-classpath',str(paths[group])]+classes,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30)
  except subprocess.TimeoutExpired as exc:raise ValueError('javap timeout') from exc
  if r.returncode or len(r.stdout)>2_000_000:raise ValueError('javap failed or exceeded bounds')
  texts[group]=r.stdout
 for group,p in paths.items():
  with p.open('rb') as f:
   if hashlib.file_digest(f,'sha256').hexdigest()!=JARS[group][1]:raise ValueError('Candidate changed')
 return {'schema':'eog-jei-integration-api/v1','artifact_sha256':{k:v[1] for k,v in JARS.items()},'class_sha256':hashes,'checks':verify(texts),'limits':['Four checked caller/descriptor observations only; inherited methods, other calls, fields, semantic behavior, loader discovery and runtime remain unverified.','All four candidate JARs are unselected; this is not proof of simultaneous presence or compatibility.','The JEI candidate range excludes literal 1.21.1, but the pinned FML 4.0.45 model can retry Minecraft 1.21. The model, four API matches and metadata do not establish startup or runtime compatibility.','No mod, Minecraft or loader code was executed.']}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input-root',required=True,type=Path)
 g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true')
 a=p.parse_args()
 try:
  out=inspect(a.input_root)
  if a.write:OUTPUT.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
  elif json.loads(OUTPUT.read_text(encoding='utf-8'))!=out:raise ValueError('Recorded evidence differs')
  print('PASS: four exact integration API observations');return 0
 except (ValueError,OSError,KeyError,zipfile.BadZipFile) as e:print('FAIL:',e,file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
