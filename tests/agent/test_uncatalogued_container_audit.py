import hashlib, importlib.util, io, json, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('uncatalogued_container_audit',ROOT/'tools/agent/uncatalogued_container_audit.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class ContainerAuditTests(unittest.TestCase):
 def setUp(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.root=Path(self.temp.name)
  cache=self.root/'.cache/mod-research/artifacts';cache.mkdir(parents=True)
  (self.root/'docs/research').mkdir(parents=True)
  nested=io.BytesIO()
  with zipfile.ZipFile(nested,'w') as z:z.writestr('META-INF/neoforge.mods.toml','modLoader="javafml"\n[[mods]]\nmodId="fixture"\nversion="1"\n')
  outer=io.BytesIO()
  with zipfile.ZipFile(outer,'w') as z:
   z.writestr('META-INF/MANIFEST.MF','Manifest-Version: 1.0\r\nFMLModType: LIBRARY\r\n\r\n')
   z.writestr('jars/child.jar',nested.getvalue())
  data=outer.getvalue();self.sha=hashlib.sha256(data).hexdigest();self.rid='excluded:000001';self.stem=self.rid.replace(':','-')+'--'+self.sha
  self.jar=cache/(self.stem+'.jar');self.jar.write_bytes(data)
  self.receipt_path=cache/(self.stem+'.json');self.audit_path=cache/(self.stem+'.audit.json')
  self.receipt={'record_id':self.rid,'name':'Example','sha256':self.sha,'path':str(self.jar),'size_bytes':len(data),'source_url':'https://example.org/candidate.jar','checksum_source':'https://example.org/checksum','upstream_checksum_algorithm':'sha512','upstream_checksum':hashlib.sha512(data).hexdigest()}
  self.audit={'schema':'eog-static-jar-audit/v1','artifact':{'record_id_supplied':self.rid,'sha256':self.sha,'path':str(self.jar),'size_bytes':len(data)},'loader_metadata':{'META-INF/MANIFEST.MF':'FMLModType: LIBRARY'},'errors':[]}
  self.receipt_path.write_text(json.dumps(self.receipt),encoding='utf-8');self.audit_path.write_text(json.dumps(self.audit),encoding='utf-8')
  self.index={self.rid:{'record_id':self.rid,'name':'Example','fresh_research':{'findings':[{'field':'artifact_candidate','source_url':self.receipt['source_url'],'summary':'Verified SHA-256 '+self.sha}]}}}
 def tearDown(self):self.temp.cleanup()
 def inspect(self):return m.inspect_one(self.root,self.rid,self.sha,self.index,set())
 def test_inspects_nested_metadata_without_extracting(self):
  with patch.object(zipfile.ZipFile,'extract',side_effect=AssertionError('extracted')),patch.object(zipfile.ZipFile,'extractall',side_effect=AssertionError('extracted')):
   result=self.inspect()
  self.assertFalse(result['present_in_mod_id_catalog']);self.assertEqual(len(result['nested']),1)
  self.assertEqual(result['nested'][0]['metadata']['META-INF/neoforge.mods.toml']['mods'][0]['modId'],'fixture')
  self.assertIn('no selection',result['scope'])
 def test_rejects_hash_mismatch_and_missing_research(self):
  data=bytearray(self.jar.read_bytes());data[-1]^=1;self.jar.write_bytes(data)
  with self.assertRaisesRegex(ValueError,'hashes'):self.inspect()
  data[-1]^=1;self.jar.write_bytes(data);self.index[self.rid]['fresh_research']['findings']=[]
  with self.assertRaisesRegex(ValueError,'research missing'):self.inspect()
 def test_rejects_bad_audit_identity_and_insecure_source(self):
  self.audit['artifact']['record_id_supplied']='excluded:000002';self.audit_path.write_text(json.dumps(self.audit),encoding='utf-8')
  with self.assertRaisesRegex(ValueError,'audit identity'):self.inspect()
  self.receipt['source_url']='http://example.org/a.jar';self.receipt_path.write_text(json.dumps(self.receipt),encoding='utf-8')
  with self.assertRaisesRegex(ValueError,'HTTPS'):self.inspect()
 def test_kotlin_publisher_sha256_requires_pinned_identity_and_evidence(self):
  sha='016810b9853ec512dd259d5054ce2354864833ef2c247eca696d2d1ae6d3149b'
  receipt={'checksum_source':'https://thedarkcolour.github.io/KotlinForForge/a.jar.sha256'}
  findings=[{'summary':'SHA-256 '+sha+' matches the creator Maven .sha256'}]
  self.assertEqual(m.checksum_basis('manifest:001306',receipt,findings,sha)[0],'publisher_sha256_prior_observation')
  for rid,rec,fs,digest in [('manifest:000001',receipt,findings,sha),('manifest:001306',{'checksum_source':'https://evil.example/a.jar.sha256'},findings,sha),('manifest:001306',receipt,[],sha),('manifest:001306',receipt,findings,'0'*64)]:
   with self.subTest(rid=rid,rec=rec),self.assertRaisesRegex(ValueError,'checksum evidence'):
    m.checksum_basis(rid,rec,fs,digest)

 def test_build_is_deterministic_and_tracks_catalog_presence(self):
  (self.root/'docs/research/mod-index.jsonl').write_text(json.dumps(self.index[self.rid])+'\n',encoding='utf-8')
  catalog=self.root/'docs/research/artifact-catalog.jsonl';catalog.write_text('',encoding='utf-8')
  a=m.build(self.root,[(self.rid,self.sha)]);b=m.build(self.root,[(self.rid,self.sha)])
  self.assertEqual(a,b);self.assertEqual(a[0]['embedded_jars'],1)
  catalog.write_text(json.dumps({'record_id':self.rid,'sha256':self.sha})+'\n',encoding='utf-8')
  self.assertTrue(m.build(self.root,[(self.rid,self.sha)])[1]['present_in_mod_id_catalog'])

if __name__=='__main__':unittest.main()
