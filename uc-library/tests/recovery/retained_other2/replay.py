"""Maintained bounded adapter: exact Targeted D2 / DawFx D0 retained observations."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--kind', required=True, choices=['targeted', 'daw'])
    p.add_argument('--executable', required=True)
    p.add_argument('--fixtures', required=True)
    p.add_argument('--sha256', required=True)
    a = p.parse_args()
    raw = Path(a.fixtures).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == a.sha256, 'Fixture SHA mismatch')
    f = json.loads(raw)
    result = subprocess.run([a.executable], text=True, capture_output=True,
                            timeout=60, check=True)
    if a.kind == 'targeted':
        require(f['original']['mangled'] == '_ZN8Presonus17TargetedComponentD2Ev',
                'Wrong D2 native identity')
        require([c['initial_fill'] for c in f['cases']] == [0, 85, 255], 'Native domain differs')
        require(all(c['delete_calls'] == 0 and len(c['calls']) == 1 for c in f['cases']),
                'Native Core-entry/nondelete boundary differs')
        rows = [list(map(int, line.split())) for line in result.stdout.splitlines()]
        # Owned-child/parameter/observer behavior comes from actual pinned CCL
        # source, not a claim that the intercepted native Core body executed.
        expected = [[n, n, 1, 1, 1, 0, 1] for n in [0, 1, 4]]
        require(rows == expected, 'Current production D2/provider observations differ: ' + repr(rows))
        summary = {'portable_cases': 3, 'native_scope': 'Original application D2; Core entry intercepted',
                   'columns': ['children', 'destroyed_children', 'derived_destroyed',
                               'kDestroyed', 'completed_parameter_delete',
                               'completed_receiver_delete', 'borrowed_metadata_preserved'], 'rows': rows}
    else:
        require(f['original']['mangled'] == '_ZN8Presonus7Surface18DawFxPageComponentD0Ev',
                'Wrong D0 native identity')
        lines = [line.split() for line in result.stdout.splitlines()]
        require(len(lines) == 2 and all(len(line) == 4 for line in lines), 'Wrong D0 output domain')
        rows = [list(map(int, line[:3])) for line in lines]
        require(rows == [o['comparison'] for o in f['observations']],
                'Current completed deletes differ from retained native allocator dispositions')
        require(all(line[3] in ['sized', 'unsized'] for line in lines), 'Unknown actual delete overload')
        summary = {'portable_cases': 2, 'completed_delete_rows': rows,
                   'host_delete_overloads': [line[3] for line in lines],
                   'native_scope': 'Retained exact D0 actual allocator/free observation; historical Core execution is not rerun or relabelled',
                   'limits': 'Host wrappers forward actual deletes and record only after return; no ARM layout/constructor/ABI equivalence.'}
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
