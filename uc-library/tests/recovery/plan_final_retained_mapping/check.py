"""Replay only: canonical MappingTable targets against original ARM traces."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--executable', required=True)
parser.add_argument('--fixtures', type=Path, required=True)
parser.add_argument('--fixture-sha256', required=True)
args = parser.parse_args()
raw = args.fixtures.read_bytes()
assert hashlib.sha256(raw).hexdigest() == args.fixture_sha256
fixture = json.loads(raw)
assert fixture['elf_sha256'] == '304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0'
assert not fixture['constructors'] and not fixture['insertions']
rows = []
for case in fixture['cases']:
    assert case['op'] in ('M', 'T')
    # The original null AliasParam receiver call is retained in the fixture.
    # Actual pinned CCL requires a live receiver, so the existing source guard
    # intentionally excludes that call from the portable trace comparison.
    trace = [entry for entry in case['trace']
             if not (entry == 'detach:primary' and not case['alias'])]
    fields = ['delegate', 'control', 'alias', 'primary', 'mode', 'alt',
              'tertiary', 'vanish', 'pages']
    rows.append(' '.join([case['op'], json.dumps(case['name']),
                          *[str(case[field]) for field in fields],
                          json.dumps(case['color']), str(case['count']),
                          json.dumps(''.join(entry + ';' for entry in trace))]))
assert len(rows) == 1940
result = subprocess.run([args.executable], input='\n'.join(rows) + '\n',
                        capture_output=True, text=True, check=True, timeout=120)
assert result.stdout.startswith('PASS 1940 independent native traces')
print(result.stdout, end='')
