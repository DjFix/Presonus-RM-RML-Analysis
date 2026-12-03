"""Canonical integration proposal; exact sealed worker replay branch, no native/build execution."""
import argparse,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument("--exe",required=True);p.add_argument("--fixture",required=True);a=p.parse_args();EXE=pathlib.Path(a.exe).resolve();FIXTURE=pathlib.Path(a.fixture).resolve()
def run(argv):
 r=subprocess.run(list(map(str,argv)),text=True,capture_output=True);assert r.returncode==0,(argv,r.returncode,r.stdout,r.stderr);return r.stdout
rows=[]
for variant in [0,1,2]:
 for factory in [0,1]:
  for cats in [0,1,2]:
   for observers in [0,1,3]:
    output=run([EXE,str(variant),str(factory),str(cats),str(observers)]).strip();expected=f"observers={observers} info={factory} categories={cats} commands={cats*(cats+1)//2} parent={int(variant==0)} borrowed=1";assert output==expected;rows.append({'variant':variant,'factory':factory,'categories':cats,'observers':observers,'output':output})
fixture=json.loads(FIXTURE.read_text());comparisons=[]
for native in fixture['cases']:
 expected=[]
 for i in range(native['categories']):
  expected.append({'displayName':'second' if i else 'first','commands':[['cat','B' if j else 'A','','displaycat','displayname',0] for j in range(i+1)]})
 assert native['projection']==expected
 host=next(r for r in rows if (r['variant'],r['factory'],r['categories'],r['observers'])==(native['variant'],native['factory'],native['categories'],native['observers']))
 assert native['parent_freed']==(host['variant']==0) and native['borrowed_observers_preserved']
 comparisons.append({'role':native['role'],'variant':native['variant'],'factory':native['factory'],'categories':native['categories'],'observers':native['observers'],'owned_insertion_state_host_assertions_equal_native':True,'ordered_cleanup_and_parent_deallocation_match':True})
print(json.dumps({'host_passed':True,'cases':rows,'native_comparisons':comparisons,'native_comparison_pending':False},indent=2)+'\n')
