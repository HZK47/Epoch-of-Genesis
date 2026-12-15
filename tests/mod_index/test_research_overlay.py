"""Regression tests for source-cited resumable mod research."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('eog_mod_index_overlay', ROOT / 'tools/agent/mod_index.py')
index = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(index)


def subject():
    return {'record_id': 'manifest:000001', 'name': 'Example Mod', 'research_list': 'manifest',
            'list_entry': {'fields': {'Link': 'https://example.org/project'}}}


def row(status='in_progress', attempts=None, findings=None):
    return {'record_id': 'manifest:000001', 'name': 'Example Mod', 'research_list': 'manifest',
            'source_link': 'https://example.org/project', 'status': status,
            'attempts': list(attempts or []), 'findings': list(findings or [])}


def attempt(number, outcome='no_information', target=None):
    return {'attempt_id': 'a' + str(number), 'method': 'official_page',
            'target': target or ('https://example.org/page/' + str(number)),
            'observed_at': '2026-12-13T12:00:00Z', 'outcome': outcome,
            'evidence': 'The requested page was inspected.'}


def finding(attempt_id='a1'):
    return {'field': 'supported_version', 'summary': 'The project documents one compatible version.',
            'source_url': 'https://example.org/page/1', 'scope': 'Example mod version 1',
            'observed_at': '2026-12-13T12:00:00Z', 'attempt_id': attempt_id}


class ResearchOverlayTests(unittest.TestCase):
    def test_failure_requires_ten_distinct_definitive_negative_leads(self):
        with self.assertRaises(ValueError):
            index.validate_research(row('failed', [attempt(i) for i in range(9)]), subject())
        self.assertEqual(index.validate_research(row('failed', [attempt(i) for i in range(10)]), subject()), 10)
        repeated = [attempt(i, target='https://example.org/same') for i in range(10)]
        with self.assertRaises(ValueError):
            index.validate_research(row('failed', repeated), subject())
        changed_labels = [dict(attempt(i, target='https://example.org/same'), method='method' + str(i)) for i in range(10)]
        with self.assertRaises(ValueError):
            index.validate_research(row('failed', changed_labels), subject())
        unavailable = [attempt(i, 'blocked') for i in range(10)]
        with self.assertRaises(ValueError):
            index.validate_research(row('failed', unavailable), subject())
        rate_limited = [dict(attempt(i), http_status=429) for i in range(10)]
        with self.assertRaises(ValueError):
            index.validate_research(row('failed', rate_limited), subject())
        unauthorized = [dict(attempt(i), http_status=403) for i in range(10)]
        with self.assertRaises(ValueError):
            index.validate_research(row('failed', unauthorized), subject())
        with self.assertRaises(ValueError):
            index.validate_research(row('failed', [attempt(i) for i in range(10)] + [attempt(10, 'success')]), subject())

    def test_identity_guard_rejects_same_name_different_project(self):
        item = row()
        item['source_link'] = 'https://different.example/project'
        with self.assertRaises(ValueError):
            index.validate_research(item, subject())
        item = row()
        item['name'] = 'Other Mod'
        with self.assertRaises(ValueError):
            index.validate_research(item, subject())
        item = row()
        item['research_list'] = 'reserve'
        with self.assertRaises(ValueError):
            index.validate_research(item, subject())

    def test_provenance_and_status_are_required(self):
        good = row('researched', [attempt(1, 'success')], [finding()])
        self.assertEqual(index.validate_research(good, subject()), 0)
        for key in ('source_url', 'scope', 'summary', 'observed_at'):
            bad = row('researched', [attempt(1, 'success')], [finding()])
            bad['findings'][0][key] = ''
            with self.assertRaises(ValueError, msg=key):
                index.validate_research(bad, subject())
        bad = row('researched', [attempt(1, 'blocked')], [finding()])
        with self.assertRaises(ValueError):
            index.validate_research(bad, subject())
        bad = row('researched', [attempt(1, 'success')], [finding()])
        bad['findings'][0]['source_url'] = 'file:///secret'
        with self.assertRaises(ValueError):
            index.validate_research(bad, subject())
        bad = row('researched', [attempt(1, 'success')], [finding()])
        bad['attempts'][0]['observed_at'] = '2026-12-13'
        with self.assertRaises(ValueError):
            index.validate_research(bad, subject())

    def test_merge_resumes_idempotently_and_refuses_conflicting_attempt(self):
        temp_root = ROOT / '.tmp'
        temp_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='research-test-', dir=temp_root) as temp:
            out = Path(temp) / 'out'
            out.mkdir()
            batch = Path(temp) / 'batch.jsonl'
            def write(value):
                batch.write_text(json.dumps(value) + '\n', encoding='utf-8')
            with mock.patch.object(index, 'OUT', out), mock.patch.object(index, 'research_subjects', return_value={'manifest:000001': subject()}), contextlib.redirect_stdout(io.StringIO()):
                write(row('in_progress', [attempt(1, 'success')]))
                index.merge_research(batch)
                write(row('researched', [attempt(2)], [finding('a1')]))
                index.merge_research(batch)
                dest = out / index.RESEARCH_FILE
                data = dest.read_bytes()
                merged = json.loads(data)
                self.assertEqual(len(merged['attempts']), 2)
                self.assertEqual(len(merged['findings']), 1)
                index.merge_research(batch)
                self.assertEqual(dest.read_bytes(), data)
                conflict = attempt(1, 'success')
                conflict['evidence'] = 'Different evidence for the same attempt.'
                write(row('in_progress', [conflict]))
                with self.assertRaises(ValueError):
                    index.merge_research(batch)
                self.assertEqual(dest.read_bytes(), data)

    def test_merge_preserves_extra_fields_and_distinguishes_null_from_absent(self):
        with tempfile.TemporaryDirectory(prefix='research-extra-', dir=ROOT / '.tmp') as temp:
            out=Path(temp)/'out';out.mkdir();batch=Path(temp)/'batch.jsonl';dest=out/index.RESEARCH_FILE
            original=row();original.update(owner_note={'keep':[1,2]},explicit_null=None,number=1)
            dest.write_text(json.dumps(original)+'\n',encoding='utf8')
            incoming=row(attempts=[attempt(1,'success')]);incoming['new_null']=None
            batch.write_text(json.dumps(incoming)+'\n',encoding='utf8')
            with mock.patch.object(index,'OUT',out),mock.patch.object(index,'research_subjects',return_value={'manifest:000001':subject()}),contextlib.redirect_stdout(io.StringIO()):
                index.merge_research(batch);merged=json.loads(dest.read_bytes())
                self.assertEqual(merged['owner_note'],{'keep':[1,2]});self.assertIn('explicit_null',merged);self.assertIsNone(merged['explicit_null']);self.assertIn('new_null',merged);self.assertIsNone(merged['new_null']);self.assertEqual(merged['number'],1)
                original_bytes=dest.read_bytes();index.merge_research(batch);self.assertEqual(dest.read_bytes(),original_bytes)
                for key,value in (('explicit_null',False),('number',True),('owner_note',{'keep':[1,3]})):
                    changed=dict(incoming);changed[key]=value;batch.write_text(json.dumps(changed)+'\n',encoding='utf8')
                    with self.assertRaisesRegex(ValueError,'extra_research_field_conflict'):index.merge_research(batch)
                    self.assertEqual(dest.read_bytes(),original_bytes)

    def test_later_conflict_aborts_all_rows_before_publication(self):
        with tempfile.TemporaryDirectory(prefix='research-extra-', dir=ROOT / '.tmp') as temp:
            out=Path(temp)/'out';out.mkdir();batch=Path(temp)/'batch.jsonl';dest=out/index.RESEARCH_FILE
            first=row();second=dict(row(),record_id='manifest:000002',name='Second',source_link='https://example.org/second',user_field=None)
            original=''.join(json.dumps(x)+'\n' for x in (first,second)).encode();dest.write_bytes(original)
            incoming1=row(attempts=[attempt(1,'success')]);incoming2=dict(second,user_field='changed')
            batch.write_text(''.join(json.dumps(x)+'\n' for x in (incoming1,incoming2)),encoding='utf8')
            second_subject={'record_id':'manifest:000002','name':'Second','research_list':'manifest','list_entry':{'fields':{'Link':'https://example.org/second'}}}
            with mock.patch.object(index,'OUT',out),mock.patch.object(index,'research_subjects',return_value={'manifest:000001':subject(),'manifest:000002':second_subject}),contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(ValueError,'extra_research_field_conflict'):index.merge_research(batch)
            self.assertEqual(dest.read_bytes(),original)

    def test_existing_attempt_extra_value_type_is_not_silently_overwritten(self):
        with tempfile.TemporaryDirectory(prefix='research-extra-', dir=ROOT / '.tmp') as temp:
            out=Path(temp)/'out';out.mkdir();batch=Path(temp)/'batch.jsonl';dest=out/index.RESEARCH_FILE
            old_attempt=dict(attempt(1,'success'),user_rank=1);old=row(attempts=[old_attempt]);dest.write_text(json.dumps(old)+'\n',encoding='utf8');before=dest.read_bytes()
            new_attempt=dict(old_attempt,user_rank=True);batch.write_text(json.dumps(row(attempts=[new_attempt]))+'\n',encoding='utf8')
            with mock.patch.object(index,'OUT',out),mock.patch.object(index,'research_subjects',return_value={'manifest:000001':subject()}),contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(ValueError):index.merge_research(batch)
            self.assertEqual(dest.read_bytes(),before)

    @staticmethod
    def sharing_denied(winerror=5):
        error=PermissionError(13,'sharing denied');error.winerror=winerror
        return error

    def test_transient_windows_sharing_denial_retries_then_succeeds(self):
        with tempfile.TemporaryDirectory(prefix='replace-test-',dir=ROOT/'.tmp') as temp:
            destination=Path(temp)/'overlay';destination.write_bytes(b'baseline')
            source=Path(temp)/'replacement';source.write_bytes(b'updated')
            real_replace=index.os.replace;calls=[]
            def replace(a,b):
                calls.append((a,b))
                if len(calls)<3:raise self.sharing_denied(32)
                return real_replace(a,b)
            with mock.patch.object(index.os,'name','nt'),mock.patch.object(index.os,'replace',side_effect=replace),mock.patch.object(index.time,'sleep'):
                index._replace_research_overlay(source,destination,b'baseline')
            self.assertEqual(len(calls),3);self.assertEqual(destination.read_bytes(),b'updated')

    def test_repeated_sharing_denial_is_bounded(self):
        with tempfile.TemporaryDirectory(prefix='replace-test-',dir=ROOT/'.tmp') as temp:
            destination=Path(temp)/'overlay';destination.write_bytes(b'baseline')
            source=Path(temp)/'replacement';source.write_bytes(b'updated')
            with mock.patch.object(index.os,'name','nt'),mock.patch.object(index.os,'replace',side_effect=self.sharing_denied()) as replace,mock.patch.object(index.time,'sleep') as sleep:
                with self.assertRaises(PermissionError):index._replace_research_overlay(source,destination,b'baseline')
            self.assertEqual(replace.call_count,8);self.assertEqual(sleep.call_count,7);self.assertEqual(destination.read_bytes(),b'baseline')

    def test_changed_baseline_aborts_before_retry(self):
        with tempfile.TemporaryDirectory(prefix='replace-test-',dir=ROOT/'.tmp') as temp:
            destination=Path(temp)/'overlay';destination.write_bytes(b'baseline')
            source=Path(temp)/'replacement';source.write_bytes(b'updated')
            def replace(a,b):destination.write_bytes(b'external-change');raise self.sharing_denied()
            with mock.patch.object(index.os,'name','nt'),mock.patch.object(index.os,'replace',side_effect=replace) as call,mock.patch.object(index.time,'sleep'):
                with self.assertRaisesRegex(ValueError,'changed during merge'):index._replace_research_overlay(source,destination,b'baseline')
            self.assertEqual(call.call_count,1);self.assertEqual(destination.read_bytes(),b'external-change')

    def test_exhausted_sharing_error_identifies_replace_stage(self):
        with tempfile.TemporaryDirectory(prefix='replace-test-',dir=ROOT/'.tmp') as temp:
            destination=Path(temp)/'overlay';destination.write_bytes(b'baseline')
            source=Path(temp)/'replacement';source.write_bytes(b'updated')
            with mock.patch.object(index.os,'name','nt'),mock.patch.object(index.os,'replace',side_effect=self.sharing_denied()),mock.patch.object(index.time,'sleep'):
                with self.assertRaises(PermissionError) as caught:index._replace_research_overlay(source,destination,b'baseline')
            self.assertEqual(caught.exception.eog_stage,'merge_replace')

    def test_non_windows_and_other_errors_are_not_retried(self):
        with tempfile.TemporaryDirectory(prefix='replace-test-',dir=ROOT/'.tmp') as temp:
            destination=Path(temp)/'overlay';destination.write_bytes(b'baseline')
            source=Path(temp)/'replacement';source.write_bytes(b'updated')
            for platform,error in [('posix',self.sharing_denied()),('nt',self.sharing_denied(123)),('nt',OSError('other'))]:
                with self.subTest(platform=platform,error=type(error).__name__),mock.patch.object(index.os,'name',platform),mock.patch.object(index.os,'replace',side_effect=error) as call,mock.patch.object(index.time,'sleep') as sleep:
                    with self.assertRaises(OSError):index._replace_research_overlay(source,destination,b'baseline')
                    self.assertEqual(call.call_count,1);sleep.assert_not_called()

    def test_duplicate_research_id_and_duplicate_json_keys_rejected(self):
        temp_root = ROOT / '.tmp'
        temp_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='research-test-', dir=temp_root) as temp:
            path = Path(temp) / 'batch.jsonl'
            item = json.dumps(row())
            path.write_text(item + '\n' + item + '\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                index.read_research(path, {'manifest:000001': subject()})
            path.write_text('{"record_id":"a","record_id":"b"}\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                index.read_research(path, {'manifest:000001': subject()})

    def test_empty_overlay_defaults_to_pending(self):
        temp_root = ROOT / '.tmp'
        temp_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='research-test-', dir=temp_root) as temp:
            with mock.patch.object(index, 'OUT', Path(temp)):
                output, stats = index.generate()
        first = json.loads(output['mod-index.jsonl'].splitlines()[0])
        self.assertEqual(first['fresh_research']['status'], 'pending')
        self.assertEqual(first['fresh_research']['attempts'], [])
        self.assertEqual(first['fresh_research']['findings'], [])
        self.assertEqual(stats['research_overlay']['records_with_research'], 0)
        self.assertEqual(stats['research_overlay']['status_counts_including_pending']['pending'], stats['output_records'])


if __name__ == '__main__':
    unittest.main()
