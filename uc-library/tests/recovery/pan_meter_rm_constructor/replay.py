"""Replay exact RM constructor observations against the canonical executable."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

def binding(path):
    p=Path(path).resolve()
    return dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest())

p=argparse.ArgumentParser()
p.add_argument('--exe',required=True,type=Path)
p.add_argument('--fixture',required=True,type=Path)
p.add_argument('--out',required=True,type=Path)
a=p.parse_args()
root=Path(__file__).resolve().parents[4]
scratch=a.out.resolve().parent
if not scratch.is_relative_to(root/'temp'/'test-work'):
    raise ValueError('Receipt directory must be under project temp/test-work')
scratch.mkdir(parents=True,exist_ok=True)
for key in ('TMPDIR','TMP','TEMP'):
    os.environ[key]=str(scratch)
os.environ['PYTHONDONTWRITEBYTECODE']='1'
receipt=dict(version=1,argv=sys.argv,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),producer=binding(__file__),fixture=binding(a.fixture),executable=binding(a.exe),host_only=True,checks=[],passed=False)
try:
    d=json.loads(a.fixture.read_text())
    for mode,suffix in [('c1','C1Ei'),('c2','C2Ei')]:
        rows=[r for r in d['cases'] if r['mangled'].endswith(suffix)]
        if len(rows)!=24:
            raise ValueError('Expected 24 cases per original RM constructor')
        argv=[str(a.exe.resolve()),mode]
        r=subprocess.run(argv,input=''.join(str(c['tag'])+'\n' for c in rows),text=True,capture_output=True,check=False)
        receipt['checks'].append(dict(argv=argv,returncode=r.returncode,stdout=r.stdout,stderr=r.stderr,cases=len(rows)))
        r.check_returncode()
        if [list(map(int,l.split())) for l in r.stdout.splitlines()]!=[c['expected'] for c in rows]:
            raise ValueError(mode+' constructor observations differ')
        print(mode,len(rows),'constructor and host lifecycle cases passed')
    if binding(a.exe)!=receipt['executable'] or binding(a.fixture)!=receipt['fixture']:
        raise ValueError('Replay inputs changed during execution')
    receipt['passed']=True
finally:
    a.out.write_text(json.dumps(receipt,indent=2)+'\n')
