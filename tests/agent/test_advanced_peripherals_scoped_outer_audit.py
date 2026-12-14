import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
import unittest
import warnings
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import advanced_peripherals_scoped_outer_audit as audit

def tiny_class(text='java/io/File'):
    data=text.encode('utf-8')
    return b'\xca\xfe\xba\xbe\x00\x00\x00\x34\x00\x02\x01'+struct.pack('>H',len(data))+data

class ScopedAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp',prefix='ap-outer-test-')
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.cache=self.root/'.cache/mod-research/artifacts';self.cache.mkdir(parents=True)
        self.jar=self.cache/'candidate.jar'
        self.policy={'record_ids':frozenset(),'sha256':frozenset(),'reason':'fixture'}

    def make(self,extra=(),first=b'lang',second=b'lang'):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            with zipfile.ZipFile(self.jar,'w') as z:
                z.writestr(audit.LANG[0],first);z.writestr(audit.LANG[1],second)
                for name,data in extra:z.writestr(name,data)
        return hashlib.sha256(self.jar.read_bytes()).hexdigest()

    def run_candidate(self,sha,policy=None):
        with patch.object(audit,'ROOT',self.root),patch.object(audit,'JAR',self.jar),patch.object(audit,'SHA',sha),patch.object(audit,'SIZE',self.jar.stat().st_size),patch.object(audit.artifact_rights,'load_current_policy',return_value=self.policy if policy is None else policy),patch.object(audit.jar_audit,'local_path',side_effect=lambda path:Path(path).resolve()):
            return audit.inspect(self.jar)

    def test_valid_pinned_pair_complete_outer_scan_no_extraction(self):
        sha=self.make([('META-INF/neoforge.mods.toml',b'[[mods]]\nmodId="fixture"\nversion="1"\n'),('example/A.class',tiny_class()),('config.mixins.json',b'{}'),('nested.jar',b'jar')])
        with patch.object(zipfile.ZipFile,'extract',side_effect=AssertionError('extraction')),patch.object(zipfile.ZipFile,'extractall',side_effect=AssertionError('extraction')):
            result=self.run_candidate(sha)
        self.assertEqual(result['schema'],'eog-ap-case-collision-outer-audit/v1')
        self.assertTrue(result['archive']['collision_content_equal'])
        self.assertTrue(result['class_scan']['complete_outer_class_constants'])
        self.assertEqual((result['class_scan']['total'],result['class_scan']['scanned']),(1,1))
        self.assertEqual(result['counts']['bytecode_classes:filesystem_references'],1)
        self.assertEqual(result['loader_metadata']['META-INF/neoforge.mods.toml']['mods'][0]['modId'],'fixture')
        self.assertEqual(result['indicators']['nested_archives_uninspected'],['nested.jar'])
        with zipfile.ZipFile(self.jar) as z:
            with self.assertRaisesRegex(ValueError,'case-colliding'):audit.jar_audit.validate_entries(z.infolist())

    def test_changed_collision_and_unexpected_pairs_rejected(self):
        cases=[([],b'left',b'right'),([('other/A',b'x'),('other/a',b'x')],b'x',b'x'),([(audit.LANG[0],b'x')],b'x',b'x'),([('../escape',b'x')],b'x',b'x')]
        for entries,a,b in cases:
            sha=self.make(entries,a,b)
            with self.subTest(entries=entries,a=a,b=b),self.assertRaises(ValueError):self.run_candidate(sha)

    def test_wrong_hash_and_held_alias_rejected_before_archive_open(self):
        sha=self.make()
        with patch.object(zipfile,'ZipFile',side_effect=AssertionError('archive opened')):
            with self.assertRaisesRegex(ValueError,'SHA-256'):self.run_candidate('0'*64)
            held={'record_ids':frozenset(),'sha256':frozenset({sha}),'reason':'fixture'}
            with patch.object(Path,'open',side_effect=AssertionError('held content opened')):
                with self.assertRaises(audit.artifact_rights.RightsHoldError):self.run_candidate(sha,held)

    def test_reads_pinned_snapshot_even_if_disk_changes_transiently(self):
        sha=self.make([('a.class',tiny_class())])
        original_read=audit.jar_audit.read_limited
        seen=[]
        def replace_while_reading(z,info,limit):
            if info.filename==audit.LANG[0] and not seen:
                before=self.jar.stat();pinned=self.jar.read_bytes()
                self.jar.write_bytes(b'Z'*len(pinned))
                try: value=original_read(z,info,limit)
                finally:
                    self.jar.write_bytes(pinned)
                    os.utime(self.jar,ns=(before.st_atime_ns,before.st_mtime_ns))
                seen.append(value)
                return value
            return original_read(z,info,limit)
        with patch.object(audit.jar_audit,'read_limited',side_effect=replace_while_reading):
            result=self.run_candidate(sha)
        self.assertEqual(seen,[b'lang'])
        self.assertEqual(result['artifact']['inspection_source'],'bounded immutable SHA-256 verified in-memory snapshot')
        self.assertFalse(result['artifact']['source_url_verified_by_this_audit'])

    def test_post_scan_hash_detects_same_size_restored_mtime(self):
        sha=self.make([('a.class',tiny_class())])
        original_exit=zipfile.ZipFile.__exit__
        def change_after_close(z,*args):
            result=original_exit(z,*args)
            before=self.jar.stat()
            data=bytearray(self.jar.read_bytes());data[-1]^=1;self.jar.write_bytes(data)
            os.utime(self.jar,ns=(before.st_atime_ns,before.st_mtime_ns))
            return result
        with patch.object(zipfile.ZipFile,'__exit__',change_after_close):
            with self.assertRaisesRegex(ValueError,'SHA-256 changed'):self.run_candidate(sha)

    def test_policy_change_after_scan_is_rejected(self):
        sha=self.make()
        held={'record_ids':frozenset(),'sha256':frozenset({sha}),'reason':'new hold'}
        with patch.object(audit,'ROOT',self.root),patch.object(audit,'JAR',self.jar),patch.object(audit,'SHA',sha),patch.object(audit,'SIZE',self.jar.stat().st_size),patch.object(audit.artifact_rights,'load_current_policy',side_effect=[self.policy,held]),patch.object(audit.jar_audit,'local_path',side_effect=lambda path:Path(path).resolve()):
            with self.assertRaises(audit.artifact_rights.RightsHoldError):audit.inspect(self.jar)

    def test_missing_pair_rejected(self):
        infos=[zipfile.ZipInfo(audit.LANG[0])]
        with self.assertRaisesRegex(ValueError,'missing pinned collision'):audit.validated_infos(infos)

    def test_symlink_encryption_and_entry_budget_rejected(self):
        for kind in ('symlink','encrypted','size'):
            a=zipfile.ZipInfo(audit.LANG[0]);b=zipfile.ZipInfo(audit.LANG[1]);bad=zipfile.ZipInfo('bad')
            if kind=='symlink':bad.external_attr=(stat.S_IFLNK|0o777)<<16
            if kind=='encrypted':bad.flag_bits=1
            if kind=='size':bad.file_size=audit.jar_audit.MAX_METADATA+1;bad.compress_size=bad.file_size
            with self.subTest(kind=kind),self.assertRaises(ValueError):audit.validated_infos([a,b,bad])
        with patch.object(audit.jar_audit,'MAX_ENTRIES',2),self.assertRaisesRegex(ValueError,'too many'):audit.validated_infos([zipfile.ZipInfo(audit.LANG[0]),zipfile.ZipInfo(audit.LANG[1]),zipfile.ZipInfo('extra')])

    def test_parse_errors_and_class_budget_visible(self):
        sha=self.make([('a.class',b'invalid'),('b.class',tiny_class()),('broken.mixins.json',b'{bad')])
        result=self.run_candidate(sha)
        self.assertEqual((result['class_scan']['attempted'],result['class_scan']['scanned']),(2,1))
        self.assertFalse(result['class_scan']['complete_outer_class_constants'])
        self.assertEqual(len(result['errors']),2)
        with patch.object(audit.jar_audit,'HARD_MAX_CLASSES',1):
            result=self.run_candidate(sha)
        self.assertEqual(result['class_scan']['skipped_due_to_limits'],1)

if __name__=='__main__':unittest.main()
