"""Finite five-identity source-port local visibility/entry proof, never admission.
Without --prefix: current build role/provider probes only. With --prefix: requires
byte-identical actual canonical installation, and records actual installed role
link/execution. No copies, symbol globalization, body recompilation or aliases.
"""
import argparse,hashlib,io,json,os,pathlib,re,shlex,subprocess,time
from elftools.elf.elffile import ELFFile
R=pathlib.Path.cwd();H=R/'uc-library/tests/recovery/mixer_local5';OWNER='uc-library/src/Presonus/Mixer/MixerComponentBase.cpp'
def h(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def ref(p):return {'path':str(pathlib.Path(p).resolve().relative_to(R)),'sha256':h(p)}
def put(p,d):pathlib.Path(p).write_text(json.dumps(d,indent=2)+'\n')
def freeze_integration_command_prefix(evidence,out):
 """Capture immutable actual ledger bytes before parent runner appends completion."""
 source=pathlib.Path(evidence)/'commands.json'
 raw=source.read_bytes();commands=json.loads(raw)
 assert isinstance(commands,list) and commands
 labels={c['label']:c for c in commands}
 assert len(labels)==len(commands), 'Duplicate integration phase'
 assert all(c['returncode']==0 for c in commands), 'Unsuccessful integration prefix'
 assert all(labels[k]['returncode']==0 for k in ['inventory','tests','seal','install'])
 destination=pathlib.Path(out)/'INTEGRATION-COMMAND-PREFIX.json'
 with destination.open('xb') as stream:stream.write(raw)
 assert destination.read_bytes()==raw
 return destination

def member(data,name):
 assert data[:8]==b'!<arch>\n';offset=8;strings=b'';out=[]
 while offset<len(data):
  hdr=data[offset:offset+60];assert len(hdr)==60 and hdr[58:]==b'`\n';size=int(hdr[48:58]);start=offset+60;body=data[start:start+size];raw=hdr[:16].decode().strip();n=raw.rstrip('/')
  if raw=='//':strings=body
  elif raw.startswith('/') and raw[1:].isdigit():n=strings[int(raw[1:]):].split(b'/\n',1)[0].decode()
  if n==name:out.append({'header_offset':offset,'payload_offset':start,'size':size,'sha256':hashlib.sha256(body).hexdigest(),'body':body})
  offset=start+size+(size%2)
 assert offset==len(data);return out

def assertions_explicitly_enabled(tokens):
 # GCC/Clang process -D/-U in argv order. Recognize joined and split forms.
 state = None
 index = 0
 while index < len(tokens):
  token = tokens[index]
  operation = None
  value = None
  if token in ('-D', '-U'):
   operation = token
   index += 1
   if index < len(tokens): value = tokens[index]
  elif token.startswith('-D') or token.startswith('-U'):
   operation, value = token[:2], token[2:]
  if value is not None and value.split('=', 1)[0] == 'NDEBUG':
   state = operation == '-U'
  index += 1
 return state is True

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=pathlib.Path,required=True);p.add_argument('--policy',type=pathlib.Path,required=True);p.add_argument('--prefix',type=pathlib.Path);p.add_argument('--integration-evidence',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--barrier-released',action='store_true',required=True);a=p.parse_args();B=a.build.resolve();O=a.out.resolve();P=a.prefix.resolve() if a.prefix else None
 assert B.is_relative_to(R) and O.is_relative_to(R) and (O.is_relative_to(R/'temp') or O.is_relative_to(R/'evidence/recovery')) and not O.exists();assert P is None or P.is_relative_to(R);O.mkdir();(O/'tmp').mkdir();os.environ.update({k:str(O/'tmp') for k in ['TMPDIR','TMP','TEMP']});commands=[]
 def run(argv,cwd=R):
  argv=list(map(str,argv));t=time.monotonic();q=subprocess.run(argv,cwd=cwd,text=True,capture_output=True);log=O/f'command-{len(commands):02}.log';log.write_text(q.stdout+q.stderr);commands.append({'argv':argv,'cwd':str(cwd),'returncode':q.returncode,'seconds':time.monotonic()-t,'log':ref(log)});put(O/'COMMANDS.json',commands);assert q.returncode==0,(argv,q.stderr[-3000:]);return q.stdout
 policy=json.loads(a.policy.resolve().read_text());context=json.loads((H/'targets.json').read_text());task={'targets':context['native_targets']};names={t['mangled'] for t in task['targets']};assert len(names)==5 and policy['exact_names']==sorted(names)
 for path,digest in policy['bindings'].items():assert h(R/path)==digest,path
 assert policy['owner']==OWNER and policy['original_global_export_equivalence'] is False
 frozen={str(R/OWNER):h(R/OWNER),str(R/'uc-library/include/presonus/mixer/MixerComponentBase.hpp'):h(R/'uc-library/include/presonus/mixer/MixerComponentBase.hpp')}
 for f in ['targets.json','native-observations.json','Replay.cpp','QueueReplay.cpp'] :frozen[str(H/f)]=h(H/f)
 frozen[str(pathlib.Path(__file__))]=h(pathlib.Path(__file__))
 # Original ranges and bindings remain five independent identities.
 native=[]
 for t in context['native_targets']:
  n=t['native_range'];path=R/n['path'];data=path.read_bytes();assert h(path)==n['sha256'];ef=ELFFile(io.BytesIO(data));syms=ef.get_section_by_name('.symtab').get_symbol_by_name(t['mangled']);assert len(syms)==1;s=syms[0];sec=ef.get_section(s['st_shndx']);offset=sec['sh_offset']+s['st_value']-sec['sh_addr'];assert (s['st_value'],s['st_size'],s['st_info']['bind'])==(n['address'],n['size'],t['original_binding']);assert offset==n['file_offset'];assert hashlib.sha256(data[offset:offset+s['st_size']]).hexdigest()==n['range_sha256'];native.append(t)
 native_inputs=[ref(H/'native-observations.json')];frozen[str(H/'native-observations.json')]=h(H/'native-observations.json');frozen[str(a.policy.resolve())]=h(a.policy.resolve())
 for t in native:frozen[str(R/t['native_range']['path'])]=t['native_range']['sha256']
 original_result=json.loads((H/'native-observations.json').read_text());native_observations=[x for x in original_result['native_variants'] if x['mangled'] in names];assert len(native_observations)==20
 rows=json.loads((B/'compile_commands.json').read_text());owner=[x for x in rows if pathlib.Path(x['file']).resolve()==R/OWNER];assert len(owner)==1;owner=owner[0];obj=(pathlib.Path(owner['directory'])/owner['output']).resolve();assert 'presonus_rm_objects.dir' in str(obj);objhash=h(obj);frozen[str(obj)]=objhash;frozen[str(B/'compile_commands.json')]=h(B/'compile_commands.json')
 ef=ELFFile(io.BytesIO(obj.read_bytes()));syms={s.name:s for s in ef.get_section_by_name('.symtab').iter_symbols() if s.name in names};assert set(syms)==names
 symbols={}
 for n,s in syms.items():assert s['st_info']['bind']=='STB_LOCAL' and s['st_info']['type']=='STT_FUNC' and isinstance(s['st_shndx'],int) and s['st_size']>0;symbols[n]={'value':s['st_value'],'size':s['st_size'],'section':s['st_shndx'],'binding':s['st_info']['bind']}
 taskbase=next(n[:-4] for n in names if 'SaveSceneTaskD0Ev' in n);d1=next(n for n in names if 'SaveSceneTaskD1Ev' in n);d2=next(n for n in names if 'SaveSceneTaskD2Ev' in n);assert (symbols[d1]['value'],symbols[d1]['section'])==(symbols[d2]['value'],symbols[d2]['section'])
 compile_tokens=shlex.split(next(x for x in rows if x['file'].endswith('/mixerbase_exact_variants/Host.cpp'))['command']);ci=compile_tokens.index('-o');compile_flags=compile_tokens[:ci];assert assertions_explicitly_enabled(compile_flags), 'Replay requires effective final -UNDEBUG';compile_flags += ['-MD']
 if P:
  assert a.integration_evidence is not None, 'Installed role requires actual canonical integration/install evidence'
  E=a.integration_evidence.resolve();labels={x['label']:x for x in json.loads((E/'commands.json').read_text())};assert all(labels[k]['returncode']==0 for k in ['inventory','tests','seal','install']);assert labels['install']['argv'][labels['install']['argv'].index('--prefix')+1]==str(P);integration=json.loads((E/'validation.json').read_text());assert integration['ctest_passed'] is True and (E/'validation.json').read_bytes()==(R/'uc-library/validation/integration.json').read_bytes()
  integration_command_prefix=freeze_integration_command_prefix(E,O);frozen[str(integration_command_prefix)]=h(integration_command_prefix);frozen[str(E/'validation.json')]=h(E/'validation.json');frozen[str(R/'uc-library/validation/integration.json')]=h(R/'uc-library/validation/integration.json')
  replacements={str(R/'uc-library/include'):str(P/'include'),str(B/'upstream-core/sdk/include/presonus-core-5'):str(P/'include/presonus-core-5'),str(B/'upstream-core/sdk/include/presonus-core-codecs'):str(P/'include/presonus-core-codecs')}
  compile_flags=[next((t.replace(src,dst) for src,dst in replacements.items() if src in t),t) for t in compile_flags]
 compiler={'path':str(pathlib.Path(compile_flags[0]).resolve()),'sha256':h(pathlib.Path(compile_flags[0]).resolve()),'version':subprocess.check_output([compile_flags[0],'--version'],text=True)}
 frozen[str(pathlib.Path(compile_flags[0]).resolve())]=h(pathlib.Path(compile_flags[0]).resolve())
 # Parse the exact real canonical link dependency order; replace only owned probe,
 # explicit role archive, map and output. No production source enters compilation.
 linkfile=B/'tests/recovery/mixerbase_exact_variants/CMakeFiles/mixerbase_exact_variants.dir/link.txt';tokens=shlex.split(linkfile.read_text());cwd=pathlib.Path(next(x for x in rows if x['file'].endswith('/mixerbase_exact_variants/Host.cpp'))['directory'])
 role_results=[]
 for role in ['presonus_uc','presonus_rm_components']:
  archive=(P/'lib'/('lib'+role+'.a')) if P else B/('lib'+role+'.a');assert archive.is_file();assert h(archive)==h(B/archive.name)
  if P:assert P.is_dir()
  frozen[str(archive)]=h(archive);found=member(archive.read_bytes(),obj.name);assert sum(x['sha256']==objhash for x in found)==1;rd=O/role;rd.mkdir();products=[];role_receipts=[]
  for probe in ['Replay','QueueReplay']:
   src=H/(probe+'.cpp');po=rd/(probe+'.o');dep=rd/(probe+'.d');exe=rd/probe;mapping=rd/(probe+'.map');run([*compile_flags,'-MF',dep,'-c',src,'-o',po])
   probe_symbols={s.name for s in ELFFile(io.BytesIO(po.read_bytes())).get_section_by_name('.symtab').iter_symbols() if s['st_shndx']!='SHN_UNDEF'};assert not (probe_symbols & names),'Replay must not define any target body or target alias'
   argv=[];skip=False
   for i,t in enumerate(tokens):
    if skip:skip=False;continue
    if t=='-o':argv.extend(['-o',str(exe)]);skip=True;continue
    if 'mixerbase_exact_variants.dir/Host.cpp.o' in t:argv.append(str(po));continue
    if t.startswith('-Wl,--dependency-file='):continue
    if t.endswith('libpresonus_rm_components.a'):argv.append(str(archive));continue
    if t.startswith('-') or pathlib.Path(t).is_absolute():argv.append(t);continue
    f=(cwd/t).resolve();assert f.is_file(),f
    if P and f.name in ['libcorelib.a','libpresonus_core_allocator.a','libpresonus_png.a','libpresonus_zlib.a','libpresonus_private_glibc29.a']:
     installed=P/'lib'/f.name;assert installed.is_file() and h(installed)==h(f);f=installed
    argv.append(str(f))
   argv.append('-Wl,-Map='+str(mapping));run(argv)
   elf=ELFFile(io.BytesIO(exe.read_bytes()));table=elf.get_section_by_name('.symtab');entries={s.name:s for s in table.iter_symbols() if s.name in names};assert set(entries)==names and all(s['st_info']['bind']=='STB_LOCAL' for s in entries.values());text=mapping.read_text();assert str(archive)+'('+obj.name+')' in text;assert str(H/'Replay.cpp') not in text and str(H/'QueueReplay.cpp') not in text
   # System-header closure captured; fail on missing input.
   dependencies={}
   for word in re.findall(r'(?:\\.|[^\s])+',dep.read_text().replace('\\\n',' ').split(':',1)[1]):
    f=pathlib.Path(word.replace('\\ ',' '));f=f if f.is_absolute() else R/f;assert f.is_file(),f;dependencies[str(f.resolve())]=h(f);frozen[str(f.resolve())]=h(f)
    if P:assert not f.resolve().is_relative_to(R/'uc-library/include') and not f.resolve().is_relative_to(B/'upstream-core/sdk/include'),'Installed consumer must use installed public/provider headers'
   products.append({'probe':probe,'source':ref(src),'object':ref(po),'executable':ref(exe),'map':ref(mapping),'dependencies':dependencies,'exact_entries':{n:{'value':s['st_value'],'size':s['st_size'],'binding':s['st_info']['bind']} for n,s in entries.items()}})
   selected=names if probe=='Replay' else {next(n for n in names if 'SaveSceneTaskD0Ev' in n)}
   for index,n in enumerate(sorted(selected)):
    work=rd/(probe+'-'+str(index));work.mkdir();(work/'local').mkdir();kind='task' if 'SaveSceneTask' in n else ('preset' if 'StorageCompletionHandler' in n else 'handler');output=run([exe,kind,format(entries[n]['st_value'],'x'),int(n.endswith('D0Ev'))],work);observation=json.loads(output);assert (observation.get('target_executed') is True if probe=='Replay' else observation.get('production_queue') is True)
    if probe=='QueueReplay':assert observation['task_actual_frees']==1 and json.loads((work/'local/result.scene').read_text())=={'gain':'stored'}
    else:assert observation['delete_during_variant']==int(n.endswith('D0Ev'))
    role_receipts.append({'original':n,'probe':probe,'typed_receiver':'Core::Portable::BackgroundTask*' if kind=='task' else 'Core::Portable::FileIOCompletionHandler*','exact_local_entry_value':entries[n]['st_value'],'observation':observation,'work_directory':str(work.relative_to(R))})
  role_results.append({'target':role,'archive':ref(archive),'actual_owning_member':{'name':obj.name,'object':ref(obj),'source':ref(R/OWNER),'occurrences':[{k:v for k,v in x.items() if k!='body'} for x in found]},'products':products,'executions':role_receipts,'installed_role_execution':P is not None})
 # Freeze every actually linked static/shared input with exact argv resolution.
 for c in commands:
  for v in c['argv']:
   f=pathlib.Path(v)
   if f.is_absolute() and f.is_file() and (f.suffix=='.a' or '.so' in f.name) and not f.is_relative_to(O):frozen[str(f)]=h(f)
 assert all(h(p)==digest for p,digest in frozen.items()),'Input drift during proof'
 put(O/'RESULT.json',{'passed':True,'scope':'actual-installed-role-proof' if P else 'current-build-role-source-provider-probe-only-NOT-installed','exact_names':sorted(names),'nativeLOCAL2':[t['mangled'] for t in native if t['original_binding']=='STB_LOCAL'],'nativeGLOBAL3_source_portLOCAL':[t['mangled'] for t in native if t['original_binding']=='STB_GLOBAL'],'originals':native,'historical_native':native_inputs,'historical_native_observation_count':len(native_observations),'compiler':compiler,'policy':ref(a.policy.resolve()),'integration_evidence':str(a.integration_evidence) if a.integration_evidence else None,'production_owner_compile':owner,'production_object':ref(obj),'production_symbols':symbols,'native_D1_D2_ranges_distinct':True,'portable_D1_D2_alias_recorded':True,'roles':role_results,'bindings':{str(pathlib.Path(p).relative_to(R)) if pathlib.Path(p).is_relative_to(R) else p:digest for p,digest in frozen.items()},'commands':ref(O/'COMMANDS.json'),'producer':ref(pathlib.Path(__file__)),'readiness_admitted':False,'original_export_equivalence':False,'ARM_ABI_or_hardware_claim':False})
 print(O/'RESULT.json')
if __name__=='__main__':main()
