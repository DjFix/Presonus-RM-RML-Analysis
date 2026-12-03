"""Replay exact C1 fixture against canonical production constructor observations."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

EXPECTED_ELF = '9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
EXPECTED_C1 = '_ZN8Presonus5Panel6FXBookC1EiPNS0_17FxPresetComponentEPN4Core8Portable9ParameterE'
EXPECTED_RANGE = 'fae4d70a74df8409113ffc5f2d1fecda9937aee6ee6dc78e455b214176b295bf'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--executable', required=True)
    parser.add_argument('--fixtures', required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    raw = Path(args.fixtures).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.sha256, 'Fixture SHA mismatch')
    fixture = json.loads(raw)
    require(fixture['elf_sha256'] == EXPECTED_ELF, 'Wrong original ELF')
    original = fixture['original_ranges'][0]
    require((original['mangled'], original['address'], original['size'], original['sha256']) ==
            (EXPECTED_C1, 448480, 60, EXPECTED_RANGE), 'Fixture is not exact assigned C1')
    require(len(fixture['cases']) == 6 and len(fixture['intercepted_base_cases']) == 6,
            'Expected six full-native and six intercepted observations')
    count = 0
    for case in fixture['cases']:
        require(case['base_intercepted'] is False, 'Base body not executed')
        require(case['returned_this'] and case['untouched_sentinel_verified'],
                'Missing native receiver/sentinel observation')
        result = subprocess.run([args.executable, *map(str, case['input'])],
                                check=True, text=True, capture_output=True, timeout=30)
        actual = json.loads(result.stdout)
        require(actual == case['portable_expected'],
                'Production constructor observation mismatch: ' + repr((case['input'], actual, case['portable_expected'])))
        count += 1
    print(json.dumps({'portable_cases': count, 'exact_native_identity': EXPECTED_C1,
                      'native_full_cases': 6, 'native_intercepted_cases': 6,
                      'domain': 'Integer/pointer forwarding and stored identities; native real Book initialization compared through portable storage/zero-state relations. No ARM layout/vtable/ownership-lifecycle equivalence.'}))


if __name__ == '__main__':
    main()
