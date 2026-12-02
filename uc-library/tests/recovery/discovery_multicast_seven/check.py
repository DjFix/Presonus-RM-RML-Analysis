"""Compile and replay the bounded discovery/multicast source port, offline."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import datetime
import os
import time

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'uc-library/CMakeLists.txt').is_file())
HERE = Path(__file__).resolve().parent
WORK = ROOT / 'temp/recovery-work/discovery-multicast-current'
SOURCES = [
    'uc-library/src/Presonus/UC/UDPDiscoveryProtocol.cpp',
    'uc-library/src/Presonus/UC/UDPDiscoveryLifecycle.cpp',
    'uc-library/src/Presonus/UC/UDPDiscoveryServices.cpp',
    'uc-library/src/Presonus/UC/MulticastConnectionLifecycle.cpp',
    'uc-library/src/Presonus/UC/MulticastDatagramProvider.cpp',
    'uc-library/src/Presonus/UC/MulticastConnectionProcess.cpp',
    'uc-library/src/Presonus/UC/MulticastSocketServices.cpp',
    str((HERE / 'Replay.cpp').relative_to(ROOT)),
]
FORMAT = [
    'uc-library/include/presonus/uc/udp_discovery.hpp',
    'uc-library/include/presonus/uc/multicast_connection.hpp',
    'uc-library/include/presonus/uc/MulticastDatagramProvider.hpp',
    *[source for source in SOURCES if not source.endswith(
        ('UDPDiscoveryServices.cpp', 'MulticastSocketServices.cpp'))],
]
FLAGS = ['g++', '-std=c++17', '-O2', '-Wno-multichar', '-Iuc-library/include',
         '-Ithird_party/ccl-framework', '-ffunction-sections', '-fdata-sections']
WRAPS = ('socket', 'close', 'setsockopt', 'getsockopt', 'bind', 'getsockname',
         'fcntl', 'sendto', 'recvfrom', 'select', 'clock_gettime', 'getifaddrs',
         'gethostname', 'pthread_create', '_ZN8Presonus2UC9EventItemD2Ev',
         '_ZdlPv', '_ZdlPvm', '_ZdaPv')
OBJECTS = [WORK / (Path(source).stem + '.o') for source in SOURCES]
EXE = WORK / 'Replay'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def invoke(argv):
    argv = list(map(str, argv))
    temporary = WORK / 'compiler-temp'
    temporary.mkdir(parents=True, exist_ok=True)
    started_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    started = time.monotonic()
    result = subprocess.run(argv, cwd=ROOT, text=True, capture_output=True,
                            env={**os.environ, 'TMPDIR': str(temporary)})
    log = WORK / ('invoke-%04d.json' % len(list(WORK.glob('invoke-*.json'))))
    log.write_text(json.dumps(dict(argv=argv, returncode=result.returncode, stdout=result.stdout, stderr=result.stderr), indent=2)+'\n')
    print(json.dumps(dict(argv=argv, returncode=result.returncode,
                          started_utc=started_utc,
                          ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                          seconds=time.monotonic()-started, TMPDIR=str(temporary),
                          stdout=result.stdout, stderr=result.stderr)), flush=True)
    result.check_returncode()
    return result.stdout


def compile_replay(compile_objects=True):
    import shlex
    build = ROOT / 'temp/core-upstream/root-integration-01'
    flags = ['g++', '-std=c++17', '-O2', '-Wno-multichar', '-Ulinux', '-pthread',
             '-Iuc-library/include', '-isystem',
             str(build / 'upstream-core/sdk/include/presonus-core-5'),
             '-ffunction-sections', '-fdata-sections']
    if compile_objects:
        for source, obj in zip(SOURCES, OBJECTS):
            invoke([*flags, '-MMD', '-c', source, '-o', obj])
    words = shlex.split((build / 'CMakeFiles/graph_trial08_mixerbase_finalfive_tests.dir/link.txt').read_text())
    links = words[words.index('-lstdc++'):]
    links = [str(build / x) if not x.startswith('-') and not Path(x).is_absolute() else x for x in links]
    custody = [{'path': x, 'sha256': digest(x)} for x in links if Path(x).is_file()]
    (WORK / 'CURRENT-ARCHIVE-CUSTODY.json').write_text(json.dumps(custody, indent=2)+'\n')
    invoke(['g++', '-Wl,--gc-sections', *OBJECTS, *links, '-pthread',
            *['-Wl,--wrap=' + name for name in WRAPS], '-o', EXE])
    for row in custody:
        assert digest(row['path']) == row['sha256']


def packet_for(native, task):
    packet = native.PACKETS / task / 'CONTEXT.json'
    return json.loads(packet.read_text())


def expected_discovery(case):
    observed = case['observed']
    events = ';'.join(','.join(map(str, [event['type'], event['routeA'],
                     event['routeB'], event.get('destinationPort', -1), event.get('display', '')]))
                     for event in observed['events'])
    fields = [observed['count'], ','.join(observed['callbacks']), events]
    if observed['count']:
        fields.extend([','.join(map(str, observed['flags'])), observed['identifier'],
                       observed['version'], observed['last_seen'], observed['missed'],
                       observed['display']])
    else:
        fields.append('deleted')
    fields.append(observed['counter'])
    return '|'.join(map(str, fields)) + '\n'


def replay_targets(native, fixture, task, exe):
    native_cases = portable_cases = 0
    groups = ('addServer', 'lifecycles', 'discovery', 'process')
    for group in groups:
        selected = [target for target in fixture[group]
                    if task == 'all' or target.get('task_id', native.TASK) == task]
        if not selected:
            continue
        if group == 'addServer':
            fresh = native.run()
        elif group == 'lifecycles':
            fresh = native.run_lifecycles(None if task == 'all' else task)
        elif group == 'discovery':
            fresh = native.run_discovery_controls(None if task == 'all' else task)
        else:
            fresh = native.run_process_controls()
        assert fresh == selected, ('native fixture mismatch', group, task)
        for target in selected:
            for case in target['cases']:
                native_cases += 1
                if group == 'addServer':
                    observed = case['observed']
                    expected = '|'.join(map(str, [observed['flags'],
                        observed['descriptor_identifier'], observed['descriptor_host'],
                        *observed['strings'][:4], observed['strings'][4],
                        observed['host'], *observed['ports'], observed['identifier'],
                        observed['version']])) + '\n'
                    actual = invoke([exe, case['input_host'], int(case['uid_present'])])
                    assert actual == expected
                elif group == 'lifecycles':
                    variant = target['original']['mangled'][-4:-2]
                    if 'initialized' in case:
                        assert case['initialized'] == dict(
                            group=[239, 32, 4, 2], group_port=0,
                            broadcast=[255] * 4, broadcast_port=47809,
                            reset=1, pending=0, receiver_count=0,
                            unicast_count=0, multicast_count=0)
                    mode = variant if case['populated'] else 'empty' + variant
                    actual = invoke([exe, 'lifecycle', mode])
                    expected_trace = ('RQ' if case['populated'] else '')
                    if variant in ('C1', 'C2', 'D0'):
                        expected_trace += 'D'
                    assert actual.endswith('teardown=' + expected_trace + '\n')
                    assert case['actual_target_allocation_unmapped'] == (variant == 'D0')
                elif group == 'discovery':
                    mangled = target['original']['mangled']
                    method = ('register' if '14registerServer' in mangled else
                              'multicast' if 'onMulticastEvent' in mangled else 'discovery')
                    actual = invoke([exe, 'control', method, case['scenario']])
                    assert actual == expected_discovery(case)
                else:
                    observed = case['observed']
                    expected = '@PROCESS|' + '|'.join(map(str, [observed[key] for key in
                        ('reset', 'remaining', 'deleted', 'read_calls', 'send_attempts',
                         'joins', 'closes', 'binds', 'pending')])) + '\n'
                    actual = invoke([exe, 'process', case['scenario']])
                    assert actual[actual.index('@PROCESS|'):] == expected
                portable_cases += 1
    assert native_cases and native_cases == portable_cases
    # Additional source-port protocol checks have no original reconstruction credit.
    invoke([exe, 'adapters'])
    invoke([exe, 'default-queue-process'])
    invoke([exe, 'borrowed-query'])  # corrected tagged actual-owned-queue provider; zero original credit
    print(json.dumps(dict(task_id=task, native_cases=native_cases,
                          portable_cases=portable_cases, source_adapter_probe=True,
                          adapter_original_credit=0, passed=True)))


def main():
    global WORK, OBJECTS, EXE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('format', 'compile', 'link', 'symbols', 'replay', 'adapters'))
    parser.add_argument('--task', default='all')
    parser.add_argument('--exe', type=Path)
    parser.add_argument('--work-dir', type=Path, required=True)
    parser.add_argument('--fixtures', type=Path, default=HERE / 'fixtures.json')
    parser.add_argument('--fixture-sha256')
    parser.add_argument('--packet-root', type=Path)
    args = parser.parse_args()
    WORK = args.work_dir.resolve()
    WORK.mkdir(parents=True, exist_ok=True)
    OBJECTS = [WORK / (Path(source).stem + ".o") for source in SOURCES]
    EXE = WORK / "Replay"
    if args.exe is None:
        args.exe = EXE
    if args.mode == 'format':
        invoke(['uc-library/.venv/bin/clang-format', '--version'])
        invoke(['uc-library/.venv/bin/clang-format', '--style=file',
                '--fallback-style=LLVM', '--dry-run', '--Werror', *FORMAT])
        return
    if args.mode in ('compile', 'link'):
        compile_replay(args.mode == 'compile')
        return
    if args.mode == 'adapters':
        invoke([args.exe, 'adapters'])
        return
    import native
    if args.packet_root:
        native.PACKETS = args.packet_root.resolve()
    fixture = json.loads(args.fixtures.read_text())
    assert args.fixture_sha256 and digest(args.fixtures) == args.fixture_sha256
    if args.mode == 'symbols':
        names = [line.split()[-1] for line in invoke(
            ['nm', '--defined-only', *OBJECTS]).splitlines() if line.split()]
        tasks = fixture['packet_hashes'] if args.task == 'all' else [args.task]
        for task in tasks:
            packet = native.PACKETS / task / 'CONTEXT.json'
            assert digest(packet) == fixture['packet_hashes'][task]
            for record in packet_for(native, task)['originals']:
                assert names.count(record['original']['mangled']) == 1
        return
    tasks = fixture['packet_hashes'] if args.task == 'all' else [args.task]
    for task in tasks:
        assert digest(native.PACKETS / task / 'CONTEXT.json') == fixture['packet_hashes'][task]
    replay_targets(native, fixture, args.task, args.exe.resolve())


if __name__ == '__main__':
    main()
