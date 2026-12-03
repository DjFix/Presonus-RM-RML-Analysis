"""Executable-aware replay only: no compilation, native reexecution or archive reads."""
import argparse,hashlib,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument('--exe',required=True);p.add_argument('--fixtures',required=True);p.add_argument('--out',required=True);a=p.parse_args();sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def run(args):return subprocess.check_output([a.exe,*map(str,args)],text=True)
data=json.load(open(a.fixtures));cases=[]
for c in data['cases']:
 n=c['mangled'];client='ClientRoot' in n;variant=0 if 'D0E' in n else (1 if 'D1E' in n else 2);host=json.loads(run(['client' if client else 'server',variant,c['resources'],c['seed']]));native=[t[:2] if t[0]=='secondary' else t[:1] for t in c['trace']];actual=[['secondary','client' if client else 'server'] if e==1 else (['primary_core'] if e==5 else ['receiver_delete']) for e in host['events'] if e in [1,5,8]]
 assert actual==native and host['unregister']==(1 if client else 0) and host['subscription_free']==(0 if client else c['resources']) and host['receiver_free']==(variant==0)
 cases.append(dict(original=[c['elf_sha256'],n],native_boundary_order=c['trace'],native_logical_phase_projection=native,host_logical_phase_projection=actual,host=host))
borrowed=run(['borrowed_root']);out=pathlib.Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(dict(passed=True,comparisons=len(cases),cases=cases,executable_sha256=sha(a.exe),fixture_sha256=sha(a.fixtures),producer_sha256=sha(__file__),borrowed_injection_regression=borrowed),indent=2)+'\n');print(len(cases),'exact-identity native/current-provider root cleanup comparisons')
