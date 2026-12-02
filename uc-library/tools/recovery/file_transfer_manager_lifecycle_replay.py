#!/usr/bin/env python3
import sys
sys.dont_write_bytecode = True
import argparse
import json
import os
import pathlib
import subprocess
import time

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--executable', required=True)
    ap.add_argument('--fixture', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    root = pathlib.Path(args.repo).resolve()
    out = pathlib.Path(args.out).resolve()
    allowed = (root / 'temp/test-work').resolve()
    if not out.is_relative_to(allowed) or out == allowed:
        raise ValueError('--out must be a child of project temp/test-work')
    tmp = out / 'tmp'
    tmp.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    overrides = {key: str(tmp) for key in ('TMPDIR', 'TMP', 'TEMP')}
    overrides['PYTHONDONTWRITEBYTECODE'] = '1'
    env.update(overrides)
    argv = [str(pathlib.Path(args.executable).resolve())]
    start = time.time()
    result = subprocess.run(argv, cwd=root, env=env, text=True, capture_output=True)
    (out / 'host.stdout').write_text(result.stdout)
    (out / 'host.stderr').write_text(result.stderr)
    (out / 'host.command.json').write_text(json.dumps({
        'argv': argv, 'environment_overrides': overrides,
        'returncode': result.returncode, 'seconds': time.time() - start}, indent=2) + '\n')
    if result.returncode:
        raise RuntimeError('host lifecycle failed: ' + result.stderr)
    oracle = json.loads(pathlib.Path(args.fixture).read_text())
    observed_keys = set()
    expected_keys = {(role, variant, n, current) for role in range(2)
                     for variant in range(3) for n in range(3) for current in range(2)}
    for line in result.stdout.splitlines():
        key, events, cleared, finished, requests, reports = line.split('|')
        role, variant, n, current = map(int, key.split())
        identity = (role, variant, n, current)
        assert identity in expected_keys and identity not in observed_keys, identity
        observed_keys.add(identity)
        matches = [x for x in oracle['cases'] if x['role'] == ('client' if role == 0 else 'server')
                   and x['mangled'] == '_ZN8Presonus2UC19FileTransferManagerD' + str(variant) + 'Ev'
                   and x['count'] == n and x['singleton_current'] == bool(current)]
        assert len(matches) == 1, identity
        native = matches[0]
        expected = [10 + i for i in range(n)] + [20] + ([30] if variant == 0 else [])
        assert list(map(int, events.split(','))) == expected, identity
        # Native storage/free labels are explicit boundary model effects, not original Core/allocator execution.
        captured = [x for x in native['events'] if x not in ('list_d1', 'vector_d1')]
        modeled = ['node' + str(i) for i in range(n)] + ['vector_storage'] + (['manager_delete'] if variant == 0 else [])
        assert captured == modeled, identity
        assert bool(int(cleared)) == native['singleton_cleared'] and int(finished) == 0, identity
        assert int(requests) == int(n > 0) and int(reports) == n, identity
    assert observed_keys == expected_keys and oracle['case_count'] == 36
    (out / 'replay-result.json').write_text(json.dumps({
        'cases': len(observed_keys), 'passed': True,
        'native_scope': 'Original application instruction/call capture with explicit Core/imported allocator boundary models; no allocator-body execution or native deallocation proof.',
        'host_scope': 'Real pinned-provider lifecycle and real host deallocator; production insertion.',
        'limitations': oracle['limitations']}, indent=2) + '\n')
    print('36 bounded application-call/provider-model and host lifecycle comparisons PASS')

if __name__ == '__main__':
    main()
