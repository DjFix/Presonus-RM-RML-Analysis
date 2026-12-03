"""Canonical integration proposal; exact sealed worker replay branch, no native/build execution."""
import argparse,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument("--exe",required=True);p.add_argument("--fixture",required=True);a=p.parse_args();EXE=pathlib.Path(a.exe).resolve();FIXTURE=pathlib.Path(a.fixture).resolve()
def run(argv):
 r=subprocess.run(list(map(str,argv)),text=True,capture_output=True);assert r.returncode==0,(argv,r.returncode,r.stdout,r.stderr);return r.stdout
rows=[]
for variant in [0,1,2]:
 for n in [0,1,3]:
  output=run([EXE,str(variant),str(n)]).strip();expected=f"variant={variant} primary={n} sections={n} secondary={n if variant==2 else 0} parent={int(variant==0)} borrowed=1";assert output==expected;rows.append({'variant':variant,'n':n,'output':output})
fixture=json.loads(FIXTURE.read_text());comparisons=[]
for native in fixture['cases']:
 variant=2 if native['mode']=='production' else int(native['mode']);n=native['n'];host=next(x for x in rows if x['variant']==variant and x['n']==n)
 assert native['parent_freed']==(variant==0)
 groups=native['groups'];labels={p:(label,i) for label,items in groups.items() for i,p in enumerate(items)}
 base=next(x[1] for x in native['destruction_events'] if x[0]=='thread_cleanup');fields={base+0xa04:'primary',base+0xa18:'sections',base+0xa34:'secondary'}
 logical=[]
 for event in native['destruction_events']:
  if event[0]=='maid_D0':logical.append(['destructor',*labels[event[1]]])
  elif event[0]=='delete':logical.append(['delete',*labels[event[1]]] if event[1] in labels else ['parent_free'])
  elif event[0]=='vector_free' and event[1] in fields:logical.append(['vector_free',fields[event[1]]])
  elif event[0]=='lock_cleanup':logical.append(['lock_cleanup'])
  elif event[0]=='thread_cleanup':logical.append(['thread_cleanup'])
 expected=[]
 for label in (['secondary','primary','sections'] if variant==2 else ['primary','sections']):
  for index in range(n):expected += [['destructor',label,index],['delete',label,index]]
  if n:expected.append(['vector_free',label])
 expected += [['lock_cleanup'],['thread_cleanup']]
 if variant==0:expected += [['parent_free']]
 assert logical==expected,(native,logical,expected)
 comparisons.append({'target':native['target'],'native_fill':native['fill'],'n':n,'source_host_variant':variant,'logical_native_order':logical,'host_actual_destructors_deallocators_vector_arrays_and_platform_cleanup_asserted_equal':True,'scope':'Original Derived getMeterMaid insertion-to-BaseD2' if variant==2 else 'Standalone exact BaseC1/D0 orD1 with empty rosters only'})
print(json.dumps({'host_passed':True,'cases':rows,'native_comparison_pending':False,'native_comparisons':comparisons,'additional_host_only_extension_cases':[x for x in rows if x['variant'] in [0,1] and x['n']>0]},indent=2)+'\n')
