import argparse,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument('--group',required=True);p.add_argument('--exe',required=True);p.add_argument('--fixtures',type=pathlib.Path,required=True);a=p.parse_args()
if a.group=='wolverine':
 d=json.loads((a.fixtures/'fixture.json').read_text());data=''.join(' '.join(map(str,c['input']))+'\n' for c in d['cases']);actual=subprocess.check_output([a.exe],input=data,text=True).splitlines();assert actual==[c['provider_observation'] for c in d['cases']]
elif a.group=='surface_d0':
 for cls in ['SurfaceChannelComponent','SurfaceInputComponent','ScribbleStripController']:
  d=json.loads((a.fixtures/(cls+'.json')).read_text());assert d['executed'] and d['calls'][-1]==0xad5c
  expected=[]
  for n in range(4):
   count=0 if cls=='ScribbleStripController' else n;expected += [f'release {count}',f'{n} {count} 1 borrowed-alive']
  assert subprocess.check_output([a.exe,cls],text=True).splitlines()==expected
else:raise ValueError(a.group)
