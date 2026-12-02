"""Bounded exact original identity comparison and emitted variant symbol checks."""
import argparse,hashlib,json,subprocess
from pathlib import Path

def replay(exe,fixture):
 data=json.loads(Path(fixture).read_text());count=0
 for entry in data['entries']:
  for case in entry['cases']:
   argv=[str(Path(exe).resolve()),entry['mode'],str(case['query']),*map(str,case['identifiers'])]
   p=subprocess.run(argv,capture_output=True,text=True);assert p.returncode==0,(argv,p.returncode,p.stderr)
   expected=[f'{kind} {identity}' for kind,identity in case['releases']] if entry['mode'].endswith('destroy') else [str(case['result'])]
   assert p.stdout.splitlines()==expected,(argv,p.stdout,expected)
   count+=1
 print(json.dumps({'portable_cases':count,'exact_original_identities':len(data['entries']),'host_deallocation':'real wrapped scalar/sized scalar/vector delete; each selected emitted variant invoked directly','native_deallocation':'guest allocator boundary model only; not original allocator execution'}))
def symbols(exe,archive,fixture):
 names=[e['original']['mangled'] for e in json.loads(Path(fixture).read_text())['entries']]
 for p in (exe,archive):
  out=subprocess.check_output(['nm','--defined-only',str(p)],text=True,stderr=subprocess.DEVNULL);defined={l.split()[-1] for l in out.splitlines() if l.strip()}
  assert all(n in defined for n in names)
 out=subprocess.check_output(['objdump','-dr',str(exe)],text=True)
 for n in (0,1,2):
  symbol=f'_ZN8Presonus2UC20ServerImplementationD{n}Ev'
  wrapper='__wrap_'+symbol
  assert '<'+wrapper+'>' in out
  nmout=subprocess.check_output(['nm','--defined-only',str(exe)],text=True)
  address=int(next(l.split()[0] for l in nmout.splitlines() if l.split()[-1]==symbol),16)
  # Wrapper reaches production body by a call or tail jump; no synthesized destructor.
  start=out.index('<'+wrapper+'>:');body=out[start:].split('\n\n',1)[0];assert any(int(x,16)==address for x in __import__('re').findall(r'(?:jmp|call)\s+([0-9a-f]+)\s+<',body)),body
 print('Exact production symbols defined in real archive and executable; wrapper disassembly reaches actual D0/D1/D2 bodies')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['portable','symbols','native']);p.add_argument('args',nargs='+');a=p.parse_args()
 if a.mode=='portable':replay(*a.args)
 elif a.mode=='symbols':symbols(*a.args)
 else:
  producer,fixture=a.args;actual=json.loads(subprocess.check_output([__import__('sys').executable,producer]));assert actual==json.loads(Path(fixture).read_text());print('Fresh exact-ELF native observations match sealed successor fixtures; allocator remains boundary model')
