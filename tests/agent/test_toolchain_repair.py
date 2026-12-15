import hashlib, importlib.util, io, tempfile, unittest, zipfile
from pathlib import Path
from unittest import mock

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('eog_toolchain_setup',ROOT/'tools/toolchain/setup.py')
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

def zip_fixture(path,entries=None):
 with zipfile.ZipFile(path,'w') as z:
  for name,body in (entries or [('go/bin/go.exe',b'new-go'),('go/src/hello.txt',b'source')]): z.writestr(name,body)

class GoRepairTests(unittest.TestCase):
 def setUp(self):
  self.holder=tempfile.TemporaryDirectory(dir=ROOT/'.tmp'); self.base=Path(self.holder.name)
  self.tools=self.base/'tools'; self.tools.mkdir(); self.archive=self.base/'go.zip'; zip_fixture(self.archive)
  self.patch=mock.patch.object(s,'TOOLS',self.tools); self.patch.start(); self.addCleanup(self.patch.stop); self.addCleanup(self.holder.cleanup)
 def test_corrupt_install_is_quarantined_and_staged_replacement_verified(self):
  old=self.tools/'go'; (old/'bin').mkdir(parents=True); (old/'bin/go.exe').write_bytes(b'corrupt'); (old/'owner-note.txt').write_text('keep')
  s.ensure_go(self.archive)
  self.assertTrue(s.verify_go(self.archive,old)); backup=list(self.tools.glob('.go-previous-*'))
  self.assertEqual(len(backup),1); self.assertEqual((backup[0]/'bin/go.exe').read_bytes(),b'corrupt')
  self.assertEqual((backup[0]/'owner-note.txt').read_text(),'keep')
  self.assertFalse(list(self.tools.glob('.go-stage-*')))
 def test_healthy_install_is_reused_without_quarantine(self):
  s.ensure_go(self.archive); s.ensure_go(self.archive)
  self.assertTrue(s.verify_go(self.archive,self.tools/'go')); self.assertFalse(list(self.tools.glob('.go-previous-*')))
 def test_failed_swap_restores_old_install_and_preserves_stage(self):
  old=self.tools/'go'; old.mkdir(); (old/'owner-note').write_text('keep')
  rename=Path.rename
  def fail_staged(path,target):
   if path.name=='go' and path.parent.name.startswith('.go-stage-'): raise OSError('simulated')
   return rename(path,target)
  with mock.patch.object(Path,'rename',fail_staged):
   with self.assertRaises(OSError): s.ensure_go(self.archive)
  self.assertEqual((old/'owner-note').read_text(),'keep'); self.assertEqual(len(list(self.tools.glob('.go-stage-*'))),1)
 def test_reparse_destination_is_refused_before_replacement(self):
  old=self.tools/'go'; old.mkdir(); (old/'owner-note').write_text('keep')
  actual=s.reparse
  with mock.patch.object(s,'reparse',side_effect=lambda p: p==old or actual(p)):
   with self.assertRaisesRegex(ValueError,'reparse'): s.ensure_go(self.archive)
  self.assertEqual((old/'owner-note').read_text(),'keep'); self.assertFalse(list(self.tools.glob('.go-previous-*')))
 def test_archive_rejects_traversal_and_case_collisions(self):
  for entries in ([('go/bin/go.exe',b'x'),('../escape',b'y')],[('go/bin/go.exe',b'x'),('go/A',b'x'),('go/a',b'y')]):
   zip_fixture(self.archive,entries)
   with zipfile.ZipFile(self.archive) as z:
    with self.assertRaises(ValueError): s.go_entries(z)

class DownloadTests(unittest.TestCase):
 def setUp(self):
  self.holder=tempfile.TemporaryDirectory(dir=ROOT/'.tmp'); self.base=Path(self.holder.name); self.addCleanup(self.holder.cleanup)
 def test_oversize_retries_are_bounded_and_preserve_existing_file(self):
  output=self.base/'artifact'; output.write_bytes(b'keep')
  with mock.patch.object(s,'MAX_DOWNLOAD_BYTES',4),mock.patch.object(s.urllib.request,'urlopen',side_effect=lambda *a,**k:io.BytesIO(b'12345')) as fetch,mock.patch.object(s.time,'sleep'):
   with self.assertRaisesRegex(ValueError,'size limit'): s.download('https://example.com/a',output,'0'*64)
  self.assertEqual(fetch.call_count,2); self.assertEqual(output.read_bytes(),b'keep'); self.assertFalse(list(self.base.glob('*.partial')))
 def test_deadline_retries_are_bounded(self):
  output=self.base/'artifact'
  with mock.patch.object(s.urllib.request,'urlopen',side_effect=lambda *a,**k:io.BytesIO(b'x')) as fetch,mock.patch.object(s.time,'sleep'),mock.patch.object(s.time,'monotonic',side_effect=[0,181,0,181]):
   with self.assertRaises(TimeoutError): s.download('https://example.com/a',output,'0'*64)
  self.assertEqual(fetch.call_count,2); self.assertFalse(output.exists())
 def test_outside_project_path_is_refused(self):
  with self.assertRaisesRegex(ValueError,'outside project'):
   s.require_safe_project_path(ROOT/'..'/'not-eog'/'artifact')
 def test_existing_partial_name_is_never_deleted(self):
  output=self.base/'artifact'; collision=self.base/'artifact.fixed.partial'; collision.write_bytes(b'owner-data')
  token=mock.Mock(); token.hex='fixed'
  with mock.patch.object(s.uuid,'uuid4',return_value=token),mock.patch.object(s.time,'sleep'),mock.patch.object(s.urllib.request,'urlopen') as fetch:
   with self.assertRaises(FileExistsError): s.download('https://example.com/a',output,'0'*64)
  fetch.assert_not_called(); self.assertEqual(collision.read_bytes(),b'owner-data')
 def test_good_replacement_preserves_mismatched_cache(self):
  output=self.base/'artifact'; output.write_bytes(b'old'); new=b'new'; digest=hashlib.sha256(new).hexdigest()
  with mock.patch.object(s.urllib.request,'urlopen',return_value=io.BytesIO(new)): s.download('https://example.com/a',output,digest)
  self.assertEqual(output.read_bytes(),new); backup=list(self.base.glob('artifact.previous-*'))
  self.assertEqual(len(backup),1); self.assertEqual(backup[0].read_bytes(),b'old')

if __name__=='__main__': unittest.main()
