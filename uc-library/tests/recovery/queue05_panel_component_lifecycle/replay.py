"""Normalize exact original lifecycle traces against host portable composition."""
import argparse,hashlib,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument('--executable',required=True);p.add_argument('--fixtures',required=True);p.add_argument('--fixture-sha256',required=True);a=p.parse_args();assert hashlib.sha256(pathlib.Path(a.fixtures).read_bytes()).hexdigest()==a.fixture_sha256;f=json.loads(pathlib.Path(a.fixtures).read_text());cases=f['cases'];assert len(cases)==3
byname={x['identity']['mangled']:x for x in cases}
ctor=next(x for n,x in byname.items() if 'C1E' in n);writes={w[0]:w[2] for w in ctor['writes']};assert [writes[o] for o in [0x88,0x28,0xdc,0xe0,0xe4,0xe8,0xec]]==[0,1,30,0,0xffffffff,0,0]
for variant in ['d1','d0']:
 native=next(x for n,x in byname.items() if ('D0E' if variant=='d0' else 'D1E') in n)
 trace=[]
 for call in native['calls']:
  if call['target']==0x8c630:trace.append({0x7000b8:1,0x700098:2}[call['args'][0]])
  elif call['target']==0x11a53c:trace.append(3)
  elif call['target']==0xac10:trace.append(5)
  else:raise AssertionError(call)
 for filled in [0,1]:
  # Provider child/parameter destruction and separate provider allocation are
  # intentional CCL composition observations, not native base internals.
  expected=trace[:3]+([7,6] if filled else [])+[4]+trace[3:]
  out=subprocess.check_output([a.executable,variant,str(filled)],text=True)
  actual=list(map(int,next(l for l in out.splitlines() if l.startswith('TRACE')).split()[1:]));assert actual==expected,(variant,filled,actual,expected)
  assert 'ENTRY C1 1' in out
  assert ('D0 1' if variant=='d0' else 'D0 0') in out
  print(out,end='')
print('PASS four host cases: normal exact native timer/base/delete ordering + separately observed pinned Core composition cleanup; no original Core behavior claim')
