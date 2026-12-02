"""Bounded original-ARM variants and actual current host bodies; no admission."""
import argparse, ctypes, hashlib, json, os, subprocess, tempfile
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_PROT_ALL
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'uc-library/CMakeLists.txt').is_file())
parser=argparse.ArgumentParser()
parser.add_argument('--executable',type=Path,required=True,help='Canonical externally built PIE host target; never compiled by this runner')
parser.add_argument('--out',type=Path,required=True,help='Project-local root for preserved per-run evidence')
args=parser.parse_args()
EXE=args.executable.resolve(strict=True)
output_root=args.out.resolve();output_root.mkdir(parents=True,exist_ok=True)
assert output_root.is_relative_to(ROOT), 'Evidence output must remain inside this project'
OUT=Path(tempfile.mkdtemp(prefix='run-',dir=output_root))
APP=ROOT/'rootfs/RML16AI_Rack_13731/home/root/mixer'
LIB=ROOT/'rootfs/RML16AI_Rack_13731/usr/lib/libstdc++.so.6.0.10'
hashfile=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert hashfile(APP)=='9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
assert hashfile(LIB)=='c523a78aa347276b59ae9b373a15a79fa623b84574a67739475aa2ea44a66cf3'
targets=json.loads((HERE/'targets.json').read_text())
commands=[]
(OUT/'local').mkdir(exist_ok=True)
def run(argv,cwd=ROOT):
 commands.append({'argv':list(map(str,argv)),'cwd':str(cwd)})
 p=subprocess.run(list(map(str,argv)),cwd=cwd,text=True,capture_output=True,env=dict(os.environ,TMPDIR=str(OUT)))
 (OUT/f'command-{len(commands):02}.log').write_text(p.stdout+p.stderr)
 p.check_returncode();return p.stdout
nm=run(['nm','--defined-only',EXE]);(OUT/'host-symbols.txt').write_text(nm)
# Verify every original independently using section-relative ELF mapping.
native_ranges=[]
with APP.open('rb') as stream:
 elf=ELFFile(stream);symbols=elf.get_section_by_name('.symtab')
 for target in targets:
  rows=symbols.get_symbol_by_name(target['mangled']);assert rows and len(rows)==1
  symbol=rows[0];section=elf.get_section(symbol['st_shndx'])
  assert (symbol['st_value'],symbol['st_size'],symbol['st_shndx'])==(target['address'],target['size'],int(target['section_json']))
  offset=section['sh_offset']+symbol['st_value']-section['sh_addr']
  stream.seek(offset);body=stream.read(symbol['st_size']);assert len(body)==symbol['st_size']
  native_ranges.append({'elf':target['elf'],'mangled':target['mangled'],'address':symbol['st_value'],'size':symbol['st_size'],'section':section.name,'file_offset':offset,'sha256':hashlib.sha256(body).hexdigest()})
def host_run(kind,offset,deleting):
 directory=OUT/('host-'+str(len(host)))
 directory.mkdir();(directory/'local').mkdir()
 result=json.loads(run([EXE,kind,offset,deleting],directory))
 return result,directory
libc=ctypes.CDLL(None);libc.posix_memalign.argtypes=[ctypes.POINTER(ctypes.c_void_p),ctypes.c_size_t,ctypes.c_size_t];libc.free.argtypes=[ctypes.c_void_p]
def load(u,p,base=0):
 with p.open('rb') as f:
  for s in ELFFile(f).iter_segments():
   if s['p_type']=='PT_LOAD':u.mem_write(base+s['p_vaddr'],s.data())
def word(u,a,v):u.mem_write(a,int(v).to_bytes(4,'little'))
def text(u,a):return bytes(u.mem_read(a,256)).split(b'\0')[0].decode()
native=[];host=[]
for t in targets:
 name=t['mangled']
 if '19onSaveFileCompleted' in name or '4workEv' in name:continue
 deleting='D0Ev' in name
 for pattern in [0,85,170,255]:
  u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x1800000);u.mem_map(0x1900000,0x100000);u.mem_map(0x2000000,0x200000);load(u,APP);load(u,LIB,0x2000000)
  ptr=ctypes.c_void_p();assert libc.posix_memalign(ctypes.byref(ptr),4096,4096)==0
  ctypes.memset(ptr,pattern,4096);obj=0x1800000;stop=0x1901000;bridge=0x1902000
  u.mem_map_ptr(obj,4096,UC_PROT_ALL,ptr.value);word(u,0x2000000+0xaa540,bridge)
  writes=[];freed=[];provider=[]
  def onwrite(uc,access,a,size,value,data):
   if obj<=a<obj+4096: assert a+size<=obj+4;writes.append([a-obj,size,value])
  def oncode(uc,a,size,data):
   if a==0xac10:uc.reg_write(UC_ARM_REG_PC,0x2000000+0x88af4)
   elif a in [0x2000000+x for x in [0x88af4,0x88af8,0x88afc,0x3e514,0x3e518,0x3e51c]]:provider.append(hex(a-0x2000000))
   elif a==bridge:
    assert uc.reg_read(UC_ARM_REG_R0)==obj
    freed.append(int.from_bytes(u.mem_read(obj,4),'little'));libc.free(ptr);u.mem_unmap(obj,4096);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
  u.hook_add(UC_HOOK_MEM_WRITE,onwrite);u.hook_add(UC_HOOK_CODE,oncode)
  u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_SP,0x19f0000);u.reg_write(UC_ARM_REG_LR,stop);u.emu_start(t['address'],stop,count=100)
  assert u.reg_read(UC_ARM_REG_PC)==stop and len(writes)==1 and len(freed)==int(deleting)
  if not deleting:libc.free(ptr)
  native.append({'elf':t['elf'],'mangled':name,'pattern':pattern,'object_writes':writes,'real_free_during_variant':len(freed),'provider_instructions':provider})
 offset=next(x.split()[0] for x in nm.splitlines() if x.split()[-1]==name)
 kind='task' if 'SaveSceneTask' in name else ('preset' if 'StorageCompletionHandler' in name else 'handler')
 result,directory=host_run(kind,offset,int(deleting))
 host.append({'mangled':name,'result':result,'work_dir':str(directory)})
for t in targets:
 name=t['mangled']
 if '19onSaveFileCompleted' not in name and '4workEv' not in name:continue
 offset=next(x.split()[0] for x in nm.splitlines() if x.split()[-1]==name)
 kind='work' if '4workEv' in name else 'callback'
 result,directory=host_run(kind,offset,0)
 host.append({'mangled':name,'result':result,'work_dir':str(directory)})
 assert json.loads((directory/'local/result.scene').read_text())=={'gain':'stored'}
# Independent original work body: all Core calls are explicit capture bridges.
# This records app instruction ordering/flags, never Core behavior equivalence.
work=next(t for t in targets if '4workEv' in t['mangled'])
work_cases=[]
for flags in [0,1,7,0xffffffff]:
 u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x1000000);load(u,APP);obj=0x900000;params=0x910000;vtable=0x920000;savebridge=0xb01000;stop=0xb00000
 word(u,obj+0x10,params);word(u,obj+0x214,flags);u.mem_write(obj+0x14,b'result.scene\0');word(u,params,vtable);word(u,vtable+0x24,savebridge)
 events=[]
 def hook(uc,pc,size,data):
  a=uc.reg_read(UC_ARM_REG_R0);b=uc.reg_read(UC_ARM_REG_R1)
  def ret(value=0):uc.reg_write(UC_ARM_REG_R0,value);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
  if pc==0x121dbc:events.append(['allocator']);ret(0x930000)
  elif pc==0x121a68:events.append(['attributes']);ret()
  elif pc==0x117950:events.append(['builder',uc.reg_read(UC_ARM_REG_R2)]);ret()
  elif pc==0x1debc:ret() # CStringBuffer construction excluded; app initializes relevant storage fields
  elif pc==savebridge:events.append(['save',int.from_bytes(uc.mem_read(b+32,4),'little')]);ret()
  elif pc==0x119098:events.append(['saveToFile',text(uc,a),uc.reg_read(UC_ARM_REG_R2),uc.reg_read(UC_ARM_REG_R3)]);ret()
  elif pc==0x2f178:events.append(['builder_cleanup']);ret()
  elif pc==0x1228b0:events.append(['attributes_cleanup']);ret()
 u.hook_add(UC_HOOK_CODE,hook);u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_SP,0xa08000);u.reg_write(UC_ARM_REG_LR,stop);u.emu_start(work['address'],stop,count=500)
 assert u.reg_read(UC_ARM_REG_PC)==stop
 assert events==[['allocator'],['attributes'],['builder',1],['save',flags],['saveToFile','result.scene',0,0],['builder_cleanup'],['attributes_cleanup']],events
 work_cases.append({'flags':flags,'events':events})
# Exact original callback: initialized singleton only, app callees captured.
callback=next(t for t in targets if '19onSaveFileCompleted' in t['mangled'])
callback_cases=[]
for count in [0,3,2147483647]:
 u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x1000000);load(u,APP)
 obj=0x900000;owner=0x910000;arg=0x920000;stop=0xb00000
 word(u,obj+4,owner);u.mem_write(obj+8,b'cache\0');word(u,obj+0x108,count);u.mem_write(arg,b'result.scene\0');events=[]
 def callback_hook(uc,pc,size,data):
  a=uc.reg_read(UC_ARM_REG_R0);b=uc.reg_read(UC_ARM_REG_R1);c=uc.reg_read(UC_ARM_REG_R2)
  def ret(value=0):uc.reg_write(UC_ARM_REG_R0,value);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
  if pc==0x129ba4:uc.mem_write(a,bytes(uc.mem_read(b,256)));ret(a) # declared Core boundary projection, not native Core execution
  elif pc==0xae68:uc.mem_write(a,bytes(uc.mem_read(b,c)));ret(a)
  elif pc==0x11697c:ret() # diagnostic excluded
  elif pc==0x325a4:
   sp=uc.reg_read(UC_ARM_REG_SP)
   raw=b.to_bytes(4,'little')+c.to_bytes(4,'little')+uc.reg_read(UC_ARM_REG_R3).to_bytes(4,'little')+bytes(uc.mem_read(sp,244))
   events.append(['presetSaved',raw.split(b'\0')[0].decode(),text(uc,int.from_bytes(uc.mem_read(sp+244,4),'little')),text(uc,int.from_bytes(uc.mem_read(sp+248,4),'little')),int.from_bytes(uc.mem_read(sp+252,4),'little')]);ret()
  elif pc==0x33dd0:word(uc,a,1) # initialized singleton; construction excluded
  elif pc==0x5e33c:events.append(['cascadePresetStored',text(uc,b),c]);ret()
 u.hook_add(UC_HOOK_CODE,callback_hook);u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_R1,arg);u.reg_write(UC_ARM_REG_SP,0xa08000);u.reg_write(UC_ARM_REG_LR,stop);u.emu_start(callback['address'],stop,count=500)
 assert u.reg_read(UC_ARM_REG_PC)==stop
 assert events==[['presetSaved','result.scene','cache','scene',count],['cascadePresetStored','scene',count]],events
 callback_cases.append({'count':count,'events':events})
(OUT/'RESULT.json').write_text(json.dumps({'result':'PASS','execution':'canonical externally-built target; runner does not format or compile', 'native_ranges':native_ranges,'commands':commands,'native_variants':native,'host_variants':host,'native_work_boundary_cases':work_cases,'native_callback_boundary_cases':callback_cases,'input_sha256':{str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p):hashfile(p) for p in [APP,LIB,ROOT/'uc-library/src/Presonus/Mixer/MixerComponentBase.cpp',ROOT/'uc-library/include/presonus/mixer/MixerComponentBase.hpp',HERE/'Host.cpp',HERE/'run.py',HERE/'targets.json',EXE]}},indent=2)+'\n')
print('PASS exact five destructor identities x four native patterns; seven host entries; four original work capture cases; three native callback cases; actual host work/provider and callback exercised for scene variants.')

print('Evidence:',OUT)
