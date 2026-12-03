"""Replay sealed independent ARM ParamLink observations through actual executable."""
import argparse
import json
import subprocess
from pathlib import Path
p = argparse.ArgumentParser()
p.add_argument('--exe', required=True)
p.add_argument('--fixtures', type=Path, required=True)
a = p.parse_args()
fixture = json.loads(a.fixtures.read_text())
assert len(fixture['cases']) == 72
subprocess.run([a.exe], check=True)
for case in fixture['cases']:
    present, target_mode, event, reason = case['input']
    primary = 0x400400 if present else 0
    target = 0 if target_mode == 0 else (primary if target_mode == 2 else 0x400500)
    argument = [primary or 0x400600, target or 0x400600, 0x400600][event]
    # Declared source-port adaptation: target destruction clears borrowed target.
    expected = case['final_bits'] + [int(bool(target) and not(reason == 5 and argument == target))]
    completed = subprocess.run([a.exe, *map(str, case['input'])], check=True, text=True, capture_output=True)
    assert list(map(int, completed.stdout.split())) == expected, case
