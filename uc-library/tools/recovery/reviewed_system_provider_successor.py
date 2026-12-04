"""Validate an exact reviewed canonical test/system-provider successor.

Historical PROVIDERS remains immutable. Local/noncanonical calls retain their
original strict checks. This helper never builds, links or substitutes providers.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate(root, predecessor, predecessor_sha256, reference, consumer, executable):
    root = Path(root).resolve()
    predecessor = Path(predecessor).resolve(strict=True)
    assert digest(predecessor) == predecessor_sha256
    path = (root / reference['path']).resolve(strict=True)
    assert path.is_relative_to(root) and digest(path) == reference['sha256']
    data = json.loads(path.read_text())
    assert data['version'] == 1 and data['kind'] == 'exact_canonical_system_provider_successor'
    assert data['predecessor']['path'] == str(predecessor.relative_to(root))
    assert data['predecessor']['sha256'] == predecessor_sha256
    for item in [data['archived_predecessor'], data['package_review'], data['helper']]:
        source = (root / item['path']).resolve(strict=True)
        assert source.is_relative_to(root) and digest(source) == item['sha256']
    assert (root / data['helper']['path']).resolve() == Path(__file__).resolve()
    assert digest(root / data['archived_predecessor']['path']) == predecessor_sha256
    row = data['consumers'][consumer]
    executable = Path(executable).resolve(strict=True)
    assert executable == (root / row['exe']['path']).resolve()
    assert digest(executable) == row['exe']['sha256']
    link = (root / row['link']['path']).resolve(strict=True)
    assert link.is_relative_to(root) and digest(link) == row['link']['sha256']
    dynamic = subprocess.check_output(['/usr/bin/readelf', '-d', str(executable)], text=True)
    needed = re.findall(r'NEEDED.*\[(.*?)\]', dynamic)
    assert needed == row['needed']
    runtime = subprocess.check_output(['/usr/bin/ldd', str(executable)], text=True)
    resolved = {}
    for line in runtime.splitlines():
        match = re.match(r'\s*(\S+) => (\S+) \(', line)
        if match:
            resolved[match[1]] = str(Path(match[2]).resolve(strict=True))
    assert resolved == {x['soname']: x['path'] for x in row['resolved']}
    for item in row['resolved']:
        assert digest(item['path']) == item['sha256']
    assert not any(name.startswith(('libssl.', 'libcrypto.')) for name in resolved)
    original = json.loads(predecessor.read_text())
    expected = {x['path']: x['sha256'] for x in original['system_libraries']}
    assert set(expected) == set(data['current_system_libraries'])
    transitions = {x['path']: x for x in data['transitions']}
    assert len(transitions) == len(data['transitions']) == 2
    for name, old in expected.items():
        new = data['current_system_libraries'][name]
        if old != new:
            change = transitions[name]
            assert (change['previous'], change['current']) == (old, new)
            assert str(Path(name).resolve(strict=True)) == change['resolved']
        else:
            assert name not in transitions
        assert digest(name) == new
    return {'successor': reference, 'predecessor': data['predecessor'],
            'consumer': consumer, 'current_system_libraries': data['current_system_libraries'],
            'exe': row['exe'], 'link': row['link'], 'package_review': data['package_review'],
            'helper': data['helper'], 'scope': data['scope']}
