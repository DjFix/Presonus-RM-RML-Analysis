"""New standalone canonical adapter; predecessor local acceptances do not execute this file."""
import argparse, datetime, hashlib, json, os, pathlib, shlex, subprocess, tempfile

def digest(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--group', required=True, choices=('storm', 'field', 'fxbook'))
    p.add_argument('--executable', required=True, type=pathlib.Path)
    p.add_argument('--fixture', required=True, type=pathlib.Path)
    p.add_argument('--fixture-sha256', required=True)
    p.add_argument('--out-root', required=True, type=pathlib.Path)
    a = p.parse_args()
    root = pathlib.Path.cwd().resolve()
    if not __debug__:
        raise RuntimeError('Python assertion guards must remain enabled')
    exe, fixture = a.executable.resolve(), a.fixture.resolve()
    assert exe.is_file() and fixture.is_file() and digest(fixture) == a.fixture_sha256
    here = pathlib.Path(__file__).resolve().parent
    bindings = json.loads((here / 'BINDINGS.json').read_text())
    for path, expected in bindings['inputs'].items():
        assert digest(root / path) == expected, path
    build = root / 'temp/core-upstream/root-integration-01'
    assert exe.parent == build
    source = root / bindings['groups'][a.group]['driver']
    entries = json.loads((build / 'compile_commands.json').read_text())
    entry, = [e for e in entries if pathlib.Path(e['file']).resolve() == source]
    flags = entry.get('arguments') or shlex.split(entry['command'])
    effective = [f for f in flags if f.startswith(('-DNDEBUG', '-UNDEBUG'))]
    assert effective and effective[-1] == '-UNDEBUG', effective
    defined = {l.split()[-1] for l in subprocess.check_output(['nm', '--defined-only', str(exe)], text=True).splitlines() if l.split()}
    assert set(bindings['groups'][a.group]['symbols']) <= defined
    out = a.out_root.resolve()
    assert out.is_relative_to(root / 'temp/test-work')
    out.mkdir(parents=True, exist_ok=True)
    work = pathlib.Path(tempfile.mkdtemp(prefix=a.group + '-', dir=out))
    argv = [str(exe)] if a.group == 'storm' else [str(exe), str(fixture)]
    start = datetime.datetime.now(datetime.timezone.utc).isoformat()
    result = subprocess.run(argv, cwd=root, env={**os.environ, 'TMPDIR': str(work), 'TMP': str(work), 'TEMP': str(work)}, capture_output=True, text=True, timeout=120)
    (work / 'replay.log').write_text(result.stdout + result.stderr)
    assert result.returncode == 0, (argv, result.stdout, result.stderr)
    if a.group == 'storm':
        native = json.loads(fixture.read_text())
        for tag in (2, 9):
            case, = [c for c in native['cases'] if c['args'] == [True, 2, tag, 1., True, True, True, True]]
            expected = []
            for event in case['events']:
                if event[0] in ('groupDirty', 'recall'):
                    expected.append(event[0] + ':' + str(event[1]))
                elif event[0] == 'base':
                    expected.append('base')
            assert 'BOUNDARY ' + str(tag) + ' ' + ' '.join(expected) in result.stdout
    elif a.group == 'field':
        assert 'portable provider cases 216 plus refresh and actual destruction' in result.stdout
    else:
        assert 'portable raw add lifecycle cases 14 and ownership boundaries' in result.stdout
    receipt = {'group': a.group, 'start_utc': start, 'end_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'commands': [{'argv': argv, 'returncode': result.returncode}], 'executable_sha256': digest(exe), 'fixture_sha256': digest(fixture), 'assertions': {'active': True, 'effective_NDEBUG_flags': effective, 'actual_compile_entry': entry}, 'producer_sha256': digest(__file__), 'bindings_sha256': digest(here / 'BINDINGS.json'), 'scope': bindings['groups'][a.group]['domain'], 'fresh_native_execution': False, 'admission': False}
    (work / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print('PASS', a.group, 'proof', work / 'receipt.json')

if __name__ == '__main__':
    main()
