"""Retained comparison rules; known constructor differences remain explicit."""
import subprocess
from native import sha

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


