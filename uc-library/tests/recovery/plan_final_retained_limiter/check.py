"""Replay only: one exact native Limiter variant against a canonical role executable."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--executable', required=True)
parser.add_argument('--fixtures', type=Path, required=True)
parser.add_argument('--fixture-sha256', required=True)
parser.add_argument('--mode', choices=['c1', 'c2', 'd1'], required=True)
args = parser.parse_args()
raw = args.fixtures.read_bytes()
assert hashlib.sha256(raw).hexdigest() == args.fixture_sha256
fixture = json.loads(raw)
original = fixture['original']
assert original['elf'] == '9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
expected_symbol = ('_ZN8Presonus5Mixer16LimiterComponent' +
                   {'c1': 'C1EPKcPN4Core16IPropertyHandlerEii',
                    'c2': 'C2EPKcPN4Core16IPropertyHandlerEii', 'd1': 'D1Ev'}[args.mode])
assert original['mangled'] == expected_symbol
lines = ''.join(f"{case['ids'][0]} {case['ids'][1]}\n" for case in fixture['cases'])
result = subprocess.run([args.executable, args.mode], input=lines,
                        capture_output=True, text=True, check=True, timeout=120)
cases = result.stdout.split('end\n')
assert cases[-1] == '' and len(cases) == len(fixture['cases']) + 1
for actual, expected in zip(cases, fixture['cases']):
    records, events, state = [], [], None
    for line in actual.splitlines():
        operation, *values = shlex.split(line)
        if operation == 'record':
            kind, tag, name, *fields = values
            records.append(dict(type=int(kind), tag=int(tag), name=name,
                                words=list(map(int, fields[:5])), flags=int(fields[5]),
                                strings=[None if value == '~' else value for value in fields[6:]]))
        elif operation == 'state':
            state = list(map(int, values))
        else:
            events.append([operation, *map(int, values)])
    assert state is not None and state[0] == expected['readout_count']
    if args.mode == 'd1':
        assert events == expected['events'] and not records
    else:
        assert records == fixture['table']['records']
        assert events[:5] == expected['events']
        # Actual CCL may keep existing +0 while native writes numerically equal
        # -0. This is the preserved explicit portable-provider normalization.
        assert [word & 0x7fffffff for word in state[1:]] == [
            word & 0x7fffffff for word in expected['parameter_value_bits']]
        assert events[5:] == [['handler_release'], ['controller_delete'], ['core_cleanup', 3]]
assert len(fixture['cases']) == 3
print(f'{expected_symbol}: 3 independent original ARM/current CCL-port cases passed')
