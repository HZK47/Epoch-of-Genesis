"""Safety tests for the nested multi-release JAR inspection."""
import hashlib, importlib.util, io, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('reflect_probe',ROOT/'tools/agent/immediatelyfast_reflect_probe.py')
probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)


def class_bytes(major): return bytes.fromhex('cafebabe0000')+major.to_bytes(2,'big')

def nested(mr=True,major=68,root_duplicate=False,extra=False):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w') as z:
        z.writestr('META-INF/MANIFEST.MF','Manifest-Version: 1.0\r\nMulti-Release: '+('true' if mr else 'false')+'\r\n\r\n')
        z.writestr(probe.BUILDER,class_bytes(52));z.writestr(probe.ASM,class_bytes(52))
        for name in probe.NAMES:z.writestr('META-INF/versions/24/'+probe.PREFIX+name+'.class',class_bytes(major))
        if root_duplicate:z.writestr(probe.PREFIX+probe.NAMES[0]+'.class',class_bytes(52))
        if extra:z.writestr('META-INF/versions/24/extra/Unreviewed.class',class_bytes(68))
    return stream.getvalue()

BUILDER="""  public static x get();
    Code:
      String net.lenni0451.reflect.bytecode.impl.classfile.ClassFileBuilder
      Classes.forName:
      areturn
      String org.objectweb.asm.Opcodes
      String jdk.internal.org.objectweb.asm.Opcodes
      String net.lenni0451.reflect.bytecode.impl.asm.ASMBuilder
      Classes.forName:
      areturn
      UnsupportedOperationException
    Exception table:
       from to target type
           0 27 28 Class java/lang/Throwable
  public abstract void another();
"""

class ReflectProbeTests(unittest.TestCase):
    def test_expected_nested_headers_and_no_root_counterparts(self):
        result=probe.inspect_nested(nested());self.assertEqual(result['versioned_classes'],5);self.assertEqual(result['versioned_major'],68);self.assertTrue(result['no_root_counterparts'])

    def test_manifest_version_and_root_shadow_are_rejected(self):
        for data in (nested(mr=False),nested(major=65),nested(root_duplicate=True),nested(extra=True)):
            with self.subTest(size=len(data)),self.assertRaises(ValueError):probe.inspect_nested(data)

    def test_fallback_control_flow_changes_are_rejected(self):
        self.assertTrue(all(probe.verify_builder(BUILDER).values()))
        for data in (BUILDER.replace('0 27 28 Class java/lang/Throwable','0 27 28 Class java/lang/Exception'),BUILDER.replace('ASMBuilder','OtherBuilder'),BUILDER.replace('ClassFileBuilder','OtherBuilder')):
            with self.subTest(data=data[-70:]),self.assertRaises(ValueError):probe.verify_builder(data)

    def test_main_manifest_duplicate_or_named_section_is_not_accepted(self):
        with self.assertRaises(ValueError):probe.main_manifest(b'Multi-Release: true\r\nMulti-Release: false\r\n\r\n')
        self.assertNotIn('multi-release',probe.main_manifest(b'Manifest-Version: 1.0\r\n\r\nMulti-Release: true\r\n'))

    def test_held_outer_rejected_before_archive_open(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
            fixture=Path(d);(fixture/'.git').mkdir();policy={'record_ids':frozenset({probe.RECORD}),'sha256':frozenset()}
            with patch.object(probe,'ROOT',fixture),patch.object(probe.artifact_rights,'POLICY_PATH',probe.artifact_rights.POLICY_PATH),patch.object(probe.artifact_rights,'CATALOG_PATH',probe.artifact_rights.CATALOG_PATH),patch.object(probe.artifact_rights,'BACKLOG_PATH',probe.artifact_rights.BACKLOG_PATH),patch.object(probe.artifact_rights,'load_current_policy',return_value=policy),patch.object(probe.zipfile,'ZipFile',side_effect=AssertionError('archive opened')):
                with self.assertRaises(probe.artifact_rights.RightsHoldError):probe.inspect(fixture)

    def test_held_nested_hash_rejected_before_nested_archive_open(self):
        (ROOT/'.tmp').mkdir(exist_ok=True);data=nested();digest=hashlib.sha256(data).hexdigest();stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as z:z.writestr(probe.MEMBER,data)
        raw=stream.getvalue();outer=hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
            fixture=Path(d);(fixture/'.git').mkdir();art=fixture/'.cache/mod-research/artifacts';art.mkdir(parents=True);(art/('manifest-000089--'+outer+'.jar')).write_bytes(raw)
            policy={'record_ids':frozenset(),'sha256':frozenset({digest})}
            with patch.object(probe,'ROOT',fixture),patch.object(probe,'OUTER',outer),patch.object(probe,'NESTED',digest),patch.object(probe.artifact_rights,'POLICY_PATH',probe.artifact_rights.POLICY_PATH),patch.object(probe.artifact_rights,'CATALOG_PATH',probe.artifact_rights.CATALOG_PATH),patch.object(probe.artifact_rights,'BACKLOG_PATH',probe.artifact_rights.BACKLOG_PATH),patch.object(probe.artifact_rights,'load_current_policy',return_value=policy),patch.object(probe,'inspect_nested',side_effect=AssertionError('nested archive opened')):
                with self.assertRaises(probe.artifact_rights.RightsHoldError):probe.inspect(fixture)

if __name__=='__main__':unittest.main()
