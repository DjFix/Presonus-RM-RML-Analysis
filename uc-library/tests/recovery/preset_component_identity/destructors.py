"""Independent exact ARM app destructor observations; no Core body execution."""
import argparse, hashlib, json, struct
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC
ELF=Path('rootfs/RML16AI_Rack_13731/home/root/mixer')
SHA='9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
def generate():
 blob=ELF.read_bytes();assert hashlib.sha256(blob).hexdigest()==SHA
 cases=[];ranges=[]
 with ELF.open('rb') as f:
  e=ELFFile(f);tab=e.get_section_by_name('.symtab')
  for v in range(3):
   name=f'_ZN8Presonus5Panel15PresetComponentD{v}Ev';s=tab.get_symbol_by_name(name)[0];sec=e.get_section(s['st_shndx']);a=s['st_value'];n=s['st_size'];off=sec['sh_offset']+a-sec['sh_addr']
   ranges.append(dict(elf_sha256=SHA,mangled=name,address=a,size=n,section=sec.name,file_offset=off,sha256=hashlib.sha256(blob[off:off+n]).hexdigest()))
   for manager_present in (False,True):
    for position in (-2,-1,0,1,2): # no cache, absent observer, first/middle/last
     u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0x8000,0x600000)
     for seg in e.iter_segments():
      if seg['p_type']=='PT_LOAD':u.mem_write(seg['p_vaddr'],seg.data())
     obj=0x1000000;cache=obj+0x1000;array=obj+0x2000;manager=obj+0x3000;stack=0x9000000;stop=obj+0xf000
     u.mem_map(obj,0x10000);u.mem_map(stack,0x10000)
     def put(p,x):u.mem_write(p,struct.pack('<I',x))
     def word(p):return struct.unpack('<I',u.mem_read(p,4))[0]
     put(0x494c0c,manager if manager_present else 0);u.mem_write(obj+8,b'fixture\0')
     before=[obj+0x4000+i*4 for i in range(3)]
     if position>=0:before[position]=obj+0x84
     put(cache+0x150,array);put(cache+0x154,3)
     for i,x in enumerate(before):put(array+4*i,x)
     trace=[];pcs=[];deleted=[];cleanup_snapshots=[]
     def hook(uc,pc,size,_):
      if pc==stop:uc.emu_stop();return
      r0=uc.reg_read(UC_ARM_REG_R0);r1=uc.reg_read(UC_ARM_REG_R1);result=None
      if pc==0xa7e4:assert not manager_present and r0==24;trace.append('new_manager');result=manager
      elif pc==0x847b4:assert r0==manager;trace.append('manager_ctor')
      elif pc==0x126cfc:assert r0==manager;trace.append('add_instance')
      elif pc==0x84b08:assert r0==manager and r1==obj+8;trace.append('lookup');result=0 if position==-2 else cache
      elif pc==0x84608:
       assert r0==obj+0xb0;trace.append('vector');cleanup_snapshots.append(dict(stage='vector',observers=[word(array+4*i) for i in range(word(cache+0x154))]))
      elif pc==0x11a53c:
       assert r0==obj;trace.append('component');cleanup_snapshots.append(dict(stage='component',observers=[word(array+4*i) for i in range(word(cache+0x154))]))
      elif pc==0xac10:assert v==0 and r0==obj;trace.append('delete');deleted.append(r0)
      else:
       assert a<=pc<a+n,hex(pc);pcs.append(pc);return
      if result is not None:uc.reg_write(UC_ARM_REG_R0,result)
      uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
     u.hook_add(UC_HOOK_CODE,hook);u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_SP,stack+0x8000);u.reg_write(UC_ARM_REG_LR,stop);u.emu_start(a,stop+4,count=1000)
     assert u.reg_read(UC_ARM_REG_PC)==stop
     expected=before.copy()
     if position>=0:expected.pop(position)
     actual=[word(array+4*i) for i in range(word(cache+0x154))]
     assert actual==expected,(v,position,actual,expected)
     assert trace==([] if manager_present else ['new_manager','manager_ctor','add_instance'])+['lookup','vector','component']+(['delete'] if v==0 else [])
     cases.append(dict(variant=v,manager_present=manager_present,position=position,before=before,after=actual,trace=trace,executed_pcs=pcs,delete_boundary=deleted,cleanup_snapshots=cleanup_snapshots))
 return dict(elf_sha256=SHA,ranges=ranges,cases=cases,limitations=['Normal paths only; no native exception unwinding.','Manager constructor, allocator, singleton registration, Core vector and Core Component bodies are explicit boundaries.','Native delete call observed at allocator boundary; allocator not executed.','Synthetic ARM memory is evidence input, not a layout compatibility claim.'])
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args();Path(a.out).write_text(json.dumps(generate(),indent=2)+'\n')
