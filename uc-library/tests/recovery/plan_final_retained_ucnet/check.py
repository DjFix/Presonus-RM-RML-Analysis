"""Replay only: direct canonical UCNet C1/C2 entries against original ARM observations."""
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
assert fixture['elf_sha256'] == '9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
assert {entry['variant'] for entry in fixture['ranges']} == {'C1', 'C2'}
assert len(fixture['cases']) == 36
for index, case in enumerate(fixture['cases']):
    assert case['variant'] in ('C1', 'C2')
    result = subprocess.run([args.executable, case['variant'], str(case['warm']),
                             str(case['failure']), '0'], capture_output=True,
                            text=True, check=True, timeout=120)
    actual = list(map(int, result.stdout.strip().split()))
    assert actual == case['source_observations'], (index, actual, case['source_observations'])
print('36 independent native/provider cases matched direct canonical C1/C2 entries')
