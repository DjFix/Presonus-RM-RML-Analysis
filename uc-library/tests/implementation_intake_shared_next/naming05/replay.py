"""Bounded runtime comparisons from the accepted current09 storage replay."""
import argparse
import json
import pathlib
import subprocess
import tempfile

p = argparse.ArgumentParser()
p.add_argument('--group', choices=['float04', 'naming05', 'paths06'], required=True)
p.add_argument('--exe', type=pathlib.Path, required=True)
p.add_argument('--fixture', type=pathlib.Path, required=True)
p.add_argument('--work', type=pathlib.Path, required=True)
a = p.parse_args()
a.exe = a.exe.resolve()
a.work.mkdir(parents=True, exist_ok=True)
cases = json.loads(a.fixture.read_text())['cases']
def run(args, cwd=None):
    return subprocess.check_output([str(a.exe), *map(str, args)], text=True, cwd=cwd)
for c in cases:
    if a.group == 'float04':
        assert int(run([c['bits']])) == c['result']
    elif a.group == 'naming05':
        actual = json.loads(run(['8', *[c[k] for k in ['cascade_bits', 'count', 'index', 'missing', 'custom']]]))
        assert {k: actual[k] for k in ['states', 'trace']} == {k: c[k] for k in ['states', 'trace']}
        assert actual['pending'] == 1
    else:
        folder = pathlib.Path(tempfile.mkdtemp(prefix='host-', dir=a.work))
        (folder / 'ROOT').mkdir()
        actual = json.loads(run([c['mode'], c['device'], 'NULL' if c['subdir'] is None else c['subdir'], c['input_value']], folder))
        assert actual['path'] == c['path']
        dirs = [e[1] for e in c['events'] if e[0] == 'mkdir']
        assert actual['directories'] == dirs * (2 if c['mode'] == 'save' else 1)
        assert actual['saves'] == len(c['saved'])
        assert len(actual['tail']) == 255 - len(actual['path'].encode())
        if c['saved']:
            assert json.loads((folder / c['path']).read_text()) == {c['saved'][0]['key']: c['saved'][0]['value']}
print(len(cases), 'bounded accepted storage comparisons')
