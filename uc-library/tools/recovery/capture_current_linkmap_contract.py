"""Finite read-only ten-target current link-map provenance; no relink/replay.
Root freezes source/build artifacts while capturing. Old contracts stay intact.
Uses the actual canonical strict member/duplicate verifier shared by both tests.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import shlex
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'uc-library').is_dir())
BUILD = ROOT / 'temp/core-upstream/root-integration-01'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def save(path, value):
    with path.open('x') as output:
        output.write(json.dumps(value, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prior', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--root-release', type=Path, required=True)
    args = parser.parse_args()
    output = args.out.resolve()
    need(output.is_relative_to(ROOT / 'evidence/recovery'), 'Evidence-only output')
    need(not output.exists(), 'Preserve prior outputs; new directory required')
    release = json.loads(args.root_release.read_text())
    need(release['read_only_current_artifact_capture_authorized'] is True, 'Root read-only release required')
    prior = json.loads(args.prior.read_text())
    need(len(prior['targets']) == 10, 'Exact ten incumbent targets required')
    source = ROOT / 'uc-library/tests/recovery/connection_transport_eighteen/link_provenance.py'
    other = ROOT / 'uc-library/tests/recovery/sl_channel49/link_provenance.py'
    need(source.read_bytes() == other.read_bytes(), 'Two consumers strict verifier diverged; review separately')
    lp = load_module('link_provenance_capture', source)
    helper = load_module('canonical_compile_capture', ROOT / 'uc-library/tools/recovery/canonical_compile_bindings.py')

    def sha(path):
        return lp.sha(Path(path).resolve())

    def binding(path):
        path = Path(path).resolve()
        return {'path': str(path.relative_to(ROOT)), 'sha256': sha(path)}

    producer = binding(Path(__file__))
    prior_binding = binding(args.prior)
    release_binding = binding(args.root_release)
    verifier_bindings = [binding(source), binding(other), binding(ROOT / 'uc-library/tools/recovery/canonical_compile_bindings.py')]
    table = BUILD / 'compile_commands.json'
    table_binding = binding(table)
    rows = json.loads(table.read_text())
    actual = {}
    targets = {}
    delta = []
    commands = []
    sdk = BUILD / 'upstream-core/sdk/lib'
    allowed = [BUILD / 'libpresonus_uc.a', *[sdk / name for name in ('libcorelib.a', 'libpresonus_core_allocator.a', 'libpresonus_png.a', 'libpresonus_zlib.a')], BUILD / 'private-glibc29-provider/libpresonus_private_glibc29.a']

    def closure(depfile, directory, obj):
        paths = helper.make_dependencies(depfile, directory, obj, target_directory=BUILD)
        need(all(path.stat().st_mtime_ns <= obj.stat().st_mtime_ns for path in paths), 'Compiled object older than dependency; explicit completed build required')
        result = {str(path): sha(path) for path in sorted(paths)}
        installed = BUILD / 'upstream-core/sdk/include/presonus-core-5/core'
        for path in paths:
            if path.is_relative_to(installed):
                original = ROOT / 'third_party/ccl-framework/core' / path.relative_to(installed)
                need(original.is_file() and sha(original) == result[str(path)], 'Installed Core header differs from pinned source')
                result[str(original)] = sha(original)
        return result

    def run(argv):
        # Exact symbol metadata only. Never invoke the tested program/native producer.
        need(argv and argv[0] == 'nm', 'Only finite nm metadata observations permitted')
        result = subprocess.run(list(map(str, argv)), cwd=ROOT, capture_output=True, text=True)
        commands.append({'argv': list(map(str, argv)), 'returncode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr})
        need(result.returncode == 0, 'Metadata command failed; preserve receipt')
        return result.stdout

    output.mkdir(parents=True)
    try:
        for key, old in prior['targets'].items():
            executable = ROOT / key
            mapfile = ROOT / old['map']
            link = ROOT / prior['actual_links'][key]['link']['path']
            tokens = shlex.split(link.read_text())
            need(tokens.count('-o') == 1, 'Unique actual canonical output required')
            need(helper.absolute(tokens[tokens.index('-o') + 1], BUILD) == executable, 'Link output differs from contract target')
            map_tokens = [token for token in tokens if token.startswith('-Wl,-Map,') or token.startswith('-Wl,-Map=')]
            need(len(map_tokens) == 1, 'Unique actual canonical map linker option required')
            map_name = map_tokens[0].removeprefix('-Wl,-Map,').removeprefix('-Wl,-Map=')
            need(helper.absolute(map_name, BUILD) == mapfile, 'Map not emitted by actual target link command')
            drivers = []
            for row in rows:
                argv = helper.arguments(row)
                obj = helper.output_path(argv, Path(row['directory']), row.get('output'))
                if link.parent in obj.parents:
                    drivers.append((row, obj))
            need(len(drivers) == 1, 'Exact unique canonical driver translation unit required')
            row, obj = drivers[0]
            dep = Path(str(obj) + '.d')
            driver = {'actual_compile_entry': row, 'object': {'path': str(obj), 'sha256': sha(obj)}, 'source': binding(Path(row['file']))}
            targets[key] = {'map': old['map'], 'sha256': sha(mapfile)}
            actual[key] = {'link': binding(link), 'executable': binding(executable), 'driver': driver, 'depfile': binding(dep), 'dependencies': closure(dep, Path(row['directory']), obj)}
            delta.append({'target': key, 'previous_map_sha256': old['sha256'], 'current_map_sha256': targets[key]['sha256'], 'map_changed': old['sha256'] != targets[key]['sha256'], 'previous_actual_link': prior['actual_links'][key], 'current_actual_link': {name: actual[key][name] for name in ('link', 'executable')}})
        contract = {'targets': targets, 'actual_links': {key: {name: value[name] for name in ('link', 'executable')} for key, value in actual.items()}, 'predecessor': prior_binding, 'producer': producer, 'scope': 'Fresh read-only actual ten canonical map/link/driver/member/object/source provenance; not body/native/behavior revalidation.'}
        proofs = []
        for key, value in actual.items():
            proof = lp.prove_link(ROOT, BUILD, ROOT / key, value['driver'], rows, contract, run, set(), allowed)
            for member in proof['canonical_facade_member_provenance']:
                obj = Path(member['canonical_object']['path'])
                dep = Path(str(obj) + '.d')
                member['depfile'] = binding(dep)
                member['compiler_dependency_hashes'] = closure(dep, Path(member['actual_compile_entry']['directory']), obj)
            proofs.append(proof)
        # All original inputs are cached once then independently checked once.
        snapshot = lp.verify_snapshot()
        verification = output / 'CURRENT-LINKMAP-CONTRACT-VERIFICATION.json'
        save(verification, {'predecessor': prior_binding, 'root_release': release_binding, 'producer': producer, 'strict_verifiers': verifier_bindings, 'compile_table': table_binding, 'targets': actual, 'strict_proofs': proofs, 'commands': commands, 'hash_snapshot': snapshot, 'semantic_or_test_execution': False, 'build_or_link_execution': False})
        contract['verification'] = {'path': str(verification.relative_to(ROOT)), 'sha256': hashlib.sha256(verification.read_bytes()).hexdigest()}
        save(output / 'CURRENT-LINKMAP-CONTRACT.json', contract)
        save(output / 'MAP-DELTA.json', delta)
        save(output / 'COMPLETED.json', {'returncode': 0, 'producer': producer, 'targets': 10, 'changed_maps': sum(item['map_changed'] for item in delta), 'unchanged_maps': sum(not item['map_changed'] for item in delta), 'native_or_test_runs': 0, 'builds_or_links': 0, 'hash_snapshot': snapshot, 'finished_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()})
    except BaseException as error:
        save(output / 'FAILED.json', {'error': repr(error), 'commands': commands, 'completed_target_captures': list(actual), 'no_retry_of_unchanged_successes': True})
        raise
    print('Exact ten current map/member/source proofs captured; no build/link/native/test executed')


if __name__ == '__main__':
    main()
