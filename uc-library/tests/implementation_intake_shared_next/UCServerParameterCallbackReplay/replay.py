"""Canonical executable-aware replay; no historical modules, compiler or archive lookups."""
from pathlib import Path
import argparse,hashlib,json,subprocess
p=argparse.ArgumentParser();p.add_argument('--exe',type=Path,required=True);p.add_argument('--fixtures',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();cases=[];excluded=[];coalescing=[];seen=set()
def norm(p):
 p=dict(p)
 for n in ['path','text']:
  if n in p:p[n+'_hex']=p.pop(n).encode().hex()
 if 'labels' in p:p['labels_hex']=[s.encode().hex() for s in p.pop('labels')]
 return p
for i,row in enumerate(json.load(open(a.fixtures))['cases']):
 c=row['input']
 if len(c['path'])>31:excluded.append(dict(index=i,reason='Arbitrary/long path native boundary remains uncredited by directly named ParamInfo host fixture.'));continue
 argv=[str(a.exe),c['kind'],str(c['msg']),str(int(c['public'])),str(int(c['root'])),str(int(c['suppressed'])),str(c['clients']),str(int(c['enabled'])),c['path'],str(c['value_bits']),str(c['min_bits']),str(c['max_bits']),str(c['default_bits']),str(c['mid_bits']),c['formatter'] or '',c['interpolator'] or '',c['text'],str(len(c['strings'])),*[s if s is not None else '#NULL#' for s in c['strings']]]
 actual=json.loads(subprocess.check_output(argv,text=True));expected=[dict(t,payload=norm(t['payload'])) if 'payload' in t else t for t in row['trace']];assert actual['trace']==expected,(i,expected,actual)
 sends=[t for t in expected if 'payload' in t];assert len(actual['queued'])==len(sends)*c['clients'] and len(actual['wire_hex'])==len(sends)
 for q,t in zip(actual['queued'],sends):
  q=dict(q);q['header']=list(q['header']);assert q['header'][2:]==[0x1234,100];q['header'][2:]=[0,0];assert q==t['payload']
 cases.append(dict(index=i,argv=argv,actual=actual))
 if sends and sends[0]['payload']['header'][0] not in seen:
  seen.add(sends[0]['payload']['header'][0]);extra=json.loads(subprocess.check_output(argv+['--coalescing'],text=True));assert extra==actual;coalescing.append(dict(native_case=i,argv=argv+['--coalescing'],actual=extra))
assert len(cases)==129 and len(coalescing)==5 and len(excluded)==48
a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(dict(passed=True,comparisons=len(cases),cases=cases,excluded_native_cases=excluded,coalescing=coalescing,executable_sha256=h(a.exe),fixture_sha256=h(a.fixtures),producer_sha256=h(__file__),scope='Exact129 app callback boundary cases with real factory/NetworkManager/owning queue and5 repeated coalescing cases; numeric raw getter snapshots are fixture-only CCL-derived boundaries, no original Core/ABI/hardware claim.'),indent=2)+'\n');print('129 exact callback/native/provider cases;5 actual repeated typed queue coalescing cases')
