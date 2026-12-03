"""Finite canonical DAW exact-entry replay and actual compiled transfer attribution.
No native execution, compilation, old work lookup, source/SQL mutation or new target.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--executable', required=True)
parser.add_argument('--object', required=True)
parser.add_argument('--fixtures', type=Path, required=True)
parser.add_argument('--fixture-sha256', required=True)
args = parser.parse_args()
raw = args.fixtures.read_bytes()
assert hashlib.sha256(raw).hexdigest() == args.fixture_sha256
fixture = json.loads(raw)
assert fixture['elf_sha256'] == '304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0'
prefix = '_ZN8Presonus11DAWTimeInfo'
native = {entry['mangled']: entry for entry in fixture['ranges']}
for variant in ['C1', 'C2', 'D1', 'D2']:
    assert native[prefix + variant + 'Ev']['size'] > 0
assert native[prefix + 'C1Ev']['address'] != native[prefix + 'C2Ev']['address']
assert native[prefix + 'D1Ev']['address'] != native[prefix + 'D2Ev']['address']

# Read the actual newly built test helper object. Merely finding target symbols
# in an executable or vtable is insufficient: each required transfer must be
# emitted by the helper/derived function that is actually executed below.
text = subprocess.check_output(['objdump', '-dr', args.object], text=True)
blocks = {}
current = None
for line in text.splitlines():
    label = re.match(r'^\s*[0-9a-fA-F]+\s+<([^>]+)>:\s*$', line)
    if label:
        current = label.group(1)
        blocks.setdefault(current, [])
    elif current:
        blocks[current].append(line)

def routes(target, caller):
    pattern = re.compile(r'\bR_[A-Z0-9_]+\s+' + re.escape(target) + r'(?:[-+]\S+)?\s*$')
    result = []
    for function, lines in blocks.items():
        if caller(function):
            result.extend({'caller': function, 'target': target, 'relocation': line.strip()}
                          for line in lines if pattern.search(line))
    assert result, ('Missing executed-chain relocation', target)
    return result

attribution = []
attribution += routes(prefix + 'C1Ev', lambda name: name == 'retained_daw_construct_complete')
attribution += routes(prefix + 'D1Ev', lambda name: name == 'retained_daw_destroy_complete')
attribution += routes(prefix + 'C2Ev', lambda name: name.startswith('_ZN16RetainedDawEntry7DerivedC'))
attribution += routes(prefix + 'D2Ev', lambda name: name.startswith('_ZN16RetainedDawEntry7DerivedD'))
# These two non-inline wrappers must transfer into the real derived constructor
# and nondeleting destructor, rather than only exporting their unused bodies.
for wrapper, fragment in [('retained_daw_construct_derived', 'DerivedC'),
                          ('retained_daw_destroy_derived', 'DerivedD')]:
    lines = blocks.get(wrapper, [])
    assert any('R_' in line and '_ZN16RetainedDawEntry7' + fragment in line
               for line in lines), ('Missing actual derived-chain call', wrapper)

symbols = subprocess.check_output(['nm', '--defined-only', args.executable], text=True)
addresses = {}
for line in symbols.splitlines():
    fields = line.split()
    if len(fields) >= 3 and fields[-1] in {prefix + variant + 'Ev' for variant in ['C1', 'C2', 'D1', 'D2']}:
        addresses[fields[-1]] = int(fields[0], 16)
assert len(addresses) == 4
result = subprocess.run([args.executable], capture_output=True, text=True,
                        check=True, timeout=120)
assert result.stdout.splitlines() == [
    'complete C1 D1: maps freed in order; receiver free only after destructor',
    'derived base C2 D2: actual chain executed; maps freed; receiver free only after destructor']
print(json.dumps({'passed': True, 'actual_executed_finite_chains': ['C1->D1', 'DerivedCtor->C2;DerivedDtor->D2'],
                  'compiled_transfers': attribution, 'canonical_symbol_addresses': addresses,
                  'host_constructor_alias': addresses[prefix + 'C1Ev'] == addresses[prefix + 'C2Ev'],
                  'host_destructor_alias': addresses[prefix + 'D1Ev'] == addresses[prefix + 'D2Ev'],
                  'original_native_ranges_remain_separate': True,
                  'native_reexecuted': False, 'new_recovery_or_admission_credit': False}, sort_keys=True))
