"""Exact retained ServerComponent ten-identity replay; no Core firmware execution."""
import argparse,hashlib,importlib.util,json,subprocess,tempfile
from pathlib import Path
T=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('mode',choices=['native','replay','symbols']);p.add_argument('--task');p.add_argument('--exe',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix=a.mode+'-',dir=a.out));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();before=sha(a.exe);count=0;identities=[]
spec=importlib.util.spec_from_file_location('server10_native',T/'native.py');n=importlib.util.module_from_spec(spec);spec.loader.exec_module(n)
for context in sorted((T/'contexts').glob('*/CONTEXT.json')):
 if a.task and context.parent.name!=a.task:continue
 n.TASK=context.parent.name;n.PACKET=context;fixture=json.loads((context.parent/'fixtures.json').read_text());identities += [(r['original']['elf_sha256'],r['original']['mangled']) for r in fixture['targets']]
 if a.mode=='native':
  actual=n.observe()
  (out/(context.parent.name+'.json')).write_text(json.dumps(actual,indent=2)+'\n')
  assert actual==fixture, context.parent.name
 elif a.mode=='replay':
  actual=[list(map(int,line.split())) for line in subprocess.check_output([a.exe,n.mode()],text=True).splitlines()]
  for target in fixture['targets']:assert actual==[c['output'] for c in target['cases'][:fixture['portable_case_count']]]
  count+=len(actual)*len(fixture['targets'])
 else:
  rows=subprocess.check_output(['/usr/bin/nm','--defined-only',a.exe],text=True);names={r.split()[-1] for r in rows.splitlines() if r.split()};assert all(name in names for elf,name in identities)
assert len(set(identities))==len(identities)==(2 if a.task else 10) and sha(a.exe)==before
(out/'RECEIPT.json').write_text(json.dumps(dict(mode=a.mode,originals=identities,cases=count,exe_sha256=before,limits='Constructor base and parent cast boundaries are explicit semantic models; actual host pinned provider replay separate. No Core native instructions/ARM layout/ABI/hardware claims.'),indent=2)+'\n')
print(out)
