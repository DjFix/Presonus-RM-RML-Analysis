"""Original GPIO+authorized pin/Control instructions, real redirected stdio bridges.
No firmware libc/Core body, device, dynamic-loader or ARM ABI claim.
"""
import ctypes, hashlib, json
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_PROT_ALL
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC
import argparse, os, subprocess, tempfile, time
from compare import compare_observations
HERE=Path(__file__).resolve().parent
root=next(p for p in HERE.parents if (p/'uc-library/CMakeLists.txt').is_file())
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--executable', type=Path, required=True, help='Externally built canonical lifecycle executable; runner never compiles')
parser.add_argument('--out', type=Path, required=True, help='Project-local retained evidence root')
args=parser.parse_args()
executable=args.executable.resolve(strict=True)
output_root=args.out.resolve();output_root.mkdir(parents=True,exist_ok=True)
assert output_root.is_relative_to(root), 'Evidence must stay inside the project'
out=Path(tempfile.mkdtemp(prefix='run-', dir=output_root))
started=time.monotonic()
binding_path=HERE/'targets.json'
bindings=json.loads(binding_path.read_text())
a1=bindings['expansion01'];a2=bindings['expansion02'];rows=bindings['original_targets']
(out/'targets.json').write_bytes(binding_path.read_bytes())
hashb=lambda b:hashlib.sha256(b).hexdigest()
verified=[];apps={}
for role in ['client','server']:
 targets=[r for r in rows if r['role']==role];path=root/targets[0]['input_elf'];data=path.read_bytes();assert hashb(data)==targets[0]['original_elf_sha256']
 with path.open('rb') as f:
  e=ELFFile(f);segments=[(s['p_vaddr'],s['p_memsz'],s.data()) for s in e.iter_segments() if s['p_type']=='PT_LOAD'];symbols={s.name:s['st_value'] for s in e.get_section_by_name('.symtab').iter_symbols()}
  for target in targets:
   section=e.get_section(target['section_index']);offset=section['sh_offset']+target['address']-section['sh_addr'];body=data[offset:offset+target['size']];assert offset==target['file_offset'] and hashb(body)==target['bytes_sha256']
  for b in a2['app_bodies']+[x for x in a1['app_bodies'] if x['role']==role]:
   if b['role']!=role:continue
   section=next(s for s in e.iter_sections() if s['sh_addr']<=b['address']<s['sh_addr']+s['sh_size']);offset=section['sh_offset']+b['address']-section['sh_addr'];body=data[offset:offset+b['size']];assert offset==b['file_offset'] and hashb(body)==b['raw_sha256'] ;verified.append(b)
 provider=next(x for x in a1['allocator_providers'] if x['role']==role);lib=root/provider['provider_path'];assert hashb(lib.read_bytes())==provider['provider_sha256']
 with lib.open('rb') as f:ls=[(s['p_vaddr']+0x40000000,s['p_memsz'],s.data()) for s in ELFFile(f).iter_segments() if s['p_type']=='PT_LOAD']
 ctrl=next(x for x in a1['app_bodies'] if x['role']==role)
 apps[role]={'data':data,'targets':targets,'segments':segments+ls,'symbols':symbols,'control':ctrl,'provider':provider,'pin':[x for x in a2['app_bodies'] if x['role']==role]}
(out/'VERIFIED-RANGES.json').write_text(json.dumps(verified,indent=2)+'\n')
libc=ctypes.CDLL(None)
def bind(name,ret,args):
 f=getattr(libc,name);f.restype=ret;f.argtypes=args;return f
vp=ctypes.c_void_p;ci=ctypes.c_int;sz=ctypes.c_size_t;cp=ctypes.c_char_p
fopen=bind('fopen',vp,[cp,cp]);fclose=bind('fclose',ci,[vp]);fprintf=bind('fprintf',ci,[vp,cp]);sprintf=bind('sprintf',ci,[vp,cp]);fwrite=bind('fwrite',sz,[vp,sz,sz,vp]);setvbuf=bind('setvbuf',ci,[vp,vp,ci,sz]);rewind=bind('rewind',None,[vp]);fflush=bind('fflush',ci,[vp]);fgetc=bind('fgetc',ci,[vp]);free=bind('free',None,[vp]);posix=bind('posix_memalign',ci,[ctypes.POINTER(vp),sz,sz])
results=[]
for role,app in apps.items():
 for ctor in [r for r in app['targets'] if 'C1E' in r['mangled'] or 'C2E' in r['mangled']]:
  for dtor in [r for r in app['targets'] if 'D0E' in r['mangled'] or 'D1E' in r['mangled']]:
   for bits in range(8):
    directory=out/('native-files-'+role);directory.mkdir(exist_ok=True);(directory/'value').write_text('1' if bits&4 else '0')
    u=Uc(UC_ARCH_ARM,UC_MODE_ARM);mapped=set()
    for address,size,data in app['segments']:
     for page in range(address&~4095,(address+size+4095)&~4095,4096):
      if page not in mapped:u.mem_map(page,4096);mapped.add(page)
     u.mem_write(address,data)
    host=vp();assert posix(ctypes.byref(host),4096,4096)==0;ctypes.memset(host,0,4096)
    obj=0x10000000;stop=0x30000000;bridge=stop+4096;stack=0x20008000
    u.mem_map_ptr(obj,4096,UC_PROT_ALL,host.value);u.mem_map(0x20000000,0x10000);u.mem_map(stop,8192);u.mem_write(0x40000000+0xaa540,bridge.to_bytes(4,'little'))
    sy=app['symbols'];ctrl=app['control'];pinb=app['pin'];allowed=app['targets']+pinb+[ctrl];calls=[];handles={};files=[];removes=[];frees=[];provider_pcs=[];phase='constructor'
    stdio={v:k.split('@')[0] for k,v in sy.items() if k.split('@')[0] in ['fopen','fprintf','fclose','sprintf','fwrite','setvbuf','rewind','fflush','fgetc']}
    core_remove=sy['_ZN4Core8Portable9Parameter14removeObserverEPNS0_14IParamObserverE'];control_ctor=sy['_ZN8Presonus5Panel7ControlC2Ei'];delete=next(x['target_address'] for x in dtor['direct_same_elf_relationships'] if any(s.startswith('_ZdlPv') for s in x['target_original_symbols'])) if 'D0E' in dtor['mangled'] else None
    entries={x['address']:x['mangled'] for x in allowed};timers=int.from_bytes(app['data'][ctrl['file_offset']+0xd8:ctrl['file_offset']+0xdc],'little');u.mem_write(timers+8,bytes(4))
    def string(a):return bytes(u.mem_read(a,256)).split(b'\0')[0]
    def ret(v=0):u.reg_write(UC_ARM_REG_R0,int(v)&0xffffffff);u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    def hook(cpu,pc,size,unused):
     nonlocal_placeholder=None
     regs=[cpu.reg_read(x) for x in [UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3]];a,b,c,d=regs
     if pc==stop:cpu.emu_stop();return
     if pc==control_ctor:calls.append({'phase':phase,'name':'Control.C2','args':regs,'boundary':True});ret();return
     if pc==core_remove:removes.append([a,b]);calls.append({'phase':phase,'name':'Core.removeObserver','args':[a,b],'boundary':True});ret();return
     if pc==delete:assert a==obj;cpu.reg_write(UC_ARM_REG_PC,0x40000000+0x88af4);return
     if pc==bridge:
      assert a==obj and not handles and len(removes)==3 and not frees;frees.append({'operation':'actual host libc.free','address':obj});free(host);cpu.mem_unmap(obj,4096);ret();return
     if pc in stdio:
      name=stdio[pc];event={'phase':phase,'name':name,'args':regs}
      if name=='fopen':
       path=string(a);mode=string(b);assert path.startswith(b'/sys/class/gpio/')
       leaf='export' if path.endswith(b'/export') else 'direction' if path.endswith(b'/direction') else 'value';assert leaf!='value' or path.endswith(b'/value')
       actual=fopen(str(directory/leaf).encode(),mode);assert actual;handle=0x50000000+len(files)*64;files.append(handle);handles[handle]=actual;event.update({'requested_path':path.decode(),'redirected_path':str(directory/leaf),'mode':mode.decode()});value=handle
      elif name=='fprintf':assert string(b)==b'%d';value=fprintf(handles[a],string(b),ci(c));assert value>0
      elif name=='fclose':value=fclose(handles.pop(a));assert value==0
      elif name=='sprintf':
       fmt=string(b);assert fmt in [b'/sys/class/gpio/gpio%d/direction',b'/sys/class/gpio/gpio%d/value'];buf=ctypes.create_string_buffer(256);value=sprintf(buf,fmt,ci(c));assert 0<=value<256;cpu.mem_write(a,buf.raw[:value+1]);event['formatted']=buf.value.decode()
      elif name=='fwrite':buf=ctypes.create_string_buffer(bytes(cpu.mem_read(a,b*c)));value=fwrite(buf,b,c,handles[d]);assert value==c
      elif name=='setvbuf':assert b==0 and c==2 and d==0;value=setvbuf(handles[a],None,c,d);assert value==0
      elif name=='rewind':rewind(handles[a]);value=0
      elif name=='fflush':value=fflush(handles[a]);assert value==0
      elif name=='fgetc':value=fgetc(handles[a]);event['sample']=value;assert value in [48,49]
      calls.append(event);ret(value);return
     if pc in entries:calls.append({'phase':phase,'name':entries[pc],'args':regs,'native_body':True})
     if 0x40000000<=pc<0x50000000:assert pc-0x40000000 in [0x88af4,0x88af8,0x88afc,0x3e514,0x3e518,0x3e51c];provider_pcs.append(pc-0x40000000);return
     assert any(x['address']<=pc<x['address']+x['size'] for x in allowed),hex(pc)
    u.hook_add(UC_HOOK_CODE,hook)
    u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_R1,7);u.reg_write(UC_ARM_REG_R2,99);u.reg_write(UC_ARM_REG_R3,bits&1);u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,stop);u.mem_write(stack,((bits>>1)&1).to_bytes(4,'little'));u.emu_start(ctor['address'],stop+4,count=4000);assert u.reg_read(UC_ARM_REG_PC)==stop
    pin=obj+0x20;state={str(x):int.from_bytes(u.mem_read(pin+x,4),'little') for x in [4,8,12,16,20]};assert state['4']==99 and state['8']==0 and state['16']==int(bool(bits&4)) and state['20']==obj+0x1c and state['12'] in handles;assert bytes(u.mem_read(obj+0x38,2))==bytes([bits&1,(bits>>1)&1]);assert len(handles)==1
    io_ctor=[x['name'] for x in calls if x['phase']=='constructor' and x['name'] in stdio.values()];assert io_ctor==['fopen','fprintf','fclose','sprintf','fopen','fwrite','fclose','sprintf','fopen','setvbuf','rewind','fflush','fgetc'],io_ctor
    for offset in [8,12,16]:u.mem_write(obj+offset,(obj+0x100+offset).to_bytes(4,'little'))
    phase='destructor';u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,stop);u.emu_start(dtor['address'],stop+4,count=4000);assert u.reg_read(UC_ARM_REG_PC)==stop and not handles and removes==[[obj+0x100+x,obj] for x in [8,12,16]] and len(frees)==int('D0E' in dtor['mangled'])
    assert [x['name'] for x in calls if x['phase']=='destructor' and x['name'] in stdio.values()]==['fclose']
    if not frees:free(host)
    results.append({'role':role,'elf_sha256':ctor['original_elf_sha256'],'ctor':ctor['mangled'],'ctor_range_sha256':ctor['bytes_sha256'],'dtor':dtor['mangled'],'dtor_range_sha256':dtor['bytes_sha256'],'flags_sample':bits,'calls':calls,'native_pin_state_after_constructor':state,'actual_free_during_dtor':frees,'provider_pcs':provider_pcs,'provider_path':app['provider']['provider_path']})
(out/'RESULT.json').write_text(json.dumps({'status':'PASS','cases':len(results),'original_target_identities':8,'dependency_ranges_verified':len(verified),'observations':results,'scope':'Original app GPIO + authorized InputPin + Control D2 normal instructions. Real host stdio through explicit handles and project-local path redirection; original libc/Core bodies excluded. Actual per-role shipped delete instructions bridge to actual host libc free. Control C2 remains captured boundary; no firmware loader/native libc/ARM layout/hardware/exception/failure/timer claim.'},indent=2)+'\n')
native=json.loads((out/'RESULT.json').read_text())
exe_before=hashb(executable.read_bytes())
hostdir=out/'host-files';hostdir.mkdir()
command=[str(executable),str(hostdir)]
process=subprocess.run(command,cwd=out,text=True,capture_output=True,env=dict(os.environ,TMPDIR=str(out)))
(out/'host.stdout').write_text(process.stdout);(out/'host.stderr').write_text(process.stderr)
(out/'host-command.json').write_text(json.dumps({'argv':command,'cwd':str(out),'returncode':process.returncode,'executable_sha256':exe_before},indent=2)+'\n')
process.check_returncode()
assert hashb(executable.read_bytes())==exe_before, 'Host executable changed during replay'
host=[json.loads(line) for line in process.stdout.splitlines() if line.startswith('{')]
matched=compare_observations(native,host,bindings)
matched.update({'host_executable':str(executable),'host_executable_sha256':exe_before,'wall_seconds':time.monotonic()-started,'source_sha256':{p.name:hashb(p.read_bytes()) for p in [HERE/'run.py',HERE/'compare.py',HERE/'Replay.cpp',binding_path]},'evidence':str(out),'exclusions':bindings['scope']})
(out/'MATCHES.json').write_text(json.dumps(matched,indent=2)+'\n')
print(json.dumps({'passed':True,'native_cases':64,'host_cases':48,'comparisons':len(matched['comparisons']),'evidence':str(out)}))
