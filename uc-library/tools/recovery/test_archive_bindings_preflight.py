"""Post-build pin regressions; no builds, test executables or external effects."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import integration_preflight as checks

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'uc-library/CMakeLists.txt').is_file())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ArchiveBindingsPreflightTests(unittest.TestCase):
    def setUp(self):
        base = Path(os.environ.get('ARCHIVE_PREFLIGHT_TEST_ROOT', ROOT / 'temp/test-work/archive-bindings-preflight'))
        base.mkdir(parents=True, exist_ok=True)
        self.work = Path(tempfile.mkdtemp(dir=base))  # retained reproduction fixtures
        self.archive = self.work / 'librole.a'
        self.archive.write_bytes(b'old successfully validated archive')
        self.manifest = self.work / 'bindings.json'
        self.manifest.write_text(json.dumps({self.archive.name: sha(self.archive)}))
        self.pin = sha(self.manifest)

    def inventory(self, count=1, command=None):
        return {'tests': [{'name': 'avb-%d' % i,
            'command': command or ['python', 'check.py', '--archive-bindings', self.manifest.name,
                                   '--archive-bindings-sha256', self.pin],
            'properties': [{'name': 'WORKING_DIRECTORY', 'value': str(self.work)}]}
            for i in range(count)]}

    def inspect(self, data=None):
        return checks.inspect_archive_bindings(data or self.inventory(), ROOT, self.work)

    def test_unchanged_old_manifest_rejects_rebuilt_archive(self):
        old_manifest = self.manifest.read_bytes()
        self.archive.write_bytes(b'new valid production build; old pin is now stale')
        report = self.inspect(self.inventory(37))
        self.assertFalse(report['passed'])
        self.assertEqual(self.manifest.read_bytes(), old_manifest)
        self.assertEqual(sha(self.manifest), self.pin)
        self.assertEqual(report['unique_manifests_checked'], 1)
        self.assertEqual(report['unique_files_checked'], 1)
        self.assertIn('Linked file hash drift', json.dumps(report['errors']))

    def test_valid_shared_manifest_hashes_once_for37_tests(self):
        with mock.patch.object(checks, '_archive_file_sha256', wraps=checks._archive_file_sha256) as hashed:
            report = self.inspect(self.inventory(37))
        self.assertTrue(report['passed'], report)
        self.assertEqual(report['tests_with_bindings'], 37)
        self.assertEqual(len(report['manifests']), 1)
        self.assertEqual(len(report['manifests'][0]['uses']), 37)
        self.assertEqual(report['unique_manifests_checked'], 1)
        self.assertEqual(hashed.call_count, 1)

    def test_malformed_and_missing_inputs_fail_closed(self):
        cases = [
            ['--archive-bindings', self.manifest.name],
            ['--archive-bindings-sha256', self.pin],
            ['--archive-bindings', '--archive-bindings-sha256', self.pin],
            ['--archive-bindings', self.manifest.name, '--archive-bindings', self.manifest.name,
             '--archive-bindings-sha256', self.pin],
            ['--archive-bindings', 'missing.json', '--archive-bindings-sha256', self.pin],
            ['--archive-bindings', self.manifest.name, '--archive-bindings-sha256', 'f' * 64],
        ]
        for command in cases:
            with self.subTest(command=command):
                self.assertFalse(self.inspect(self.inventory(command=command))['passed'])
        for malformed in ['[]', '{}', '{"librole.a": 42}', '{"librole.a": "bad"}',
                          '{"missing.a": "' + 'a' * 64 + '"}',
                          '{"librole.a":"' + 'a' * 64 + '","librole.a":"' + 'a' * 64 + '"}']:
            with self.subTest(manifest=malformed):
                self.manifest.write_text(malformed)
                self.pin = sha(self.manifest)
                self.assertFalse(self.inspect()['passed'])

    def test_cli_writes_failure_report_and_exits_nonzero(self):
        self.archive.write_bytes(b'rebuilt')
        inventory = self.work / 'inventory.json'
        inventory.write_text(json.dumps(self.inventory(37)))
        output = self.work / 'report.json'
        result = subprocess.run([sys.executable, '-B', str(Path(checks.__file__)), 'archive-bindings',
            '--repository', str(ROOT), '--build', str(self.work), '--inventory', str(inventory),
            '--output', str(output)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertFalse(json.loads(output.read_text())['passed'])
        self.assertEqual(json.loads(result.stdout)['unique_manifests_checked'], 1)

    def test_relative_paths_use_each_registered_working_directory(self):
        alternate = self.work / 'alternate'
        alternate.mkdir()
        (alternate / self.archive.name).write_bytes(b'different relative link target')
        data = self.inventory(2)
        # Same absolute manifest, different cwd: parse/hash manifest once,
        # but verify both actual linked file resolutions.
        for test in data['tests']:
            test['command'][3] = str(self.manifest)
        data['tests'][1]['properties'][0]['value'] = str(alternate)
        report = self.inspect(data)
        self.assertFalse(report['passed'])
        self.assertEqual(report['unique_manifests_checked'], 1)
        self.assertEqual(report['unique_files_checked'], 2)


if __name__ == '__main__':
    unittest.main()
