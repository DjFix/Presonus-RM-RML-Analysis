"""Run fresh exact native and externally built canonical host observations.

This checker never compiles or links. Core native calls remain boundaries;
actual pinned Core semantics are exercised by the provided host executable.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'uc-library/CMakeLists.txt').is_file())

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def normalized_native(case):
    roles = case['input_timer_roles']
    addresses = {roles['newest_owned']: 1, roles['oldest_owned']: 2,
                 case['receiver']: 3}
    parameters = {p: 10 + i for i, p in enumerate(case['input_parameters'])}
    events = []
    for event in case['events']:
        if event[0] == 'actual_host_free':
            events.append(addresses[event[1]])
        elif event[0] == 'remove_observer':
            assert event[2] == case['receiver']
            events.append(parameters[event[1]])
        else:
            assert event[0] == 'vector_remove'
    return events

def compare(native, host):
    assert len(native['cases']) == 8 and len(host) == 4
    assert len({(h['variant'], h['state']) for h in host}) == 4
    rows = []
    originals = set()
    for case in native['cases']:
        original = case['original']
        variant = 'D0' if original['mangled'].endswith('D0Ev') else 'D1'
        assert original['mangled'] == f'_ZN8Presonus5Panel19PhantomPowerControl{variant}Ev'
        matching = next(h for h in host if (h['variant'], h['state']) == (variant, case['case']))
        events = normalized_native(case)
        assert matching['passed'] is True and matching['events'] == events
        actual_object_frees = events.count(3)
        actual_timer_frees = events.count(1) + events.count(2)
        assert actual_object_frees == matching['real_object_free_during_variant'] == int(variant == 'D0')
        assert actual_timer_frees == matching['real_timer_frees']
        assert matching['provider_observers_remaining'] == 0
        assert case['main_parameter_cleared'] and case['stack_restored'] and case['returned_receiver']
        expected_provider_pcs = [559860, 559864, 559868, 255252, 255256, 255260]
        assert case['actual_delete_provider_pcs'] == expected_provider_pcs * (actual_object_frees + actual_timer_frees)
        originals.add((original['original_elf_sha256'], original['mangled']))
        rows.append({'original_elf_sha256': original['original_elf_sha256'],
                     'mangled': original['mangled'], 'role': original['role'],
                     'state': case['case'], 'normalized_native_events': events,
                     'host_events': matching['events'], 'passed': True})
    assert len(originals) == 4
    assert len({(r['original_elf_sha256'], r['mangled'], r['state']) for r in rows}) == 8
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--packet', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True, help='Project-local root for immutable run directories')
    args = parser.parse_args()
    executable = args.exe.resolve(strict=True)
    output = args.out.resolve()
    assert output.is_relative_to(ROOT)
    output.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='run-', dir=output))
    commands = []
    expanded = json.loads((HERE / 'expanded-input-bindings.json').read_text())
    assert all(digest(ROOT / path) == expected for path, expected in expanded.items())
    def run(argv, timeout):
        argv = list(map(str, argv))
        result = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True,
                                timeout=timeout, env=dict(os.environ, TMPDIR=str(work)))
        row = {'argv': argv, 'returncode': result.returncode}
        commands.append(row)
        (work / f'command-{len(commands):02}.log').write_text(result.stdout + result.stderr)
        (work / 'commands.json').write_text(json.dumps(commands, indent=2) + '\n')
        result.check_returncode()
        return result.stdout
    # Reviewed successor preflight reads actual canonical products after barrier.
    import binding
    canonical_binding = binding.capture(ROOT, executable)
    packet = args.packet.resolve(strict=True)
    manifest = json.loads((packet / 'MANIFEST.json').read_text())
    for path, expected in manifest.get('internal_files_sha256', {}).items():
        assert digest(packet / path) == expected, path
    target_rows = json.loads((HERE / 'targets.json').read_text())
    assert len(target_rows) == 4
    bindings = {str(executable): digest(executable),
                str(packet / 'MANIFEST.json'): digest(packet / 'MANIFEST.json'),
                str(HERE / 'targets.json'): digest(HERE / 'targets.json'),
                **{str(HERE / n): digest(HERE / n) for n in ('native.py', 'check.py', 'Replay.cpp', 'CMakeLists.txt', 'binding.py', 'expanded-input-bindings.json')}}
    current_sources = [
        'uc-library/src/Presonus/Panel/PhantomPowerControl.cpp',
        'uc-library/src/Presonus/Panel/control.cpp',
        'uc-library/include/presonus/panel/phantom_power_control.hpp',
        'uc-library/include/presonus/panel/control.hpp',
        'third_party/ccl-framework/core/portable/coreparams.h',
        'third_party/ccl-framework/core/portable/coreparams.cpp',
        'third_party/ccl-framework/core/public/corevector.h',
    ]
    bindings.update({str(ROOT / name): digest(ROOT / name) for name in current_sources})
    nm = run(['nm', '--defined-only', executable], 20)
    for row in target_rows:
        assert row['mangled'] in {line.split()[-1] for line in nm.splitlines() if line.split()}
    (work / 'host-symbols.txt').write_text(nm)
    run([sys.executable, '-B', HERE / 'native.py', '--packet', packet, '--out', work / 'native.json'], 90)
    host = [json.loads(run([executable, variant, state], 20))
            for variant in ('D0', 'D1') for state in ('empty', 'stateful')]
    (work / 'host.json').write_text(json.dumps({'cases': host}, indent=2) + '\n')
    native = json.loads((work / 'native.json').read_text())
    assert {(r['original_elf_sha256'], r['mangled']) for r in target_rows} == {
        (r['original']['original_elf_sha256'], r['original']['mangled']) for r in native['cases']}
    comparisons = compare(native, host)
    assert all(digest(Path(path)) == expected for path, expected in canonical_binding['seal_paths'].items())
    assert all(digest(Path(path)) == expected for path, expected in bindings.items())
    assert all(digest(ROOT / path) == expected for path, expected in expanded.items())
    bindings.update(expanded)
    result = {'schema': 'phantom_exact_destructors_bounded_result_v1',
              'passed': True, 'compilation_inside_checker': False,
              'reconstruction_handoff': False, 'readiness_admission': False,
              'bindings': bindings, 'commands': commands,
              'actual_canonical_binding': canonical_binding,
              'native_result_sha256': digest(work / 'native.json'),
              'host_result_sha256': digest(work / 'host.json'),
              'comparisons': comparisons,
              'domain': 'Four exact ELF+D0/D1 identities, each empty and three-distinct-parameter/two-owned-one-unrelated-timer states. Native original app + bound shipped delete/free-PLT instructions execute; real host libc.free and memory unmapping observed. Current canonical host executable independently exercises actual pinned CCL, production setter/startTimer registration, real observer removal and real frees.',
              'limits': ['Native Core vector/observer calls use explicit boundary models; no Core binary body executes.',
                         'Host parameter observer/vector operations use real pinned provider.',
                         'No firmware dynamic-loader/native libc, ARM32 source-port layout/ABI or hardware claim.',
                         'No allocation-failure, parameter-aliasing, concurrent/reentrant or invalid-storage coverage.',
                         'Root separately owns provider/archive binding, formatting, full Linux integration, source membership audit and guarded readiness admission.']}
    (work / 'RESULT.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'result': str(work / 'RESULT.json'), 'passed': True, 'exact_originals': 4, 'comparisons': 8}))

if __name__ == '__main__':
    main()
