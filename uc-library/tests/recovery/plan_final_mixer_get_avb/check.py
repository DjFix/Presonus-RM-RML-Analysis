"""Canonical executable replay only: no compilation, source lookup, native emulation or admission."""
import argparse,hashlib,json,os,pathlib,re,struct,subprocess,tempfile
p=argparse.ArgumentParser();p.add_argument('--executable',type=pathlib.Path,required=True);p.add_argument('--fixture',type=pathlib.Path,required=True);p.add_argument('--bindings',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
exe=a.executable.resolve(strict=True);fixture=a.fixture.resolve(strict=True);binding_path=a.bindings.resolve(strict=True);bindings=json.loads(binding_path.read_text());here=binding_path.parent
sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
assert sha(fixture)==bindings['fixture_sha256'],'Fixture drift'
assert sha(here/'Replay.cpp')==bindings['test_cpp_sha256'],'Test source drift'
for name,h in bindings.get('dependencies',{}).items():assert sha(here/name)==h,('Test dependency drift',name)
root=next(x for x in here.parents if (x/'uc-library/CMakeLists.txt').is_file());out=a.out.resolve();assert out.is_relative_to(root/'temp/test-work'),'Output must be in canonical project test scratch';out.mkdir(parents=True,exist_ok=True);run=pathlib.Path(tempfile.mkdtemp(prefix='run-',dir=out));env=dict(os.environ,TMPDIR=str(run),TMP=str(run),TEMP=str(run));logs=[]
def execute(args):
 folder=run/f'case-{len(logs):04}';folder.mkdir();child_env=dict(env,PRESONUS_REPLAY_ROOT=str(folder/'files'));argv=[str(exe),*map(str,args)];result=subprocess.run(argv,cwd=folder,env=child_env,capture_output=True,text=True,timeout=60);(folder/'stdout.log').write_text(result.stdout);(folder/'stderr.log').write_text(result.stderr);logs.append({'argv':argv,'cwd':str(folder),'returncode':result.returncode});assert result.returncode==0,(argv,result.stderr);return result.stdout
names={x['mangled'] for x in bindings['originals']};nm=subprocess.check_output(['nm','--defined-only','--format=posix',str(exe)],text=True);defined={x.split()[0] for x in nm.splitlines() if x.split()};assert names<=defined,names-defined
# Each executable calls original targets directly from its separately built test TU.
main=subprocess.check_output(['objdump','-d','--disassemble=main',str(exe)],text=True)
for name in names:assert re.search(r'<'+re.escape(name)+r'(?:\+0x[0-9a-f]+)?(?:@plt)?>',main),('Missing direct target call from main',name)
kind=bindings['group'];count=0
if kind=='mixer_get_avb':
 data=json.loads(fixture.read_text());expected=[c['portable_observation'] for c in data['cases']];assert expected==['absent','wrong-type','match'];assert execute([]).splitlines()==expected;count=3
elif kind=='panel_lifecycles':
 lines=fixture.read_text().splitlines();assert len(lines)==3072;output=execute([fixture]);assert 'PASS3072' in output;count=3072
elif kind=='panel_registrar_start':
 data=json.loads(fixture.read_text());assert len(data['cases'])==48
 for c in data['cases']:
  output=execute(c['args']);actual=output.split('TRACE_BEGIN\n')[1].split('TRACE_END\n')[0].splitlines();assert actual==c['trace'];count+=1
elif kind=='fx_preset_retained':
 data=json.loads(fixture.read_text());as_float=lambda v:struct.unpack('<f',struct.pack('<I',v))[0]
 for c in data['cases']:
  mode=c['kind'];i=c['input']
  if mode=='outer':
   args=['outer',i['count'],i['match'],i['null_source'],i['missing_front'],i['missing_base'],i.get('null_child',-1)];expected={'front':0,'base':0}
   for target,value,edit in c['sets']:
    if target in [1,3]:expected['front' if target==1 else 'base']=as_float(value)
  elif mode=='init' and i.get('capacity')==5 and i.get('grow'):
   args=['init',i['count']];expected={'count':c['recalls_count'],'selected':0 if c['first_child'] else -1,'labels':[e[1] for e in c['trace'] if e[0]=='construct'],'params':[{**{k:r[k] for k in ['type','tag','name','minimum','maximum','default']},'storable':int(bool(r['flags']&2))} for r in data['parameter_table']['records']] if i['count'] else []}
  elif mode=='store' and i['save'] in [0,1]:
   args=['store',1,i['save']];save=next(e for e in c['trace'] if e[0]=='save');expected={'result':c['result'],'loaded':as_float(c['values']['4']),'filter':int(save[1]),'refresh':sum(e[0]=='refresh' for e in c['trace'])}
  else:continue
  actual=json.loads(execute(args).splitlines()[-1]);assert actual==expected,(mode,i,actual,expected);count+=1
 assert count==80 and len(data['cases'])==94
else:raise ValueError(kind)
receipt={'passed':True,'group':kind,'cases':count,'executable':str(exe),'executable_sha256':sha(exe),'fixture_sha256':sha(fixture),'bindings_sha256':sha(binding_path),'commands':logs,'scope':bindings['validation_domain'],'limitations':bindings['limitations'],'native_executed':False,'readiness_admitted':False};(run/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps({'passed':True,'cases':count,'evidence':str(run)}))
