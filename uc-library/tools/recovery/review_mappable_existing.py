"""Replay and seal existing MappableMixer bodies; never mutate admission."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
LIB = ROOT / 'uc-library'
TASKS = ['sqlite_mappable_' + suffix + '_sol61'
         for suffix in ('c1', 'c2', 'd1', 'd2', 'object_change')]
LIMITS = [
    'Portable source port only; original complete inheritance/layout/ARM ABI and hardware are not established.',
    'Native Core vector calls are captured provider boundaries; the host uses pinned official CCL, not recovered Core bodies.',
    'Borrowed live nonnull observers; stable backing within each phase; final first-phase replacement retains prior backing. Exceptions, destructive reentry and concurrency excluded.',
    'Only C1/C2 and nondeleting D1/D2 lifecycle variants. No D0 or heap-object deallocation claim. Every original range independently executed.',
    'MappableMixerAccess is an independent test/integration API, not a recovered original registration method.',
]
DOMAIN = ('Both original ELF roles with verified hash/range. Lifecycle empty/nonempty borrowed roster, '
          'zero known pointer fields, real CCL vector delta5, actual vector backing release, no observer deletion. '
          'Sender messages 0,7,13,255,-1; empty/single/repeated rosters; ordered callbacks and final-first-phase '
          'replacement with second-phase reload. Original application ARM instructions supply independent observations.')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--integration', type=Path, required=True,
                        help='Completed validate_linux_integration evidence directory')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    build, integration, out = (p.resolve() for p in (args.build, args.integration, args.out))
    assert build.is_relative_to(ROOT / 'temp') and out.is_relative_to(LIB / 'validation')
    completed = json.loads((integration / 'COMPLETED.json').read_text())
    assert completed['passed'] and completed['platform'] == 'linux'
    current = json.loads((LIB / 'validation/integration.json').read_text())
    assert current['ctest_passed'] and current['test_suites'] == completed['test_suites']
    for path, digest in current['files'].items():
        assert sha(LIB / path) == digest, path
    out.mkdir(parents=True, exist_ok=False)
    bindings = {}

    def bind(path):
        path = path.resolve()
        assert path.is_relative_to(ROOT), path
        bindings[path] = sha(path)

    def run(label, argv):
        result = subprocess.run(list(map(str, argv)), cwd=ROOT, text=True, capture_output=True)
        (out / (label + '.log')).write_text(result.stdout + result.stderr)
        assert result.returncode == 0, label
        return result.stdout

    bind(Path(__file__))
    sources = [LIB / 'src/Presonus/MappableMixer.cpp', LIB / 'include/presonus/MappableMixer.hpp']
    objects = [build / 'CMakeFiles/presonus_common_objects.dir/src/Presonus/MappableMixer.cpp.o']
    # The current default callbacks were relocated out of SLMixerHandler.cpp.
    # Keep the actual linked provider in the closure, not the historical path.
    sources.append(LIB / 'src/Presonus/IMixerComponentObserver.cpp')
    table_path = build / 'compile_commands.json'
    bind(table_path)
    compile_rows = json.loads(table_path.read_text())
    provider_row, = [r for r in compile_rows if Path(r['file']).resolve() == sources[-1]]
    objects.append(Path(provider_row['directory']) / provider_row['output'])
    originals = {}
    for task in TASKS:
        folder = LIB / 'tests/recovery' / task
        for path in folder.glob('*'):
            if path.is_file():
                bind(path)
        sources.append(folder / 'Replay.cpp')
        obj = build / 'CMakeFiles' / (task + 'Replay.dir') / 'tests/recovery' / task / 'Replay.cpp.o'
        objects.append(obj)
        bind(build / (task + 'Replay'))
        packet = ROOT / 'temp/recovery-work/sqlite-issued/packet-sol61' / task / 'CONTEXT.json'
        bind(packet)
        originals[task] = [row['original'] for row in json.loads(packet.read_text())['originals']]
        assert len(originals[task]) == 2
    for obj in objects:
        bind(obj)
        dep = Path(str(obj) + '.d')
        bind(dep)
        for name in shlex.split(dep.read_text().replace('\\\n', ' ').split(':', 1)[1]):
            path = Path(name)
            path = path if path.is_absolute() else build / path
            path = path.resolve()
            if path.is_relative_to(LIB) or path.is_relative_to(ROOT / 'third_party/ccl-framework/core'):
                bind(path)
            sdk = build / 'upstream-core/sdk/include/presonus-core-5'
            if path.is_relative_to(sdk):
                bind(path)
                original = ROOT / 'third_party/ccl-framework' / path.relative_to(sdk)
                assert original.is_file() and sha(original) == sha(path), ('Unmapped or changed SDK header', path)
                bind(original)
    compile_entries = []
    for obj in objects:
        row, = [r for r in compile_rows if (Path(r['directory']) / r['output']).resolve() == obj.resolve()]
        compile_entries.append(row)
    for path in sources:
        bind(path)
    pin = run('core-pin', ['git', '-C', ROOT / 'third_party/ccl-framework', 'rev-parse', 'HEAD']).strip()
    assert pin == 'e8cbdea4a4a20e15111f5a690798a259c0374b31'
    formatter = LIB / '.venv/bin/clang-format'
    version = run('formatter-version', [formatter, '--version']).strip()
    run('format', [formatter, '--style=file', '--fallback-style=LLVM', '--dry-run', '--Werror', *sources])
    log = run('replay', [LIB / '.venv/bin/ctest', '--test-dir', build, '--output-on-failure',
                         '-V', '-R', '^sqlite_mappable_(object_change|c1|c2|d1|d2)_sol61$'])
    assert re.search(r'100% tests passed(?:, 0 tests failed)? out of 5\b', log), 'Expected five passing replays'
    symbols = run('symbols', ['nm', '--defined-only', objects[0]])
    names = {line.split()[-1] for line in symbols.splitlines() if line.split()}
    functions = []
    for task, rows in originals.items():
        for original in rows:
            assert original['mangled'] in names
            functions.append(dict(original_elf_sha256=original['elf'], mangled=original['mangled'],
                                  original_address=original['address'], original_size=original['size'],
                                  role=original['role'], task=task))
    for path, digest in bindings.items():
        assert sha(path) == digest, 'Input changed during replay: ' + str(path)
    library_sources = {str(p.relative_to(LIB)): h for p, h in bindings.items() if p.is_relative_to(LIB)}
    provider_sources = {str(p.relative_to(ROOT)): h for p, h in bindings.items()
                        if p.is_relative_to(ROOT / 'third_party/ccl-framework/core')}
    assert 'third_party/ccl-framework/core/public/corevector.h' in provider_sources
    proof = dict(cpp_differential_passed=True, compiled_mangled_names_matched=True,
                 portable_ready=True, functions=functions, domain=DOMAIN, limitations=LIMITS,
                 source_pin=pin, formatter_version=version, sources=library_sources,
                 repository_sources=provider_sources,
                 actual_compile_entries=compile_entries,
                 readiness_scope='Lifecycle candidates only; sender declaration remains pending.',
                 evidence_bindings={str(p.relative_to(ROOT)): h for p, h in bindings.items()},
                 integration={'path': str((integration / 'COMPLETED.json').relative_to(ROOT)),
                              'sha256': sha(integration / 'COMPLETED.json')},
                 log_bindings={p.name: sha(p) for p in out.glob('*.log')})
    proof_path = out / 'proof.json'
    proof_path.write_text(json.dumps(proof, indent=2) + '\n')
    ready, pending = [], []
    for function in functions:
        entry = dict(function, sources=library_sources, repository_sources=provider_sources,
                     domain=DOMAIN, validation=str(proof_path.relative_to(LIB)),
                     validation_sha256=sha(proof_path), declaration_uncertainties=LIMITS)
        if 'object_change' in function['task']:
            entry.update(portable_ready=False, cpp_compiled=True, mangling_namespace_checked=True,
                         declaration_uncertainties=LIMITS + ['Original ordinary return declaration unresolved; portable void is not established by mangling or unused machine result.'])
            pending.append(entry)
        else:
            entry.update(portable_ready=True)
            ready.append(entry)
    for name, rows in [('ready.fragment.json', ready), ('pending.fragment.json', pending)]:
        (out / name).write_text(json.dumps({'functions': rows}, indent=2) + '\n')
    print(json.dumps({'ready_candidates': len(ready), 'pending_candidates': len(pending), 'admitted': False}))


if __name__ == '__main__':
    main()
