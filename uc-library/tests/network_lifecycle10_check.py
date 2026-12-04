"""NEW, UNEXECUTED staged canonical adapter. No worker packet or build imports."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import os


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--executable', required=True)
    p.add_argument('--manifest', required=True)
    p.add_argument('--binding', required=True)
    p.add_argument('--scratch', required=True)
    a = p.parse_args()
    root = Path(__file__).resolve().parents[2]
    scratch = Path(a.scratch).resolve()
    if not scratch.is_relative_to(root / 'temp'):
        raise ValueError('Scratch must resolve inside repository temp/')
    scratch.mkdir(parents=True, exist_ok=True)
    temp = scratch / 'tmp'
    temp.mkdir(exist_ok=True)
    env = {**os.environ, 'TMPDIR': str(temp), 'TMP': str(temp), 'TEMP': str(temp)}
    manifest_path = Path(a.manifest).resolve()
    binding_path = Path(a.binding).resolve()
    manifest = json.loads(manifest_path.read_text())
    binding = json.loads(binding_path.read_text())
    executable = Path(a.executable).resolve()
    fixture = root / manifest['fixture']
    pins = {manifest_path: sha(manifest_path), binding_path: sha(binding_path),
            executable: binding['executable_sha256'], fixture: manifest['fixture_sha256']}
    for name, digest in manifest['source_sha256'].items():
        pins[root / name] = digest
    required = {'uc-library/src/Presonus/UC/NetworkClientManager.cpp',
                'uc-library/src/Presonus/Surface/NetworkSetupComponent.cpp'}
    observed = set()
    # Root supplies this after a fresh canonical build and reviews compile/depfile
    # provenance. Object hashes alone do not prove source-to-object provenance.
    for row in binding['production_objects']:
        if row['source'] not in required:
            raise ValueError('Unexpected canonical object source')
        if row['source_sha256'] != manifest['source_sha256'][row['source']]:
            raise ValueError('Canonical object source pin disagrees')
        pins[Path(row['path']).resolve()] = row['sha256']
        observed.add(row['source'])
    if observed != required:
        raise ValueError('Missing canonical production object binding')
    roles = set()
    symbols = []
    for i, row in enumerate(binding['archives']):
        archive = Path(row['path']).resolve()
        pins[archive] = row['sha256']
        if sha(archive) != row['sha256']:
            raise ValueError('Archive changed before symbol inspection')
        if row['role'] not in ('cs18', 'rm'):
            raise ValueError('Unknown archive role')
        roles.add(row['role'])
        result = subprocess.run(['nm', '-g', '--defined-only', str(archive)],
                                capture_output=True, text=True, env=env, check=True)
        (scratch / f'archive-{i}-symbols.log').write_text(result.stdout)
        defined = {line.split()[-1] for line in result.stdout.splitlines()
                   if len(line.split()) >= 3}
        expected = manifest['manager_symbols'] + (manifest['component_symbols']
                                                  if row['role'] == 'cs18' else [])
        if not set(expected) <= defined:
            raise ValueError('Missing exact production archive identities')
        symbols.append({'role': row['role'], 'verified_symbols': expected})
    if roles != {'cs18', 'rm'}:
        raise ValueError('Both canonical role archives are required')
    for path, digest in pins.items():
        if sha(path) != digest:
            raise ValueError('Stale input: ' + str(path))
    result = subprocess.run([str(executable), str(fixture)], capture_output=True,
                            text=True, env=env, timeout=120)
    (scratch / 'replay.log').write_text(result.stdout + result.stderr)
    for path, digest in pins.items():
        if sha(path) != digest:
            raise ValueError('Input changed during replay: ' + str(path))
    receipt = {'returncode': result.returncode, 'symbols': symbols,
               'input_sha256': {str(k): v for k, v in pins.items()},
               'readiness_admitted': False,
               'scope': 'Finite source port; instrumented test-only observation; original3 and manager7 separate.'}
    (scratch / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(result.stdout, end='')
    if result.returncode:
        raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
