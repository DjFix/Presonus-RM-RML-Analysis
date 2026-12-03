"""Proposed maintained CTest adapter: exact default calls, no compile/link.
Root must relocate with the frozen native fixture before canonical registration.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    p = argparse.ArgumentParser()
    for arg in ('exe', 'object', 'fixture', 'fixture-sha256', 'out'):
        p.add_argument('--' + arg, required=True)
    a = p.parse_args()
    base = Path(a.out).resolve()
    root = Path(__file__).resolve().parents[4]
    if not base.is_relative_to(root / 'temp/test-work'):
        raise ValueError('Output must stay in project test scratch')
    base.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='replay-', dir=base)) / 'receipt.json'
    assert sha(a.fixture) == a.fixture_sha256
    native = json.loads(Path(a.fixture).read_text())
    assert native['success'] and native['mode'] == 'native'
    targets = native['details']['targets']
    expected = {t['mangled'] for t in targets}
    assert len(expected) == 2
    for name in expected:
        rows = [r for r in native['details']['observations'] if r['mangled'] == name]
        assert len(rows) == 2 and {r['seed'] for r in rows} == {53, 165}
        assert all(r['receiver_bytes_unchanged'] and r['stack_restored'] and r['r0_preserved'] for r in rows)
    logs = []
    def run(argv):
        r = subprocess.run(argv, text=True, capture_output=True)
        logs.append({'argv': argv, 'returncode': r.returncode, 'stdout': r.stdout, 'stderr': r.stderr})
        r.check_returncode()
        return r.stdout
    names = {line.split()[-1] for line in run(['/usr/bin/nm', '--defined-only', a.object]).splitlines() if line.split()}
    for name in expected:
        assert name in names
        wrapper = 'invoke_link' if '11linkChanged' in name else 'invoke_selection'
        relocation = run(['/usr/bin/objdump', '-dr', '--disassemble=' + wrapper, a.object])
        entry = run(['/usr/bin/objdump', '-d', '--disassemble=' + wrapper, a.exe])
        assert name in relocation and ('R_X86_64_PLT32' in relocation or 'R_X86_64_PC32' in relocation)
        assert '<' + name + '>' in entry
    assert run([a.exe]).splitlines() == ['0 53 unchanged', '1 53 unchanged', '0 165 unchanged', '1 165 unchanged']
    out.parent.mkdir(parents=True, exist_ok=True)
    proof = {'success': True, 'case_count': 4, 'native_case_count': 4,
             'inputs': {path: sha(path) for path in [a.exe, a.object, a.fixture, __file__]},
             'originals': targets, 'commands': logs, 'portable_ready': False,
             'limitations': ['Original return declarations unresolved; host source selects void.',
                             'No original layout/vtable/ARM ABI proof.',
                             'Root canonical compilation/source/provider/integration bindings remain required.']}
    with out.open('x') as stream:
        stream.write(json.dumps(proof, indent=2) + '\n')

if __name__ == '__main__':
    main()
