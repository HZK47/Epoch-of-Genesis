"""Synthetic, offline crash and gate tests for producer drain versus admission."""
import importlib.util
import json
import os
from pathlib import Path
import unittest
from unittest import mock

STAGE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('drain_fixture', STAGE / 'test_research_slice_coordinator.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
m = fixture.m

class DrainFairnessTests(unittest.TestCase):
    setUp = fixture.Tests.setUp
    state0 = fixture.Tests.state0
    stopped_checkpoints = fixture.Tests.stopped_checkpoints

    def ready_to_drain(self):
        state = self.state0(); m.step(state, 1000); m.step(state, 1000); m.step(state, 1600)
        self.stopped_checkpoints()
        for path in (self.source/'progress.json', self.candidate/'progress.json'):
            os.utime(path, (1601, 1601))
        return state

    def test_busy_phase_outlasts_drain_deadline_then_admits(self):
        state = self.ready_to_drain()
        with mock.patch.object(m, 'static_child_clear', return_value=False):
            self.assertEqual(m.step(state, 1602), 'waiting_for_phase_admission')
            self.assertTrue(state['producers_drained']); self.assertEqual(state['drain_started'], 1600)
            self.assertEqual(m.step(m.load(), 2600), 'waiting_for_phase_admission')
        restored = m.load(); self.assertEqual(m.step(restored, 2601), 'drained')
        self.assertNotIn('drain_started', m.load()); self.assertNotIn('producers_drained', m.load())
        self.assertNotIn('static', self.launches)

    def test_crash_after_durable_producer_proof_rechecks_gates(self):
        state = self.ready_to_drain(); real_save = m.save
        def crash_after_save(value):
            real_save(value)
            if value.get('producers_drained'): raise RuntimeError('synthetic crash')
        with mock.patch.object(m, 'save', side_effect=crash_after_save):
            with self.assertRaisesRegex(RuntimeError, 'synthetic crash'): m.step(state, 1602)
        with mock.patch.object(m, 'no_matching_processes', return_value=False):
            self.assertEqual(m.step(m.load(), 2600), 'waiting_for_phase_admission')
        self.assertEqual(m.step(m.load(), 2601), 'drained')

    def test_freshness_and_dead_identity_rechecked_while_waiting(self):
        state = self.ready_to_drain()
        with mock.patch.object(m, 'static_child_clear', return_value=False):
            self.assertEqual(m.step(state, 1602), 'waiting_for_phase_admission')
        with mock.patch.object(m, 'process_dead', return_value=False):
            with self.assertRaisesRegex(ValueError, 'drained_producer_identity_unverified'): m.step(m.load(), 2600)
        os.utime(self.candidate/'progress.json', (1599, 1599))
        with self.assertRaisesRegex(ValueError, 'candidate_checkpoint_unverified'): m.step(m.load(), 2601)
        self.assertEqual(m.load()['phase'], 'draining'); self.assertNotIn('static', self.launches)

    def test_slow_or_unknown_producers_still_obey_deadline(self):
        state = self.ready_to_drain()
        with mock.patch.object(m, 'process_dead', return_value=False):
            self.assertEqual(m.step(state, 1601), 'draining')
            with self.assertRaisesRegex(ValueError, 'producer_drain_timeout'): m.step(state, 2501)
        self.assertNotIn('producers_drained', m.load())

    def test_parent_exit_before_child_checkpoint_does_not_claim_drain(self):
        state = self.ready_to_drain(); (self.candidate/'progress.json').unlink()
        with mock.patch.object(m, 'no_matching_processes', return_value=False):
            self.assertEqual(m.step(state, 1602), 'draining')
            self.assertNotIn('producers_drained', m.load())
            (self.candidate/'progress.json').write_text('{"status":"stopped"}')
            os.utime(self.candidate/'progress.json', (1603,1603))
            self.assertEqual(m.step(m.load(), 1603), 'waiting_for_phase_admission')
            self.assertTrue(m.load()['producers_drained'])
        self.assertEqual(m.step(m.load(),2600),'drained')

    def test_owner_and_foreign_markers_survive_wait(self):
        state = self.ready_to_drain(); m.OWNER['capture'].write_text('{"requested":true}')
        with mock.patch.object(m, 'static_child_clear', return_value=False):
            self.assertEqual(m.step(state, 1602), 'waiting_for_phase_admission')
        self.assertTrue(m.OWNER['capture'].exists())
        m.PAUSES['candidate'].write_text('{"foreign":true}')
        with self.assertRaisesRegex(ValueError, 'foreign_slice_pause'): m.step(m.load(), 2600)
        self.assertTrue(m.OWNER['capture'].exists()); self.assertEqual(json.loads(m.PAUSES['candidate'].read_text()), {'foreign':True})

    def test_invalid_durable_completion_flag_rejected(self):
        state = self.ready_to_drain(); state['drain_started'] = 1600
        for value in (False, 1, 'true'):
            state['producers_drained'] = value; m.save(state)
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'invalid_drained_state'): m.load()
        state['phase'] = 'static_start'; state['producers_drained'] = True; m.save(state)
        with self.assertRaisesRegex(ValueError, 'invalid_drained_state'): m.load()

    def test_stale_terminal_progress_from_earlier_queue_is_rejected(self):
        state=self.ready_to_drain()
        (self.source/'progress.json').write_text('{"status":"queue_exhausted"}')
        (self.candidate/'progress.json').write_text('{"status":"capture_exited_final_scan_complete"}')
        os.utime(self.source/'progress.json',(1,1));os.utime(self.candidate/'progress.json',(1,1))
        with self.assertRaisesRegex(ValueError,'capture_checkpoint_unverified'):m.step(state,1602)
        self.assertNotIn('producers_drained',m.load())
        os.utime(self.source/'progress.json',None)
        with self.assertRaisesRegex(ValueError,'candidate_checkpoint_unverified'):m.step(state,1603)
        self.assertNotIn('producers_drained',m.load())

    def test_wrong_or_missing_candidate_binding_blocks_stopped_and_terminal(self):
        state=self.ready_to_drain();binding=self.candidate/'binding.json'
        binding.unlink()
        with self.assertRaisesRegex(ValueError,'candidate_checkpoint_unverified'):m.step(state,1602)
        binding.write_text('{}')
        with self.assertRaisesRegex(ValueError,'candidate_binding_changed'):m.step(state,1603)
        (self.candidate/'progress.json').write_text('{"status":"capture_exited_final_scan_complete"}')
        with self.assertRaisesRegex(ValueError,'candidate_binding_changed'):m.step(state,1604)
        self.assertNotIn('producers_drained',m.load())

if __name__ == '__main__': unittest.main(verbosity=2)
