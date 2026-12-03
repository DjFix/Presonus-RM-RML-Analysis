"""Maintained offline replay adapter; canonical executable and explicit scratch."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[4]
HERE=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 global ROOT
 p=argparse.ArgumentParser();p.add_argument('--repo',required=True);p.add_argument('--executable',required=True);p.add_argument('--fixture',required=True);p.add_argument('--fixture-sha256',required=True);p.add_argument('--scratch',required=True);a=p.parse_args()
 ROOT=Path(a.repo).resolve()
 scratch=Path(a.scratch).resolve();assert scratch.is_relative_to(ROOT/'temp/test-work');scratch.mkdir(parents=True,exist_ok=True)
 fixture=Path(a.fixture).resolve();assert fixture==HERE/'fixtures.json';assert sha(fixture)==a.fixture_sha256
 generated=scratch/'native-current.json';subprocess.run([sys.executable,'-B',str(HERE/'oracle.py'),str(generated)],cwd=ROOT,check=True)
 assert generated.read_bytes()==fixture.read_bytes()
 native=json.loads(fixture.read_text());assert len(native['cases'])==9
 files=scratch/('files-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%f'))
 run=subprocess.run([str(Path(a.executable).resolve()),str(files)],cwd=ROOT,check=True,text=True,capture_output=True,timeout=120)
 rows=[line.split() for line in run.stdout.splitlines() if line.startswith('MUTE ')];assert len(rows)==8
 for _,mask,save,tree,value,edit in rows:
  case=next(c for c in native['cases'] if 'FileMuteGroup5store' in c['mangled'] and c['state']['save']==int(save));trace=case['native']['trace'];assert ['tree.save',int(save)] in trace and tree=='1';sets=[x for x in trace if isinstance(x,list) and x[0]=='parameter.set'];assert ([int(value),int(edit)]==sets[0][1:3]) if sets else value==edit=='0'
 writers=[line.split() for line in run.stdout.splitlines() if line.startswith('WRITER ')];assert len(writers)==12
 for _,success,mode,length,streams,deletes in writers:
  case=next(c for c in native['cases'] if '6finish' in c['mangled'] and c['state']==dict(success=int(success),mode=int(mode)));trace=case['native']['trace'];assert int(streams)==trace.count('stream.destroy') and int(deletes)==trace.count(['delete',True]);saves=[x for x in trace if isinstance(x,list) and x[0]=='save'];assert len(saves)==int(success)
  if saves:assert saves[0][1:]==[True,True,0,2 if int(mode) else 0]
 dtors=[line.split() for line in run.stdout.splitlines() if line.startswith('DTOR ')];assert len(dtors)==2
 for _,variant,streams,deletes in dtors:
  case=next(c for c in native['cases'] if ('D1Ev' if int(variant) else 'D0Ev') in c['mangled']);trace=case['native']['trace'];assert int(streams)==trace.count('stream.destroy') and int(deletes)==trace.count(['delete',True])
 (scratch/'observations.json').write_text(json.dumps(dict(argv=run.args,stdout=run.stdout,stderr=run.stderr,executable_sha256=sha(a.executable),native_cases=9,mute_host_cases=8,writer_host_cases=12,destructor_host_cases=2),indent=2)+'\n')
if __name__=='__main__':main()
