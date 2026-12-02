import argparse
import json
from pathlib import Path
import subprocess
p = argparse.ArgumentParser()
p.add_argument('--exe', type=Path, required=True)
p.add_argument('--fixture', type=Path, required=True)
a = p.parse_args()
cases = json.loads(a.fixture.read_text())['cases']
r = subprocess.run([str(a.exe)], input='\n'.join(c['command'] for c in cases)+'\n', text=True, capture_output=True, check=True)
lines = r.stdout.splitlines()
assert len(lines) == len(cases), (len(lines), len(cases), r.stderr)
for case, line in zip(cases, lines):
    observed = list(map(int, line.split()))
    assert observed == case['expected'], (case['command'], case['target'], observed, case['expected'])
print(len(cases), 'canonical C++ observations match original-instruction fixture')
