"""Maintained original descriptor replay. CMake supplies production-linked executable."""
import argparse,hashlib,json,subprocess,tempfile,os
from pathlib import Path
TEST=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('mode',choices=['symbols','replay','native']);p.add_argument('--exe',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);a.out=Path(tempfile.mkdtemp(prefix=a.mode+'-',dir=a.out));(a.out/'tmp').mkdir();os.environ['TMPDIR']=str((a.out/'tmp').resolve())
fixture=json.loads((TEST/'fixtures.json').read_text());targets=fixture['targets'];identities={(r['elf'],r['mangled']) for r in json.loads((TEST/'identities.json').read_text())['records']};assert len(identities)==176 and {(t['original']['elf'],t['original']['mangled']) for t in targets}==identities
sha=lambda q:hashlib.sha256(q.read_bytes()).hexdigest()
exe_hash=sha(a.exe);count=0
if a.mode=='symbols':
 text=subprocess.check_output(['/usr/bin/nm','--defined-only',a.exe],text=True);names={x.split()[-1] for x in text.splitlines() if x.split()};assert all(n in names for e,n in identities)
elif a.mode=='replay':
 for t in targets:
  for c in t['cases']:
   assert subprocess.check_output([a.exe,*c['argv']],text=True).strip()==c['output'],(t['original']['mangled'],c['argv']);count+=1
else:
 import native as n
 from native_guard import install
 allow,trace=install(n);fresh=n.capture(str(a.exe));assert fresh['targets']==targets
 with (a.out/'native-fresh.json').open('x') as f:f.write(json.dumps(fresh,indent=2)+'\n')
 with (a.out/'pc-allowlist.json').open('x') as f:f.write(json.dumps(dict(ranges=allow,visited=trace),indent=2)+'\n')
assert sha(a.exe)==exe_hash
with (a.out/(a.mode+'-receipt.json')).open('x') as f:f.write(json.dumps(dict(mode=a.mode,originals=176,cases=count,executable_sha256=exe_hash,fixture_sha256=sha(TEST/'fixtures.json'),limits='Bounded portable value/source-provider comparison only; historical r2 differences separately retained; allocation-failure divergence excluded.'),indent=2)+'\n')
