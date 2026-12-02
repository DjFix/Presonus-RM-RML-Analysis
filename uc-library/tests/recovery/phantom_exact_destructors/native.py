import hashlib,json,struct,ctypes,argparse
from pathlib import Path
from elftools.elf.elffile import ELFFile
import unicorn
from unicorn.arm_const import *
ROOT=Path.cwd(); OUT=Path(__file__).parent
parser=argparse.ArgumentParser();parser.add_argument('--packet',type=Path,default=OUT.parents[2]/'packets'/'temperature_destructors');parser.add_argument('--out',type=Path,default=OUT/'native.json');args=parser.parse_args();PACKET=args.packet.resolve();assert args.out.resolve().is_relative_to(ROOT.resolve())
def sha(b):return hashlib.sha256(b).hexdigest()
EXP=json.loads((ROOT/'evidence/recovery/2026-12-02/compiled-next-queue01/packets/temperature_destructors/NATIVE-EXPANSION01.json').read_text())
libc=ctypes.CDLL(None);libc.posix_memalign.argtypes=[ctypes.POINTER(ctypes.c_void_p),ctypes.c_size_t,ctypes.c_size_t];libc.free.argtypes=[ctypes.c_void_p]
def generate(r,rich):
 path=ROOT/r['input_elf']; raw=path.read_bytes();assert sha(raw)==r['original_elf_sha256']
 with path.open('rb') as f:
  elf=ELFFile(f); table=elf.get_section_by_name('.symtab')
  def sym(n):
   ss=table.get_symbol_by_name(n);assert ss;return ss[0]
  def body(s):
   sec=elf.get_section(s['st_shndx']); off=sec['sh_offset']+s['st_value']-sec['sh_addr'];return raw[off:off+s['st_size']]
  target=sym(r['mangled']);assert (target['st_value'],target['st_size'])==(r['address'],r['size']);assert sha(body(target))==r['bytes_sha256']
  base=sym('_ZN8Presonus5Panel7ControlD2Ev'); basebytes=body(base)
  bound=next(x for x in EXP['app_bodies'] if x['role']==r['role']);assert (bound['address'],bound['size'],bound['raw_sha256'])==(base['st_value'],base['st_size'],sha(basebytes));assert (ROOT/bound['raw_path']).read_bytes()==basebytes
  provider=next(x for x in EXP['allocator_providers'] if x['role']==r['role']);lp=ROOT/provider['provider_path'];assert sha(lp.read_bytes())==provider['provider_sha256'];ds=provider['delete_symbol'];assert sha(lp.read_bytes()[ds['file_offset']:ds['file_offset']+ds['size']])==ds['sha256']
  remove=sym('_ZN4Core13MutableVectorIPN8Presonus5Panel7Control5TimerENS_6VectorIS5_EEE6removeERKS5_')['st_value']
  observer=sym('_ZN4Core8Portable9Parameter14removeObserverEPNS0_14IParamObserverE')['st_value']
  # PLT addresses are independently bound by sealed same-ELF call relationships.
  delete=next(x['target_address'] for x in json.loads((OUT/'targets.json').read_text()) if x['role']==r['role'] and 'D0Ev' in x['mangled'] for x in x['direct_same_elf_relationships'] if '_ZdlPv@@GLIBCXX_3.4' in x['target_original_symbols'])
  vector=struct.unpack_from('<I',basebytes,216)[0]
  u=unicorn.Uc(unicorn.UC_ARCH_ARM,unicorn.UC_MODE_ARM)
  pages=set()
  for seg in elf.iter_segments():
   if seg['p_type']=='PT_LOAD':
    start=seg['p_vaddr'];end=start+seg['p_memsz']
    for pg in range(start&~4095,(end+4095)&~4095,4096):
     if pg not in pages:u.mem_map(pg,4096);pages.add(pg)
    u.mem_write(start,seg.data())
 u.mem_map(0x1000000,0x10000);u.mem_map(0x2000000,0x10000);u.mem_map(0x3000000,4096)
 receiver=0x1001000;other=0x1002000; array=0x1003000;timer1=0x1004000;timer2=0x1005000;timer3=0x1006000; params=[0x1007000,0x1008000,0x1009000]; stop=0x3000000;sp=0x200f000
 heap={}
 for address in [receiver,timer1,timer2,timer3]:
  ptr=ctypes.c_void_p();assert libc.posix_memalign(ctypes.byref(ptr),4096,4096)==0;ctypes.memset(ptr,0,4096);u.mem_unmap(address,4096);u.mem_map_ptr(address,4096,unicorn.UC_PROT_ALL,ptr.value);heap[address]=ptr
 libbase=0x4000000;bridge=0x3001000;u.mem_map(libbase,0x200000);u.mem_map(bridge,4096)
 with lp.open('rb') as lf:
  for seg in ELFFile(lf).iter_segments():
   if seg['p_type']=='PT_LOAD':u.mem_write(libbase+seg['p_vaddr'],seg.data())
 u.mem_write(libbase+provider['free_relocations'][0]['offset'],struct.pack('<I',bridge))
 provider_pcs=[];final_receiver=[]
 def wr(a,*vals):u.mem_write(a,struct.pack('<'+'I'*len(vals),*vals))
 def rd(a):return struct.unpack('<I',u.mem_read(a,4))[0]
 wr(receiver,0xaabbccdd,0xffffffff,*(params if rich else [0,0,0]),0,7)
 timers=[timer1,timer2,timer3] if rich else []
 for t,o in [(timer1,receiver),(timer2,other),(timer3,receiver)]:wr(t,o,7,0,0)
 wr(array,*(timers or [0]));wr(vector,4,array,len(timers),1)
 before=bytes(u.mem_read(receiver,28));events=[];pcs=[];freed=set()
 allowed=lambda pc:r['address']<=pc<r['address']+r['size']-4 or base['st_value']<=pc<base['st_value']+212
 def hook(uc,pc,size,_):
  if pc==stop:uc.emu_stop();return
  a,b=uc.reg_read(UC_ARM_REG_R0),uc.reg_read(UC_ARM_REG_R1)
  if pc in (remove,observer,delete):
   if pc==remove:
    t=rd(b); assert a==vector+4 and t in timers;events.append(['vector_remove',t]);timers.remove(t);wr(array,*(timers or [0]));wr(vector+8,len(timers))
   elif pc==observer:
    assert a in params and b==receiver;events.append(['remove_observer',a,b])
   else:
    assert a in [timer1,timer3,receiver];uc.reg_write(UC_ARM_REG_PC,libbase+ds['address']);return
   uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR));return
  if pc==bridge:
   assert a in heap and a not in freed
   if a==receiver:final_receiver.append(bytes(uc.mem_read(receiver,28)))
   freed.add(a);events.append(['actual_host_free',a]);libc.free(heap.pop(a));uc.mem_unmap(a,4096);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR));return
  if pc in [libbase+x for x in [ds['address'],ds['address']+4,ds['address']+8,0x3e514,0x3e518,0x3e51c]]:
   provider_pcs.append(pc-libbase);return
  assert allowed(pc),hex(pc)
  assert all(not(t<=pc<t+4096) for t in freed)
  pcs.append(pc)
 u.hook_add(unicorn.UC_HOOK_CODE,hook)
 for reg,val in [(UC_ARM_REG_R0,receiver),(UC_ARM_REG_SP,sp),(UC_ARM_REG_LR,stop)]:u.reg_write(reg,val)
 u.emu_start(r['address'],stop+4,count=1000)
 assert u.reg_read(UC_ARM_REG_PC)==stop and u.reg_read(UC_ARM_REG_SP)==sp and u.reg_read(UC_ARM_REG_R0)==receiver
 deleting='D0Ev' in r['mangled']; expected=[]
 if rich:
  expected=[['vector_remove',timer3],['actual_host_free',timer3],['vector_remove',timer1],['actual_host_free',timer1]]+[['remove_observer',x,receiver] for x in params]
 if deleting:expected.append(['actual_host_free',receiver])
 assert events==expected,(events,expected); assert (struct.unpack_from('<I',final_receiver[0],8)[0] if final_receiver else rd(receiver+8))==0; assert timers==([timer2] if rich else [])
 after=final_receiver[0] if final_receiver else bytes(u.mem_read(receiver,28));assert before[4:8]==after[4:8] and before[12:]==after[12:]
 for ptr in heap.values():libc.free(ptr)
 return {'input_timer_roles':{'newest_owned':timer3,'oldest_owned':timer1,'unrelated':timer2},'input_parameters':params,'allocator_provider':provider,'actual_delete_provider_pcs':provider_pcs,'original':r,'case':'stateful' if rich else 'empty','executed_pcs':pcs,'events':events,'receiver':receiver,'remaining_timers':timers,'returned_receiver':True,'stack_restored':True,'main_parameter_cleared':True,'actual_app_ControlD2':{'address':base['st_value'],'size':base['st_size'],'sha256':sha(basebytes)},'provider_boundaries':{'vector_remove':remove,'Parameter_removeObserver':observer,'operator_delete':delete},'limits':'Core vector/observer calls are explicit boundary models; no Core bodies executed. Actual shipped per-role libstdc++ delete+free PLT instructions run and invoke real host libc.free on host-backed receiver/timer allocations, which are immediately unmapped. This is not firmware dynamic-loader/native libc/hardware verification. Host replay independently exercises actual pinned Core providers.'}
ranges=json.loads((OUT/'targets.json').read_text());result={'producer_sha256':sha(Path(__file__).read_bytes()),'unicorn':unicorn.__version__,'cases':[generate(r,rich) for r in ranges for rich in [False,True]]};args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2)+'\n');print('8 exact variant/role/state cases passed')
