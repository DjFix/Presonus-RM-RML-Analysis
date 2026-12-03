"""Runtime-only successor of bounded Panel17 comparisons; native fixtures reused."""
import argparse,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument('--kind',required=True);p.add_argument('--exe',required=True);p.add_argument('--fixture',required=True);p.add_argument('--encoder');a=p.parse_args();f=json.loads(pathlib.Path(a.fixture).read_text())
def run(args=(),text=None):return subprocess.check_output([a.exe,*map(str,args)],input=text,text=True)
k=a.kind
if k=='gambit_d2':
 out=run(text=''.join(' '.join(map(str,c['input']))+'\n' for c in f['cases']));assert out.splitlines()==[c['provider_observation'] for c in f['cases']]
elif k=='front_wrappers':
 for c in f:
  provider=run(['base',c['count']]).strip();actual=run(['fat' if 'Fat24' in c['mangled'] else 'rogue',c['count']]).strip();assert actual==provider==c['host']==f"{c['count']} 0"
elif k=='scene_c2':
 for c in f:assert run([c['value']]).strip()==c['host']==f"{c['value']&0xffffffff} {c['dispatch']}"
elif k in ['alerts_book','alerts_page']:
 cases=f['originals'][0]['cases'];book=k=='alerts_book';payload=''.join(('0 ' if book else '')+(''.join('1' if x else '0' for x in c['roster']) or '-')+'\n' for c in cases);actual=run(text=payload).splitlines();expected=[]
 for c in cases:
  trace=[str(x) for x in c['trace'] if x!='parent_d2'];expected.append('|'.join(trace) if book else '|'.join(['0']+trace))
 assert actual==expected
elif k=='version_uart':assert run(text=''.join(c['input']+'\n' for c in f['cases'])).splitlines()==[c['output'] for c in f['cases']]
elif k=='diagnostics':
 cases=f['cases'];canonical=[c for c in cases if c['enabled']in[0,1]];output=run(text=''.join(' '.join(str(c[x]) for x in ['target','enabled','replace','secondary','budget'])+'\n' for c in canonical)).splitlines();assert [x.split()[1:] for x in output if x.startswith('TRACE')]==[c['expected'] for c in canonical]
 enc=json.loads(pathlib.Path(a.encoder).read_text())['encoder'];expected=[]
 for c in canonical:
  for e in c['expected']:
   if e.startswith(('a:','b:')):
    name,h=e.split(':');expected.append(name+':'+enc[h])
 assert [x.split()[1] for x in output if x.startswith('WIRE')]==expected
 for c in cases:
  if c['enabled']in[0,1]:continue
  other=next(x for x in canonical if all(x[z]==(1 if z=='enabled' else c[z]) for z in ['target','enabled','replace','secondary','budget']));normalized=[e[:8]+'01' if e.startswith(('a:4c0fff','b:4c0fff')) else e for e in c['expected']];assert normalized==other['expected']
elif k in ['preset_category','preset_handler']:
 for c in f:
  category='getCategory' in c['mangled']
  if category!=(k=='preset_category'):continue
  if category:
   provider=run(['provider',c['slot'],c['text']]).rstrip('\n');actual=run(['target',c['slot'],c['text']]).rstrip('\n');assert actual==c['host']==provider==c['provider']
  else:assert run([c['cold']]).strip()==c['host']==f"{c['cold']} 1 owner-preserved"
else:raise ValueError(k)
print(k,'bounded host/immutable native fixture comparison passed; no new native execution')
