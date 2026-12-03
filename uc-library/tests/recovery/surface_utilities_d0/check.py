"""Canonical-path replay proposal. No build, archive lookup or historical runner dependency."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def check_lines(lines):
    assert len(lines) == 32
    names = ['provider', 'DAWDialogHandlerD0', 'AudioUtilitiesPageD0', 'FaderUtilitiesPageD0']
    for i, line in enumerate(lines):
        mask, index = divmod(i, 4)
        params = 11 if index == 1 else 1
        children = bool(mask & 1) + 2 * bool(mask & 2) + bool(mask & 4)
        frees = bool(mask & 1) + bool(mask & 4)
        prefix = f'{names[index]} mask={mask} params={params} child_dtors={children} child_frees={frees} receiver_frees=1 events='
        assert line.startswith(prefix), line
        expected, next_id = [], 0
        if mask & 1:
            next_id += 1
            expected += [100 + next_id, 400]
        array_ids = []
        if mask & 2:
            array_ids = [next_id + 1, next_id + 2]
            next_id += 2
        if mask & 4:
            next_id += 1
            expected += [100 + next_id, 401]
        if array_ids:
            expected += [100 + array_ids[1], 100 + array_ids[0], 500]
        for param in range(params):
            expected += [200 + param, 300 + param]
        expected += [999]
        assert [int(x) for x in line[len(prefix):].split(',')] == expected

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--exe', type=Path, required=True)
    p.add_argument('--fixtures', type=Path, required=True)
    p.add_argument('--bindings', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    pins = json.loads(a.bindings.read_text())
    assert digest(a.fixtures) == pins['fixture_sha256']
    for path, expected in pins['repository_sources'].items():
        assert digest(path) == expected, path
    fixture = json.loads(a.fixtures.read_text())
    assert len(fixture['cases']) == 9
    assert {row['original']['mangled'] for row in fixture['cases']} == set(pins['originals'])
    for row in fixture['cases']:
        assert row['range_sha256'] == row['original']['sha256']
        assert [call['target'] for call in row['calls']] == [0x11b5e0, 0xad5c]
        assert all(call['receiver'] == 0x1000000 and call['boundary_intercepted'] for call in row['calls'])
    symbols = subprocess.check_output(['/usr/bin/nm', '--defined-only', a.exe], text=True)
    defined = {line.split()[-1] for line in symbols.splitlines() if line.split()}
    assert set(pins['originals']) <= defined
    result = subprocess.run([str(a.exe.resolve())], capture_output=True, text=True, check=True)
    check_lines(result.stdout.splitlines())
    for path, expected in pins['repository_sources'].items():
        assert digest(path) == expected, path
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({'passed': True, 'native_fixture_cases': 9,
        'exact_host_d0_cases': 24, 'provider_cases': 8, 'fixture_sha256': digest(a.fixtures),
        'bindings_sha256': digest(a.bindings), 'executable_sha256': digest(a.exe),
        'producer_sha256': digest(__file__), 'stdout': result.stdout,
        'limits': ['Native fixture preserves app instruction observations only; Core and native allocator were intercepted.',
                   'Linux provider/allocator execution is separate; no ARM32 layout/ABI/hardware claim.']}, indent=2) + '\n')
if __name__ == '__main__':
    main()
