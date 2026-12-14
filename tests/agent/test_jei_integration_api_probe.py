import unittest
import tempfile
from unittest.mock import patch
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/agent'))
import jei_integration_api_probe as p
class Compare(unittest.TestCase):
 def fixture(self):
  texts={'ftb':'','integration':'','jei':'','ae2':''}
  for caller,provider,call,name,desc in p.CHECKS:
   opcode='invokevirtual' if provider=='ae2' else 'invokeinterface'
   texts[caller]+='     0: '+opcode+' #1 // Method pkg/'+call+'\n'
   texts[provider]+='  public void '+name+'();\n    descriptor: '+desc+'\n'
  return texts
 def test_matching_descriptors(self):self.assertEqual(p.verify(self.fixture())['matched_checked_invocations'],4)
 def test_changed_provider_descriptor_rejected(self):
  texts=self.fixture();texts['ae2']=texts['ae2'].replace('descriptor: ()Z','descriptor: ()I')
  with self.assertRaisesRegex(ValueError,'provider descriptor'):p.verify(texts)
 def test_changed_call_rejected(self):
  texts=self.fixture();texts['ftb']=texts['ftb'].replace('IRecipeCategoryRegistration','Other')
  with self.assertRaisesRegex(ValueError,'invocation'):p.verify(texts)
 def test_rights_hold_precedes_archive_access(self):
  (p.ROOT/'.tmp').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=p.ROOT/'.tmp') as directory:
   root=Path(directory);(root/'.git').mkdir();child=root/'checkout';child.mkdir()
   prior=(p.artifact_rights.POLICY_PATH,p.artifact_rights.CATALOG_PATH,p.artifact_rights.BACKLOG_PATH)
   try:
    with patch.object(p,'ROOT',child),patch.object(p.artifact_rights,'load_current_policy',return_value={}),patch.object(p.artifact_rights,'assert_allowed',side_effect=ValueError('held')),patch.object(p.zipfile,'ZipFile') as z:
     with self.assertRaisesRegex(ValueError,'held'):p.inspect(root)
     z.assert_not_called()
   finally:p.artifact_rights.POLICY_PATH,p.artifact_rights.CATALOG_PATH,p.artifact_rights.BACKLOG_PATH=prior
 def test_wrong_hash_precedes_archive_access(self):
  (p.ROOT/'.tmp').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=p.ROOT/'.tmp') as directory:
   root=Path(directory);(root/'.git').mkdir();child=root/'checkout';child.mkdir()
   path=root/p.JARS['ftb'][2];path.parent.mkdir(parents=True);path.write_bytes(b'wrong')
   prior=(p.artifact_rights.POLICY_PATH,p.artifact_rights.CATALOG_PATH,p.artifact_rights.BACKLOG_PATH)
   try:
    with patch.object(p,'ROOT',child),patch.object(p.artifact_rights,'load_current_policy',return_value={}),patch.object(p.artifact_rights,'assert_allowed'),patch.object(p.zipfile,'ZipFile') as z:
     with self.assertRaisesRegex(ValueError,'hash mismatch'):p.inspect(root)
     z.assert_not_called()
   finally:p.artifact_rights.POLICY_PATH,p.artifact_rights.CATALOG_PATH,p.artifact_rights.BACKLOG_PATH=prior
if __name__=='__main__':unittest.main()
