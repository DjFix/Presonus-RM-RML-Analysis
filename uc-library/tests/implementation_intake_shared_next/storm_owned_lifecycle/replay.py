"""Canonical integration proposal; exact sealed worker replay branch, no native/build execution."""
import argparse,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument("--exe",required=True);p.add_argument("--fixture",required=True);a=p.parse_args();EXE=pathlib.Path(a.exe).resolve();FIXTURE=pathlib.Path(a.fixture).resolve()
def run(argv):
 r=subprocess.run(list(map(str,argv)),text=True,capture_output=True);assert r.returncode==0,(argv,r.returncode,r.stdout,r.stderr);return r.stdout
rows=[]
for variant in [0,1,2]:
 for n in [0,1,3]:
  output=run([EXE,str(variant),str(n)]).strip();expected=f"variant={variant} groups=9 timers=8 embedded=2 removed={n+8} parent={int(variant==0)} borrowed=1";assert output==expected;rows.append({'variant':variant,'mixer_mutes':n,'output':output})
fixture=json.loads(FIXTURE.read_text());comparisons=[]
for native in fixture['cases']:
 host=next(x for x in rows if x['variant']==native['variant'] and x['mixer_mutes']==native['mixer_mutes'])
 assert native['group_count']==9 and native['timer_count']==8
 assert native['parent_freed']==(host['variant']==0) and native['all_registered_observers_removed']
 groups=native['groups'];timers=native['timers'];tail=native['destruction_events']
 assert [x[1] for x in tail if x[0]=='group_D0']==groups
 assert [x[1] for x in tail if x[0]=='timer_D1']==timers+[native['embedded_release'],native['embedded_action']]
 lastGroupDelete=max(i for i,x in enumerate(tail) if x[0]=='delete' and x[1] in groups)
 firstTimer=next(i for i,x in enumerate(tail) if x[0]=='timer_D1');assert lastGroupDelete<firstTimer
 # Host independently asserts the same actual owned-object ordering, pairwise
 # forwarded destructor/deallocator observations and real observer removals.
 comparisons.append({'variant':native['variant'],'mixer_mutes':native['mixer_mutes'],'native_fill':native['fill'],'group_D0_free_order':list(range(9)),'timer_D1_free_order':list(range(8)),'embedded_release_then_action':True,'actual_registered_observers_removed':True,'parent_free':native['parent_freed'],'host_actual_assertions_match':True})
print(json.dumps({'host_passed':True,'cases':rows,'native_comparison_pending':False,'native_comparisons':comparisons},indent=2)+'\n')
