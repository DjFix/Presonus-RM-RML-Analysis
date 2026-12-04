"""Replay MainLCD typed observer lifecycle against the canonical executable."""
import argparse
import hashlib
import json
import os
import pathlib
import shlex
import subprocess
import tempfile


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--exe', type=pathlib.Path, required=True)
    parser.add_argument('--out-root', type=pathlib.Path, required=True)
    args = parser.parse_args()
    root = pathlib.Path.cwd().resolve()
    here = pathlib.Path(__file__).resolve().parent
    bindings = json.loads((here / 'BINDINGS.json').read_text())
    for name, expected in bindings['inputs'].items():
        path = root / name
        assert path.is_file() and digest(path) == expected, path
    build = root / 'temp/core-upstream/root-integration-01'
    executable = args.exe.resolve()
    assert executable.is_file() and executable.parent == build, executable
    driver = here / 'Replay.cpp'
    matches = [row for row in json.loads((build / 'compile_commands.json').read_text())
               if pathlib.Path(row['file']).resolve() == driver]
    assert len(matches) == 1, matches
    entry = matches[0]
    flags = entry.get('arguments') or shlex.split(entry['command'])
    effective = [flag for flag in flags if flag.startswith(('-DNDEBUG', '-UNDEBUG'))]
    assert effective and effective[-1] == '-UNDEBUG', ('assertions disabled', effective)
    object_arg = flags[flags.index('-o') + 1]
    object_path = pathlib.Path(object_arg)
    if not object_path.is_absolute():
        object_path = pathlib.Path(entry['directory']) / object_path
    assert object_path.is_file(), object_path
    defined = {line.split()[-1] for line in subprocess.check_output(
        ['nm', '--defined-only', str(executable)], text=True).splitlines() if line.split()}
    relocation = subprocess.check_output(['objdump', '-dr', str(object_path)], text=True)
    for symbol in bindings['symbols']:
        assert symbol in defined and symbol in relocation, symbol
    link_map = build / 'canonical-link-provenance/MainLCDTypedObserverLifecycleReplay.map'
    assert link_map.is_file(), link_map
    native = json.loads((here / 'native_observations.json').read_text())
    assert native['case_count'] == len(native['cases']) == 6
    assert {(c['mangled'], c['linked']) for c in native['cases']} == {
        (symbol, linked) for symbol in bindings['symbols'] for linked in (False, True)}
    elf = root / bindings['elf_path']
    assert digest(elf) == native['elf_sha256']
    raw = elf.read_bytes()
    for case in native['cases']:
        span = case['range']
        assert hashlib.sha256(raw[span['file_offset']:span['file_offset'] + span['size']]).hexdigest() == span['range_sha256']
        writes = [event for event in case['events'] if event['event'] == 'write']
        assert len(writes) == (2 if case['linked'] else 1)
        assert all(event['value'] == 0 and event['size'] == 4 for event in writes)
        boundaries = [event['event'] for event in case['events'] if event['event'] != 'write']
        expected = ['page-vector-boundary', 'view-vector-boundary', 'Core::Portable::ComponentD2-source-provider-boundary']
        if 'D0' in case['mangled']:
            expected.append('native-operator-delete-boundary')
        assert boundaries == expected, case
    out = args.out_root.resolve()
    assert out.is_relative_to(root / 'temp/test-work'), out
    out.mkdir(parents=True, exist_ok=True)
    work = pathlib.Path(tempfile.mkdtemp(prefix='mainlcd-', dir=out))
    env = dict(os.environ, TMPDIR=str(work), TMP=str(work), TEMP=str(work), PRESONUS_TEST_WORK=str(work / 'files'))
    result = subprocess.run([str(executable)], cwd=root, env=env, text=True, capture_output=True, timeout=60)
    (work / 'replay.log').write_text(result.stdout + result.stderr)
    assert result.returncode == 0 and result.stdout.strip() == 'portable lifecycle cases=15', (result.returncode, result.stdout, result.stderr)
    receipt = dict(executable_sha256=digest(executable), replay_object_sha256=digest(object_path), link_map_sha256=digest(link_map), assertions=dict(active=True, effective_flags=effective, compile_entry=entry), bindings_sha256=digest(here / 'BINDINGS.json'), native_cases=6, portable_cases=15, command=[str(executable)], returncode=result.returncode, scope=bindings['validation_domain'], limitations=bindings['limitations'], historical_provenance=bindings['historical_provenance'])
    (work / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print('PASS next22 MainLCD proof', work / 'receipt.json')


if __name__ == '__main__':
    main()
