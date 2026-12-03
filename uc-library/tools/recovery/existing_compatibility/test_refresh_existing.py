"""Regression checks for closing the registry reader before evidence processing."""
import contextlib
import unittest
from types import SimpleNamespace
from pathlib import Path
from refresh_existing import (read_selected_records, require_current_guard,
                              resolve_prior_proof, verified_union_passes)


class CompletedEvidenceTests(unittest.TestCase):
    def test_complete_union_uses_all_actual_runs(self):
        rows = [{'name': name, 'run': run} for name, run in
                [('old', 'original'), ('middle', 'partial_retry'), ('last', 'retry')]]
        self.assertEqual(verified_union_passes(
            {'passed': True, 'test_suites': 3, 'selection': rows}),
            {'old', 'middle', 'last'})

    def test_failed_incomplete_and_duplicate_unions_rejected(self):
        for checked in [
            {'passed': False, 'test_suites': 1, 'selection': [{'name': 'x'}]},
            {'passed': True, 'test_suites': 2, 'selection': [{'name': 'x'}]},
            {'passed': True, 'test_suites': 2,
             'selection': [{'name': 'x'}, {'name': 'x'}]},
        ]:
            with self.subTest(checked=checked), self.assertRaises(ValueError):
                verified_union_passes(checked)

    def test_prior_proofs_can_live_in_repository_evidence(self):
        root = Path.cwd().resolve()
        for reference in ('validation/proof.json', '../evidence/recovery/proof.json'):
            self.assertEqual(resolve_prior_proof(root, root / 'uc-library', reference),
                             (root / 'uc-library' / reference).resolve())

    def test_prior_proof_cannot_escape_repository(self):
        root = Path.cwd().resolve()
        for reference in ('../../outside-proof.json', '/etc/passwd'):
            with self.subTest(reference=reference), self.assertRaisesRegex(
                    ValueError, 'outside repository'):
                resolve_prior_proof(root, root / 'uc-library', reference)


class ReaderLifetimeTests(unittest.TestCase):
    def adapter(self, guard='current', fail=False):
        self.closed = False
        self.row = {'original_elf_sha256': 'elf', 'mangled': 'name',
                    'sources': {'src/body.cpp': 'hash'}}
        def records(status):
            if fail:
                raise RuntimeError('read failed')
            if status == 'ready':
                yield self.row
        @contextlib.contextmanager
        def snapshot(_library):
            try:
                yield SimpleNamespace(guard=guard, iter_records=records)
            finally:
                self.closed = True
        return SimpleNamespace(snapshot=snapshot)

    def test_returned_rows_are_detached_and_reader_closed(self):
        result = read_selected_records(self.adapter(), None,
                                       {('elf', 'name'): {}}, 'current')
        self.assertTrue(self.closed)
        self.row['sources']['src/body.cpp'] = 'changed after close'
        self.assertEqual(result['ready'][0]['sources']['src/body.cpp'], 'hash')
        self.assertEqual(result['pending'], [])

    def test_guard_drift_closes_reader_and_rejects(self):
        with self.assertRaisesRegex(ValueError, 'generation changed'):
            read_selected_records(self.adapter('other'), None,
                                  {('elf', 'name'): {}}, 'current')
        self.assertTrue(self.closed)

    def test_read_failure_closes_reader(self):
        with self.assertRaisesRegex(RuntimeError, 'read failed'):
            read_selected_records(self.adapter(fail=True), None,
                                  {('elf', 'name'): {}}, 'current')
        self.assertTrue(self.closed)

    def test_concurrent_change_before_output_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'changed during evidence processing'):
            require_current_guard(self.adapter('new-generation'), None, 'current')
        self.assertTrue(self.closed)

    def test_missing_original_is_not_silently_removed(self):
        with self.assertRaisesRegex(ValueError, 'originals missing'):
            read_selected_records(self.adapter(), None,
                                  {('other', 'missing'): {}}, 'current')
        self.assertTrue(self.closed)


if __name__ == '__main__':
    unittest.main()
