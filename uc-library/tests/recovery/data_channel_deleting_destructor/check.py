"""Maintained CTest replay adapter proposal; no compile or historical path lookup.
Invoke against canonical executable and immutable independently native fixture.
All fresh receipts and native observations stay under explicit project scratch.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import shlex
import time

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['replay'])
    parser.add_argument('--executable', required=True)
    parser.add_argument('--fixture', required=True)
    parser.add_argument('--runtime', required=True)
    parser.add_argument('--object', required=True)
    parser.add_argument('--depfile', required=True)
    parser.add_argument('--linkmap', required=True)
    args = parser.parse_args()
    root = next(p for p in Path(__file__).resolve().parents if (p / 'uc-library').is_dir())
    here = Path(__file__).resolve().parent
    executable = Path(args.executable).resolve()
    fixture = Path(args.fixture).resolve()
    obj = Path(args.object).resolve()
    depfile = Path(args.depfile).resolve()
    linkmap = Path(args.linkmap).resolve()
    assert obj.is_file() and depfile.is_file() and linkmap.is_file()
    runtime = Path(args.runtime).resolve()
    assert executable.is_file() and fixture.is_file()
    assert runtime.is_relative_to(root / 'temp/test-work') or runtime.is_relative_to(root / 'temp/recovery-work')
    runtime.mkdir(parents=True, exist_ok=True)
    import tempfile
    output = Path(tempfile.mkdtemp(prefix='replay-', dir=runtime))
    env = {**os.environ, 'TMPDIR': str(output), 'TMP': str(output), 'TEMP': str(output), 'PYTHONDONTWRITEBYTECODE': '1'}
    # Relocation retains immutable original producer as native.py; its own ROOT
    # resolver must be relocated explicitly and hash-recorded by Root.
    oracle = here / 'native.py'
    expected = json.loads(fixture.read_text())
    hashes = {str(p): sha(p) for p in [executable, fixture, oracle, obj, depfile, linkmap, Path(__file__).resolve()]}
    commands = []
    def run(argv, label):
        start = time.time()
        result = subprocess.run(list(map(str, argv)), cwd=root, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = output / (label + '.log')
        log.write_text(result.stdout)
        commands.append({'argv':list(map(str,argv)), 'cwd':str(root), 'start_epoch':start, 'end_epoch':time.time(), 'returncode':result.returncode, 'log':str(log), 'sha256':sha(log)})
        assert result.returncode == 0, (label, result.stdout)
        return result.stdout
    receipt = {'passed':False, 'inputs':hashes, 'commands':commands}
    try:
        names = run(['nm', '--defined-only', executable], 'symbols')
        target = expected['original']['mangled']
        assert any(line.split()[-1] == target for line in names.splitlines() if line.split())
        relocations = run(['objdump', '-dr', obj], 'relocations')
        assert any('R_' in line and target in line.split()[-1] for line in relocations.splitlines())
        dependency_hashes = {}
        for name in shlex.split(depfile.read_text().replace('\\\n', ' ').split(':', 1)[1]):
            path = Path(name)
            path = (path if path.is_absolute() else root / path).resolve()
            assert path.is_file(), path
            dependency_hashes[str(path)] = sha(path)
        assert dependency_hashes
        assert 'DataChannel' in linkmap.read_text()
        receipt['full_MD_driver_dependencies'] = dependency_hashes
        assembly = run(['objdump', '-d', executable], 'calls')
        assert any('call' in line and '<' + target + '>' in line for line in assembly.splitlines())
        # Import doesn't execute the oracle; generate executes exact original ARM.
        import importlib.util
        spec = importlib.util.spec_from_file_location('data_channel_d0_oracle', oracle)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        fresh = module.generate()
        # Producer relocation changes only its own self hash. Root's relocation
        # manifest binds both producer bytes; all semantic/native fields must agree.
        fresh_without_hash = {k:v for k,v in fresh.items() if k != 'producer_sha256'}
        expected_without_hash = {k:v for k,v in expected.items() if k != 'producer_sha256'}
        assert fresh_without_hash == expected_without_hash
        (output / 'native.json').write_text(json.dumps(fresh, indent=2) + '\n')
        actual = run([executable], 'host')
        assert actual.strip() == 'exact DataChannel D0: one real target deallocation; borrowed queues survive'
        assert {str(p):sha(p) for p in [executable,fixture,oracle,obj,depfile,linkmap,Path(__file__).resolve()]} == hashes
        receipt.update({'passed':True, 'native_sha256':sha(output/'native.json'), 'exact_defined_and_called':target, 'domain':'One exact original D0 range, one host heap base object, actual target deallocation once and borrowed queue survival; no ABI/hardware/native allocator internals.'})
    finally:
        (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(output / 'receipt.json')
if __name__ == '__main__':
    main()
