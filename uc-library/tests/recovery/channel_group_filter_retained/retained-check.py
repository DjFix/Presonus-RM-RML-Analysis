"""Replay original/native and incumbent/portable observations for an exact research packet."""
import argparse
import json
from pathlib import Path
import subprocess

from native import observe, sha

TEST = Path('uc-library/tests/recovery/sqlite_channel_group_filter_existing_c1ei')
ISSUED = Path('temp/recovery-work/sqlite-issued/packet')
OUT = Path('temp/recovery-work/channel-filter-review')
FORMATTER = 'uc-library/.venv/bin/clang-format'
SOURCE = Path('uc-library/src/Presonus/ChannelGroupFilter.cpp')
HEADER = Path('uc-library/include/presonus/ChannelGroupFilter.hpp')
CORE = Path('third_party/ccl-framework/core/public/corevector.h')
SYMBOLS = ('_ZN8Presonus18ChannelGroupFilterC1Ei',
           '_ZN8Presonus18ChannelGroupFilterC2Ei',
           '_ZN8Presonus18ChannelGroupFilter10setVisibleEib')
PACKETS = {
    'c1ei': '5d1500038677b36cabb4563d86ab7d0a390f32b46e3a4e7784b7c1f8d64f41b3',
    'c2ei': '166c9b073ecacf076db02f5bb02e7b02066a9e0d978804516641ce3533df2d72',
    'setvisible': '9b63d061fc12b04d60b9d51bae72dd0fd963aa146d4f0c5dc3832daf8f3f22e1',
}


def run(argv):
    print(json.dumps(list(map(str, argv))), flush=True)
    subprocess.run(argv, check=True)


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n')


def write_fixture(path, observations):
    parts = []
    for observation in observations:
        metadata = {field: value for field, value in observation.items() if field != 'cases'}
        head = json.dumps(metadata, indent=2).removesuffix('\n}')
        cases = ',\n'.join('    ' + json.dumps(case) for case in observation['cases'])
        parts.append(head + ',\n  "cases": [\n' + cases + '\n  ]\n}')
    path.write_text('[\n' + ',\n'.join(parts) + '\n]\n')


def host_symbols(path):
    argv = ['nm', '--defined-only', str(path)]
    output = subprocess.check_output(argv, text=True)
    rows = {symbol: [line for line in output.splitlines() if line.endswith(' ' + symbol)]
            for symbol in SYMBOLS}
    assert all(len(matches) == 1 for matches in rows.values())
    addresses = [rows[symbol][0].split()[0] for symbol in SYMBOLS]
    return {'argv': argv, 'matches': rows, 'ctor_alias': addresses[0] == addresses[1]}


def host_replay(exe, mode, cases):
    text = ''.join(' '.join(map(str, case['input'])) + '\n' for case in cases)
    return subprocess.check_output([exe, mode], text=True, input=text).splitlines()


def verify_host(exe, mode, observations):
    indexed_cases = [(row['original'], case)
                     for row in observations for case in row['cases']]
    cases = [case for _, case in indexed_cases]
    lines = host_replay(exe, mode, cases)
    mismatches = []
    exclusions = []
    assert len(cases) == len(lines)
    for (original, case), actual in zip(indexed_cases, lines):
        if mode == 'setvisible':
            assert list(map(int, actual.split())) == case['result'], (case, actual)
            continue
        count, fail = case['input']
        difference = {'original_elf_sha256': original['elf'], 'original_role': original['role'],
                      'original_mangled': original['mangled'], 'host_entry': mode,
                      'input': case['input'], 'host': actual, 'native': case['result']}
        if count < 0:
            assert actual == 'length_error 0 1'
            assert case['result'] == [-1, 0, 0]
            exclusions.append(difference)
        elif fail and count > 0:
            assert actual == 'bad_alloc 1 1'
            assert case['result'] == [0, 0, 0]
            mismatches.append(difference)
        else:
            status, attempts, *values = actual.split()
            assert status == 'ok' and int(attempts) == int(count > 0)
            assert list(map(int, values)) == [*case['result'], 1], (case, actual)
    return {'executable_sha256': sha(exe), 'mode': mode, 'cases': len(cases),
            'matching_cases': len(cases) - len(mismatches) - len(exclusions),
            'controlled_allocator_refusal_differences': mismatches,
            'negative_count_differences_outside_source_port_domain': exclusions}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('packet', choices=PACKETS)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, default=Path('.'))
    parser.add_argument('--capture', action='store_true')
    args = parser.parse_args()
    key = args.packet
    task = f'sqlite_channel_group_filter_existing_{key}'
    context_path = ISSUED / task / 'CONTEXT.json'
    assert sha(context_path) == PACKETS[key]
    context = json.loads(context_path.read_text())
    bindings = context['task']['sources']
    for path, expected in bindings.items():
        assert sha(path) == expected
    review = context['task']['review']
    intake_checks = []
    for item in [review['equivalence'], *review['evidence']]:
        path = args.inputs / item['path']
        assert sha(path) == item['sha256']
        intake_checks.append(item)
    out = OUT / task
    out.mkdir(parents=True, exist_ok=True)
    sdk = args.build / 'upstream-core/sdk'
    include = sdk / 'include/presonus-core-5'
    assert sha(include / 'core/public/corevector.h') == sha(CORE)
    libs = [sdk / 'lib' / name for name in ('libcorelib.a', 'libpresonus_core_allocator.a', 'libpresonus_zlib.a')]
    fmt_argv = [FORMATTER, '--style=file', '--fallback-style=LLVM', '--dry-run', '--Werror',
                SOURCE, HEADER, TEST / 'Replay.cpp']
    run(fmt_argv)
    cxx = ['c++', '-std=c++17', '-O3', '-DNDEBUG=1', '-Ulinux', '-Iuc-library/include',
           '-isystem', include]
    driver = TEST / 'Replay.cpp'
    obj = out / 'ChannelGroupFilter.o'
    run([*cxx, '-c', SOURCE, '-o', obj])
    provider = out / 'provider'
    run([*cxx, '-fcheck-new', driver, obj, *libs, '-o', provider])
    observations = observe(context, str(provider))
    fixture = Path('uc-library/tests/recovery') / task / 'fixtures.json'
    if args.capture:
        write_fixture(fixture, observations)
    assert json.loads(fixture.read_text()) == observations

    portable = {}
    for mode in ('setvisible',) if key == 'setvisible' else ('complete', 'base'):
        portable.setdefault('rebuilt', {})[mode] = verify_host(provider, mode, observations)
    symbol_audit = {'rebuilt': {'object_sha256': sha(obj), **host_symbols(obj)}}
    for role, prefix in (('client', 'cs18'), ('server', 'rm')):
        archive = args.build / f'libpresonus_{prefix}_components.a'
        exe = out / prefix
        member = out / f'{prefix}-ChannelGroupFilter.o'
        ar_argv = ['ar', 'p', archive, 'ChannelGroupFilter.cpp.o']
        with member.open('wb') as stream:
            subprocess.run(ar_argv, stdout=stream, check=True)
        symbol_audit[role] = {'archive': str(archive), 'extract_argv': list(map(str, ar_argv)),
                              'member_sha256': sha(member), **host_symbols(member)}
        run([*cxx, '-fcheck-new', driver, archive, *libs, '-o', exe])
        for mode in ('setvisible',) if key == 'setvisible' else ('complete', 'base'):
            portable.setdefault(role, {})[mode] = verify_host(exe, mode, observations)
    report = {
        'task_id': task, 'type': 'review_existing_result', 'new_reconstruction_credit': 0,
        'context_sha256': sha(context_path), 'reviewed_intake': intake_checks,
        'provider_sources': bindings, 'allocator_fixture': 'GCC -fcheck-new only at the direct pinned CCL resize bridge. Native allocation refusal is a controlled provider input. Canonical host construction uses throwing new[].',
        'fixture_sha256': sha(fixture), 'fixture': str(fixture),
        'original_identities': context['task']['originals'],
        'constructor_domain_conclusion': None if key == 'setvisible' else (
            'Matches cover the tested nonnegative counts when allocation succeeds or is unnecessary. '
            'A negative count changes the original total to -1 but raises length_error in the incumbent. '
            'This review establishes neither call-site admissibility nor impossibility of negative counts. '
            'With provider refusal the original returns an empty vector while the host throwing allocator '
            'propagates bad_alloc. No full behavior match is claimed.'),
        'native_case_counts': {row['original']['role']: len(row['cases']) for row in observations},
        'symbols': symbol_audit, 'portable': portable, 'validation_domain': review['domain'],
        'formatter_version': subprocess.check_output([FORMATTER, '--version'], text=True).strip(),
        'format_argv': list(map(str, fmt_argv)), 'driver_sha256': sha(driver),
        'ccl_commit': 'e8cbdea4a4a20e15111f5a690798a259c0374b31',
        'compiler_version': subprocess.check_output(['c++', '--version'], text=True).splitlines()[0],
        'producer_hashes': {str(TEST / f): sha(TEST / f) for f in ('check.py', 'native.py')},
        'provider_archives': {str(lib): sha(lib) for lib in libs},
        'limitations': [*review['limitations'],
                        'Native ARM code, pinned CCL resize bridge, artificial memory and guarded typed bool tests. Native provider instructions, ARM ABI interoperability, exceptional unwinding and hardware are outside scope.'],
        'implementation_handoff': None,
    }
    write(Path('uc-library/candidates') / task / 'REVIEW.json', report)
    print(f'{task}: replay and archive inspection passed')


if __name__ == '__main__':
    main()
