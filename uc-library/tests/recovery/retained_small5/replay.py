"""Maintained explicit-executable fixture adapter for retained small5 integrations."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,tempfile
p=argparse.ArgumentParser();p.add_argument('--group',choices=['focus','release','filter','reverb'],required=True);p.add_argument('--executable',required=True);p.add_argument('--fixture',required=True);p.add_argument('--fixture-sha',required=True);p.add_argument('--out',required=True);a=p.parse_args();R=Path.cwd();base=Path(a.out).resolve();assert base.is_relative_to(R/'temp');base.mkdir(exist_ok=True,parents=True);O=Path(tempfile.mkdtemp(prefix=a.group+'-',dir=base));env={**os.environ,'TMPDIR':str(O),'TMP':str(O),'TEMP':str(O),'PYTHONDONTWRITEBYTECODE':'1','LD_LIBRARY_PATH':str(R/'temp/core-upstream/external-dev/usr/lib/x86_64-linux-gnu')};fixture=Path(a.fixture);assert hashlib.sha256(fixture.read_bytes()).hexdigest()==a.fixture_sha;facts=json.loads(fixture.read_text());commands=[]
def run(arguments,label):
 argv=[str(Path(a.executable).resolve()),*map(str,arguments)];q=subprocess.run(argv,cwd=R,env=env,capture_output=True,text=True,timeout=120);commands.append(dict(argv=argv,returncode=q.returncode));(O/(label+'.stdout')).write_text(q.stdout);(O/(label+'.stderr')).write_text(q.stderr);assert q.returncode==0,(label,q.stderr);return q.stdout
if a.group=='focus':
 assert facts['target']['mangled'].startswith('_ZN8Presonus13FocusRestorer10FindFilterC')
 assert run([],'portable')=='2 constructor overloads across 2 live views and 2 snapshots\n';count=1
elif a.group=='release':
 assert facts['elf_sha256']=='9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07';count=0
 for case in facts['cases']:
  assert case['mixer_unchanged'];route='secondary' if case['secondary'] else 'direct'
  for kind in ['concrete','derived'] if case['nonnull'] else ['null']:
   assert run([route,kind],'portable-'+str(count)).strip().split()==[route,kind,str(int(case['allocation_unmapped']))];count+=1
elif a.group=='filter':
 lines=run([],'portable').splitlines();observed=[json.loads(line) for line in lines[:-1]];identities=[];expected=[]
 for case in facts['success']['cases']:
  if case['result'] not in identities:identities.append(case['result'])
  selector=case['selector'];tag,index=case['words'][1:3];predicate=[]
  if selector in [1,2,3,8,0xffffffff]:
   signed=index if index<0x80000000 else index-0x100000000;predicate=[int(t==tag and (signed<0 or ch==signed)) for ch in [0,1] for t in [18,2]]
  expected.append(dict(identity=identities.index(case['result']),capture=[e[2] for e in case['events'] if e[0]=='parameter'],refresh=sum(e[0]=='refresh' for e in case['events']),predicate=predicate,target=(int(case['words'][1]!=0) if selector==4 else -1)))
 assert observed==expected;count=len(observed)
else:
 assert facts['original']['mangled']=='_ZN8Presonus3Dsp18SLReverbController9doUpdatesEv';count=0
 for case in facts['cases']:
  expected=[word for event in case['events'] for word in (event['payload'],event['state'])]+[case['output']]
  for kind in ['owned','borrowed']:
   assert run([case['input'],case['channel'],'target' if case['target'] else 'unbound',case['repeat'],kind],'portable-'+str(count)).splitlines()==expected,(case['id'],kind);count+=1
receipt={'passed':True,'group':a.group,'scenarios':count,'executable':str(Path(a.executable).resolve()),'executable_sha256':hashlib.sha256(Path(a.executable).read_bytes()).hexdigest(),'fixture_sha256':a.fixture_sha,'commands':commands,'domain':'Bounded retained original/provider observations only; no ARM ABI, return declaration, hardware or admission credit.'};(O/'replay.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps({'passed':True,'receipt':str(O/'replay.json')}))
