"""Independent exact ARM app D1 replay; Core boundary trapped, never mapped."""
import argparse,hashlib,itertools,json,struct
from pathlib import Path
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE,UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_LR,UC_ARM_REG_PC,UC_ARM_REG_CPSR,UC_ARM_REG_SP
p=argparse.ArgumentParser();p.add_argument('--elf',required=True);p.add_argument('--out',required=True);args=p.parse_args()
elf=Path(args.elf).read_bytes()
assert hashlib.sha256(elf).hexdigest()=='304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0'
from elftools.elf.elffile import ELFFile
with open(args.elf,'rb') as source:
 image=ELFFile(source);table=image.get_section_by_name('.symtab');entry=table.get_symbol_by_name('_ZN8Presonus17FocusHelperButtonD1Ev')[0];section=image.get_section(entry['st_shndx'])
 assert entry['st_value']==433584 and entry['st_size']==120 and section.name=='.text'
 assert section['sh_offset']+entry['st_value']-section['sh_addr']==400816
raw=elf[400816:400936]
assert hashlib.sha256(raw).hexdigest()=='5af64b6a9b0b70c1e651f35a45a103dfc0ae90504d053fb3fc024eeb1acd1ebe'
u=Uc(UC_ARCH_ARM,UC_MODE_ARM);obj,a,b,stack,stop=0x300000,0x304000,0x304200,0x200000,0x500000
for address,size in [(obj,0x10000),(stack,4096),(stop,4096),(0x69000,4096),(0xfb000,4096)]:u.mem_map(address,size)
u.mem_write(433584,raw)
def put(address,value):u.mem_write(address,struct.pack('<I',value&0xffffffff))
def get(address):return struct.unpack('<I',u.mem_read(address,4))[0]
writes=[];boundaries=[]
def memory(uc,access,address,size,value,user):
 if address in (a+0x34,b+0x34):writes.append(['A' if address==a+0x34 else 'B',value&0xffffffff])
def code(uc,address,size,user):
 if address==0xfb15c:
  assert uc.reg_read(UC_ARM_REG_R0)==obj
  assert [get(obj+x) for x in [0,4,0x44]]==[0x2028d8,0x20294c,0x202968]
  assert get(obj+0x58)==get(obj+0x5c)==0
  boundaries.append('ControlD2_capture_only');uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR));return
 assert 433584<=address<433700,hex(address)
u.hook_add(UC_HOOK_CODE,code);u.hook_add(UC_HOOK_MEM_WRITE,memory)
records=[]
for fill,slots,count_a,count_b in itertools.product([0,0xa5,0xff],[(0,0),(a,0),(0,b),(a,b),(a,a)],[0,1,2,7,0xffffffff],[0,1,2,7,0xffffffff]):
 u.mem_write(obj,bytes([fill])*512);put(obj+0x58,slots[0]);put(obj+0x5c,slots[1]);put(a+0x34,count_a);put(b+0x34,count_b)
 expected={a:count_a,b:count_b};expected_writes=[]
 for pointer in reversed(slots):
  if pointer:
   expected[pointer]=(expected[pointer]-1)&0xffffffff;expected_writes.append(['A' if pointer==a else 'B',expected[pointer]])
 writes.clear();boundaries.clear();u.reg_write(UC_ARM_REG_CPSR,0x10);u.reg_write(UC_ARM_REG_SP,stack+4000);u.reg_write(UC_ARM_REG_LR,stop);u.reg_write(UC_ARM_REG_R0,obj)
 u.emu_start(433584,stop,count=300)
 assert u.reg_read(UC_ARM_REG_PC)==stop and u.reg_read(UC_ARM_REG_R0)==obj
 assert writes==expected_writes and boundaries==['ControlD2_capture_only']
 assert get(a+0x34)==expected[a] and get(b+0x34)==expected[b]
 records.append({'fill':fill,'slots':slots,'initial_counts':[count_a,count_b],'actual_counter_writes':list(writes),'boundary':list(boundaries),'unbalanced_native_only':any(pointer and {a:count_a,b:count_b}[pointer]<slots.count(pointer) for pointer in set(slots))})
with open(args.out,'x') as out:json.dump({'original_identity':{'elf_sha256':hashlib.sha256(elf).hexdigest(),'mangled':'_ZN8Presonus17FocusHelperButtonD1Ev','address':433584,'size':120,'file_offset':400816,'range_sha256':hashlib.sha256(raw).hexdigest()},'passed':True,'cases':records,'Core_bodies_executed':False,'original_ordinary_return_layout_ARM_ABI_hardware_proven':False},out,indent=2)
