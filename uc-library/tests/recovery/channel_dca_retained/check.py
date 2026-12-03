"""Maintained ChannelDCAComponent retained-fixture CTest replay.
Uses only explicit canonical executable/fixture/runtime, never historical builds.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['replay'])
    parser.add_argument('--executable', required=True)
    parser.add_argument('--fixtures', required=True, nargs='+')
    parser.add_argument('--runtime', required=True)
    args = parser.parse_args()
    root = next(p for p in Path(__file__).resolve().parents if (p/'uc-library').is_dir())
    here = Path(__file__).resolve().parent
    executable = Path(args.executable).resolve()
    fixtures = [Path(p).resolve() for p in args.fixtures]
    runtime = Path(args.runtime).resolve()
    assert runtime.is_relative_to(root/'temp/test-work') or runtime.is_relative_to(root/'temp/recovery-work')
    runtime.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='replay-', dir=runtime))
    env = {**os.environ, 'TMPDIR':str(out), 'TMP':str(out), 'TEMP':str(out), 'PYTHONDONTWRITEBYTECODE':'1'}
    inputs = [executable, here/'native.py', Path(__file__).resolve(), *fixtures, *[p.parent/'CONTEXT.json' for p in fixtures]]
    hashes = {str(p):sha(p) for p in inputs}
    receipts = []
    result = {'passed':False, 'inputs':hashes, 'commands':receipts}
    def run(argv, kind):
        start = time.time()
        p = subprocess.run(list(map(str,argv)), cwd=root, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = out/(str(len(receipts))+'-'+kind+'.log');log.write_text(p.stdout)
        receipts.append({'argv':list(map(str,argv)), 'cwd':str(root), 'start_epoch':start, 'end_epoch':time.time(), 'returncode':p.returncode, 'log':str(log), 'sha256':sha(log)})
        assert p.returncode==0,(argv,p.stdout)
        return p.stdout
    try:
        names = {line.split()[-1] for line in run(['nm','--defined-only',executable],'symbols').splitlines() if line.split()}
        count = 0
        for fixture in fixtures:
            expected = json.loads(fixture.read_text())
            assert expected['original']['mangled'] in names
            # Unchanged historical oracle: actual original instructions, named
            # provider-set executes actual CCL setters independently of DCA calls.
            native = run([root/'uc-library/.venv/bin/python','-B',here/'native.py',fixture.parent/'CONTEXT.json',executable],'native')
            assert json.loads(native)==expected
            for case in expected['cases']+expected['sentinel_cases']:
                assert run([executable,*map(str,case['args'])],'host').splitlines()==case['expected']
                count+=1
        run([executable,'lifecycle'],'cleanup')
        assert {str(p):sha(p) for p in inputs}==hashes
        result.update({'passed':True,'native_and_host_cases':count,'portable_cleanup_cases':1,'limits':'Unresolved ordinary returns, ARM layout/ABI; stable borrowed handlers, finite gains/capacity-sufficient rosters. Cleanup is additional portable ownership validation.'})
    finally:
        (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    print(out/'receipt.json')
if __name__=='__main__':
    main()
