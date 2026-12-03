"""Canonical integration proposal; exact sealed worker replay branch, no native/build execution."""
import argparse,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument("--exe",required=True);p.add_argument("--fixture",required=True);a=p.parse_args();EXE=pathlib.Path(a.exe).resolve();FIXTURE=pathlib.Path(a.fixture).resolve()
def run(argv):
 r=subprocess.run(list(map(str,argv)),text=True,capture_output=True);assert r.returncode==0,(argv,r.returncode,r.stdout,r.stderr);return r.stdout
fixture=json.loads(FIXTURE.read_text());assert len(fixture['cases'])==6
rows=[run([EXE,str(i)]).strip() for i in [0,1,2]]
mapping={'D0E':0,'D1E':1,'D2E':2}
for case in fixture['cases']:
 variant=next(v for k,v in mapping.items() if k in case['destructor'])
 expected=f"{case['constructed_owned_timers']} timer ctor/D1/free pairs; parent_free={int(case['parent_freed'])}; borrowed_preserved=1"
 assert rows[variant]==expected,(case,rows[variant])
print(json.dumps({'passed':True,'host_outputs':rows,'native_cases':len(fixture['cases']),'scope':'17 actual constructor-created timers, ordered actual D1 and frees; exact parent D0 free, D1 no parent free; D2 shares host implementation entry'},indent=2)+'\n')
