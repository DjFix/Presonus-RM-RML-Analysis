"""Maintained-path-ready adapter: current executable + immutable native fixture.
No compiler, original ELF execution, historical module import or old build lookup.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--exe',type=Path,required=True);p.add_argument('--fixtures',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();data=json.loads(a.fixtures.read_text());commands=[]
for c in data['cases']:
 n=c['mangled'];state=c['state'];remote='RemoteServer' in n;variant=2 if 'C2E' in n else 1
 assert state['items']==state['count']==state['capacity']==0
 if remote:
  assert state['ports']==[0,0] and state['word9']==0
  expected='remote-default-state '+' '.join(map(str,[int(all(state['strings_empty'])),int(all(state['addresses_empty'])),state['flags'],state['identifier'],state['opaque_word'],state['opaque_byte'],state['delta']]))
 else:expected='server-default-state '+' '.join(map(str,[int(all(state['strings_empty'])),state['flags'],state['identifier'],state['opaque_word'],state['count'],state['delta']]))
 argv=[str(a.exe.resolve()),'remote' if remote else 'server_ctor',str(variant)];result=subprocess.run(argv,capture_output=True,text=True,check=True);assert result.stdout.strip()==expected,(c,result.stdout,expected);commands.append(dict(original_elf_sha256=c['elf_sha256'],mangled=n,seed=c['seed'],argv=argv,returncode=0,stdout=result.stdout,native_expected=expected))
result=subprocess.run([str(a.exe.resolve()),'borrowed_ctor'],capture_output=True,text=True,check=True);assert result.stdout.strip()=='borrowed constructor state retained'
receipt=dict(passed=True,native_identity_comparisons=len(commands),executable=str(a.exe.resolve()),executable_sha256=sha(a.exe),fixture=str(a.fixtures.resolve()),fixture_sha256=sha(a.fixtures),producer_sha256=sha(Path(__file__)),commands=commands,borrowed_state_regression=result.stdout,limitations=data['limitations']);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(dict(passed=True,comparisons=len(commands),receipt=str(a.out))))
