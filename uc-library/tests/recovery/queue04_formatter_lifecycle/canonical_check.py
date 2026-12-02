"""Maintained canonical replay: explicit canonical inputs, prebuilt host executables.

No archive rebuild/link, historical producer invocation or barrier lookup occurs here.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_bindings(path):
    bindings = json.loads(path.read_text())
    for filename, digest in bindings['files'].items():
        assert Path(filename).is_file() and sha(filename) == digest, filename
    return bindings


def native_replay(args, fixture, bindings):
    spec = importlib.util.spec_from_file_location('formatter_canonical_native', args.native)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    observed = module.observe(args.packet, args.expansion)
    expected = json.loads(json.dumps(fixture))
    # Only declared binary/asm filesystem relocations change. All instruction,
    # identity, write/call and actual-unmapping observations remain exact.
    relocations = bindings['native_path_relocations']
    for target in expected['targets']:
        for field in ['binary', 'asm']:
            old = target['original'][field]
            assert old in relocations, old
            target['original'][field] = relocations[old]
    assert observed == expected, 'native observation changed beyond declared paths'
    return {'native': observed, 'case_count': sum(len(t['cases']) for t in observed['targets'])}


def host_replay(args, fixture):
    targets = [t for t in fixture['targets'] if t['original']['role'] == args.role]
    assert len(targets) == 6
    symbols = subprocess.check_output(['/usr/bin/nm', '--defined-only', str(args.exe)], text=True).splitlines()
    linkmap = args.map.read_text()
    expected = {t['original']['demangled'].split('::')[2]: t['original']['mangled'] for t in targets}
    bindings = []
    for cls, name in expected.items():
        exact = [line for line in symbols if line.split()[-1] == name]
        assert len(exact) == 1, (name, exact)
        selection = re.search(r' \.text\.' + re.escape(name) + r'\n\s+0x[0-9a-f]+\s+0x[0-9a-f]+\s+(\S+)', linkmap)
        assert selection, (name, 'missing object attribution')
        selected = Path(selection.group(1)).resolve()
        assert selected.parent == args.object_root.resolve() and selected.name == cls + '.cpp.o', selected
        bindings.append({'mangled': name, 'symbol': exact[0], 'selected_object': str(selected), 'object_sha256': sha(selected)})
    argv = [str(args.exe.resolve())]
    result = subprocess.run(argv, capture_output=True, text=True, check=True)
    rows = []
    for line in result.stdout.splitlines():
        cls, mode, index, u, s, f, v = line.split()
        mode, index, u, s, f, v = map(int, [mode, index, u, s, f, v])
        assert cls in expected and mode in [0, 1] and index in range(3) and u + s == 1 and f == 1 and v in [0, 1]
        rows.append({'class': cls, 'mode': mode, 'case': index, 'unsized': u, 'sized': s, 'real_deallocator_forwarded': f, 'physical_core_vptr': v})
    assert len(rows) == 36 and len({(r['class'], r['mode'], r['case']) for r in rows}) == 36
    return {'argv': argv, 'role': args.role, 'originals': [t['original'] for t in targets], 'rows': rows, 'symbols': bindings, 'exe_sha256': sha(args.exe), 'map_sha256': sha(args.map)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['native', 'host'])
    parser.add_argument('--fixtures', required=True, type=Path)
    parser.add_argument('--bindings', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--exe', type=Path)
    parser.add_argument('--role', choices=['client', 'server'])
    parser.add_argument('--map', type=Path)
    parser.add_argument('--object-root', type=Path)
    parser.add_argument('--native', type=Path)
    parser.add_argument('--packet', type=Path)
    parser.add_argument('--expansion', type=Path)
    args = parser.parse_args()
    required = ['native', 'packet', 'expansion'] if args.mode == 'native' else ['exe', 'role', 'map', 'object_root']
    for field in required:
        assert getattr(args, field) is not None, field
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.out.parent / 'compiler-tmp'
    tmp.mkdir(exist_ok=True)
    os.environ.update({k: str(tmp.resolve()) for k in ['TMPDIR', 'TMP', 'TEMP']})
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    bindings = verify_bindings(args.bindings)
    fixture = json.loads(args.fixtures.read_text())
    result = native_replay(args, fixture, bindings) if args.mode == 'native' else host_replay(args, fixture)
    result.update({'adapter_sha256': sha(__file__), 'fixtures_sha256': sha(args.fixtures), 'bindings_sha256': sha(args.bindings), 'historical_acceptance': bindings['historical_acceptance'], 'canonical_readiness_admission': False, 'limitations': bindings['limitations']})
    args.out.write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
