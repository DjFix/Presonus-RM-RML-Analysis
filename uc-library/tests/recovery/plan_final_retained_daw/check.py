"""Replay only: supplied canonical executables versus sealed original ARM fixtures.
No compilation, native execution, source mutation, registry access or old work lookup.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--executable', required=True)
parser.add_argument('--fixtures', type=Path, required=True)
parser.add_argument('--fixture-sha256', required=True)
parser.add_argument('--mode', choices=['formatting', 'lifecycle', 'dispatch'], required=True)
args = parser.parse_args()
raw = args.fixtures.read_bytes()
assert hashlib.sha256(raw).hexdigest() == args.fixture_sha256
fixture = json.loads(raw)
assert fixture['elf_sha256'] == '304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0'
assert len(fixture['ranges']) == 8

if args.mode == 'formatting':
    cases = [case for case in fixture['cases'] if case['kind'] in ('time', 'format')]
    lines = []
    for case in cases:
        value = case['input']
        if case['kind'] == 'format':
            row = ['format', value['format'], value['count'], int(value['negative']), *value['values']]
        else:
            row = ['time', repr(value['seconds']), int(value['musical']), int(value['millis']),
                   len(value['tempo']), len(value['signature']),
                   *[item for record in value['tempo'] for item in record],
                   *[item for record in value['signature'] for item in record]]
        lines.append(' '.join(map(str, row)))
    result = subprocess.run([args.executable], input='\n'.join(lines) + '\n',
                            capture_output=True, text=True, check=True, timeout=120)
    observed = result.stdout.splitlines()
    assert len(observed) == len(cases) == 376
    for index, (actual, native) in enumerate(zip(observed, cases)):
        assert actual == native['text'], (index, actual, native['text'])
    print('376 original ARM formatting observations match canonical C++/CCL')
elif args.mode == 'lifecycle':
    lifecycle = [case for case in fixture['cases'] if case['kind'] not in ('time', 'format')]
    assert len(lifecycle) == 31
    # Original data and host RAII tests are distinct observations. Do not equate
    # seven host allocation positions with three native throwing boundaries.
    result = subprocess.run([args.executable, 'lifecycle'], capture_output=True,
                            text=True, check=True, timeout=120)
    assert re.fullmatch(r'actual factory/delete; [1-9][0-9]* independently injected host allocation failure positions; no live allocations\n', result.stdout)
    print(result.stdout, end='')
    print('31 sealed original lifecycle/factory observations retained; host RAII scope is explicit')
else:
    destructors = [case for case in fixture['cases'] if case['kind'] == 'destructor']
    assert len(destructors) == 3
    assert all(int.from_bytes(bytes.fromhex(case['state'])[:4], 'little') == 1691928
               for case in destructors)
    subprocess.run([args.executable], check=True, timeout=120)
    print('Existing required-reference dispatch state/reset contract passed; native base identity retained')
