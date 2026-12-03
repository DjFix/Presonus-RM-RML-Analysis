"""Maintained explicit canonical replay; known constructor differences recorded.
This adapter never compiles or discovers a historical proposal executable.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import time
from native import observe
from compare import verify_host

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['replay']);p.add_argument('--executable',required=True);p.add_argument('--fixtures',required=True,nargs='+');p.add_argument('--runtime',required=True);p.add_argument('--object',required=True);p.add_argument('--depfile',required=True);p.add_argument('--linkmap',required=True);a=p.parse_args()
 root=next(p for p in Path(__file__).resolve().parents if (p/'uc-library').is_dir());here=Path(__file__).resolve().parent
 exe=Path(a.executable).resolve();fixtures=[Path(x).resolve() for x in a.fixtures];obj=Path(a.object).resolve();dep=Path(a.depfile).resolve();linkmap=Path(a.linkmap).resolve();runtime=Path(a.runtime).resolve()
 assert runtime.is_relative_to(root/'temp/test-work') or runtime.is_relative_to(root/'temp/recovery-work')
 runtime.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='replay-',dir=runtime));os.environ.update({'TMPDIR':str(out),'TMP':str(out),'TEMP':str(out),'PYTHONDONTWRITEBYTECODE':'1'})
 # Producers use relative original ELF paths; canonical CTest sets repository cwd.
 assert Path.cwd().resolve()==root
 inputs=[exe,obj,dep,linkmap,Path(__file__).resolve(),here/'native.py',here/'compare.py',*fixtures,*[x.parent/'CONTEXT.json' for x in fixtures]];before={str(x):sha(x) for x in inputs};commands=[];result={'passed':False,'inputs':before,'commands':commands}
 def run(argv):
  start=time.time();p=subprocess.run(list(map(str,argv)),cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);log=out/(str(len(commands))+'.log');log.write_text(p.stdout);commands.append({'argv':list(map(str,argv)),'start_epoch':start,'end_epoch':time.time(),'returncode':p.returncode,'log':str(log),'sha256':sha(log)});assert p.returncode==0,(argv,p.stdout);return p.stdout
 try:
  symbols=['_ZN8Presonus18ChannelGroupFilterC1Ei','_ZN8Presonus18ChannelGroupFilterC2Ei','_ZN8Presonus18ChannelGroupFilter10setVisibleEib']
  rows={line.split()[-1]:line.split()[0] for line in run(['nm','--defined-only',exe]).splitlines() if line.split()};assert all(x in rows for x in symbols)
  reloc=run(['objdump','-dr',obj]);assert all(any('R_' in line and x in line.split()[-1] for line in reloc.splitlines()) for x in symbols)
  assembly=run(['objdump','-d',exe]);assert any('call' in line and any('<'+x+'>' in line for x in symbols[:2]) for line in assembly.splitlines());assert any('call' in line and '<'+symbols[2]+'>' in line for line in assembly.splitlines())
  result['C1_C2_alias']=rows[symbols[0]]==rows[symbols[1]]
  hashes={}
  for token in shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]):
   path=Path(token);path=(path if path.is_absolute() else root/path).resolve();assert path.is_file(),path;hashes[str(path)]=sha(path)
  assert hashes and 'ChannelGroupFilter' in linkmap.read_text();result['full_MD_driver_dependencies']=hashes
  comparisons={}
  for fixture in fixtures:
   expected=json.loads(fixture.read_text());observed=observe(json.loads((fixture.parent/'CONTEXT.json').read_text()),str(exe));assert observed==expected
   (out/(fixture.parent.name+'-native.json')).write_text(json.dumps(observed,indent=2)+'\n')
   modes=['setvisible'] if 'setvisible' in fixture.parent.name else ['complete','base'];comparisons[fixture.parent.name]={mode:verify_host(str(exe),mode,observed) for mode in modes}
  result.update({'passed':True,'comparisons':comparisons,'limits':'Constructor matching domain is nonnegative tested counts when allocation succeeds/unnecessary; recorded negative count and refusal differences are exclusions, not matches. No original ABI/layout/hardware or native provider body execution.'})
  assert {str(x):sha(x) for x in inputs}==before
 finally:
  (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
 print(out/'receipt.json')
if __name__=='__main__':main()
