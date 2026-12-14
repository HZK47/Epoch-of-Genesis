import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_qualified_baseline as p
import artifact_rights

class QualifiedBaselineTests(unittest.TestCase):
    def setUp(self):
        parent=ROOT/'.tmp';parent.mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='qualified-baseline-tests-',dir=parent);self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
    def pair(self,expression='[21.0.40-beta,)',baseline='21.1.268'):
        source={'record_id':'manifest:000001','sha256':'1'*64,'source_url':'https://example.org/source.jar','dependency_metadata_source':'META-INF/neoforge.mods.toml'}
        item={'status':'range_unknown','source_record_id':source['record_id'],'source_sha256':source['sha256'],'source_url':source['source_url'],
            'declaring_mod_id':'example','dependency_mod_id':'neoforge','dependency_type':'required','declared_range':expression,'declared_side':'BOTH','baseline_version':baseline}
        return source,item
    def test_direct_match_never_claims_fallback_was_used(self):
        source,item=self.pair();rows,jobs,exact=p.prepare([source],[item],{'minecraft':'1.21.1','neoforge':'21.1.268'},artifact_rights.load_policy())
        self.assertTrue(exact);self.assertEqual(jobs,[(0,'21.1.268','[21.0.40-beta,)'),(1,'21.0.166','[21.0.40-beta,)')])
        p.apply_answers(rows,{0:True,1:True});self.assertEqual(rows[0]['modeled_range_result'],'direct_range_contains');self.assertIsNone(rows[0]['fallback_maven_range_contains'])
    def test_fallback_is_separate_from_direct_mismatch(self):
        for fallback,expected in ((True,'direct_mismatch_fallback_range_contains'),(False,'direct_and_fallback_ranges_exclude'),(None,'direct_mismatch_fallback_parse_error')):
            source,item=self.pair();rows,_,_=p.prepare([source],[item],{'minecraft':'1.21.1','neoforge':'21.1.268'},artifact_rights.load_policy())
            p.apply_answers(rows,{0:False,1:fallback});self.assertFalse(rows[0]['direct_maven_range_contains']);self.assertEqual(rows[0]['modeled_range_result'],expected)
    def test_nonpinned_baseline_does_not_model_fallback(self):
        source,item=self.pair(baseline='21.1.269');rows,jobs,exact=p.prepare([source],[item],{'minecraft':'1.21.1','neoforge':'21.1.269'},artifact_rights.load_policy())
        self.assertFalse(exact);self.assertIsNone(rows[0]['modeled_fallback_version']);self.assertEqual(len(jobs),1)
        p.apply_answers(rows,{0:False});self.assertEqual(rows[0]['modeled_range_result'],'direct_mismatch_fallback_not_modeled')
    def test_unsupported_and_parse_error_stay_unknown(self):
        source,item=self.pair(expression='>=21.0');rows,jobs,_=p.prepare([source],[item],{'minecraft':'1.21.1','neoforge':'21.1.268'},artifact_rights.load_policy())
        self.assertEqual(jobs,[]);self.assertEqual(rows[0]['modeled_range_result'],'unknown');self.assertEqual(rows[0]['status'],'unresolved')
        source,item=self.pair(expression='[1.21.1, 1.21.1)');rows,_,_=p.prepare([source],[item],{'minecraft':'1.21.1','neoforge':'21.1.268'},artifact_rights.load_policy())
        p.apply_answers(rows,{0:None,1:None});self.assertEqual(rows[0]['status'],'maven_parse_error');self.assertIsNone(rows[0]['direct_maven_range_contains'])
    def test_held_identity_is_rejected(self):
        policy=artifact_rights.load_policy();source,item=self.pair();source['record_id']=item['source_record_id']=next(iter(policy['record_ids']))
        source['sha256']=item['source_sha256']=next(iter(policy['sha256']))
        with self.assertRaises(artifact_rights.RightsHoldError):p.prepare([source],[item],{'minecraft':'1.21.1','neoforge':'21.1.268'},policy)
    def test_matrix_bytecode_requires_fallback_and_order_anchors(self):
        fake='''testVersionSupportMatrix\nBiPredicate.test\nStream.anyMatch\nprivate static something\n  static {};\n// String [1.21.1]\nVersionRange.containsVersion\n// String mod.minecraft\n// String 1.21\n// Method add:\n// String mod.neoforge\n// String 21.0.166\n// Method add:\n'''
        p.pinned_matrix_anchors(fake)
        with self.assertRaisesRegex(ValueError,'anchors differ'):p.pinned_matrix_anchors(fake.replace('21.0.166','21.0.167'))
        with self.assertRaisesRegex(ValueError,'order differs'):p.pinned_matrix_anchors(fake.replace('BiPredicate.test\nStream.anyMatch','Stream.anyMatch\nBiPredicate.test'))
    def test_stale_baseline_report_fails_closed(self):
        catalog=self.root/'catalog.jsonl';catalog.write_text('',encoding='utf-8')
        report=self.root/'baseline.jsonl';report.write_text('',encoding='utf-8')
        lock=self.root/'lock.json';lock.write_text(json.dumps({'neoforge_mdk':{'minecraft':'1.21.1','neoforge':'21.1.268'}}),encoding='utf-8')
        with (patch.object(p,'ROOT',self.root),patch.object(p,'CATALOG',catalog),patch.object(p,'INPUT',report),patch.object(p,'LOCK',lock),
              patch.object(p.artifact_rights,'load_policy',return_value={}),patch.object(p.artifact_rights,'held_refs',return_value=[]),
              patch.object(p.artifact_baseline,'build',return_value=[])):
            with self.assertRaisesRegex(ValueError,'stale or modified'):p.build(self.root)
    def test_recorded_evidence_keeps_fallback_separate(self):
        rows=[json.loads(x) for x in p.OUTPUT.read_text(encoding='utf-8').splitlines()];header=rows[0]
        self.assertEqual(header['unknown_pairs'],len(rows)-1);self.assertEqual(header['baseline_versions'],{'minecraft':'1.21.1','neoforge':'21.1.268'})
        self.assertTrue(header['pinned_matrix_modeled']);self.assertTrue(header['scan_incomplete'])
        self.assertFalse(any(r['source_record_id']=='manifest:000420' and r['declared_range']=='[1.21.1, 1.21.1)' for r in rows[1:]))
        self.assertTrue(any(r['record_id']=='manifest:000420' and r['declaring_mod_id']=='rare-ice' for r in header['unowned_dependency_tables']))
        ballast=next(r for r in rows[1:] if r['source_record_id']=='reserve:000029' and r['declared_range']=='[21.0.0-beta,21.1.227)')
        self.assertFalse(ballast['direct_maven_range_contains']);self.assertTrue(ballast['fallback_maven_range_contains'])
        self.assertEqual(ballast['modeled_range_result'],'direct_mismatch_fallback_range_contains')

if __name__=='__main__':unittest.main()
