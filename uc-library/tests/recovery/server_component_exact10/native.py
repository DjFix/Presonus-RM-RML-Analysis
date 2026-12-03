"""Execute only original application ARM ranges; provider boundaries are explicit."""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
import json, struct
from itertools import product
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
import unicorn
from unicorn.arm_const import *
TASK=Path(__file__).parent.name
PACKET=Path(__file__).resolve().parent/'contexts'/TASK/'CONTEXT.json'
ROOT=Path.cwd()
RECEIVER,SP,STOP,STUB=0x20000000,0x20008000,0x2000f000,0x30000000

def mode():
 name=json.loads(PACKET.read_text())['originals'][0]['original']['mangled']
 return 'data' if 'hasServerData' in name else 'root' if 'getRoot' in name else 'cast' if 'castTo' in name else 'constructor'

def original(row):
 o=row['original'];data=(ROOT/o['elf_path']).read_bytes();assert sha256(data).hexdigest()==o['elf']
 elf=ELFFile(BytesIO(data));symbol,=elf.get_section_by_name('.symtab').get_symbol_by_name(o['mangled']);sec=elf.get_section(symbol['st_shndx'])
 offset=sec['sh_offset']+symbol['st_value']-sec['sh_addr'];body=data[offset:offset+symbol['st_size']]
 actual=dict(mangled=symbol.name,address=symbol['st_value'],size=symbol['st_size'],section=symbol['st_shndx'],section_name=sec.name,file_offset=offset,range_sha256=sha256(body).hexdigest())
 assert 0<=symbol['st_value']-sec['sh_addr']<=sec['sh_size']-symbol['st_size'];assert all(actual[k]==o[k] for k in actual);assert body.hex()==o['range_hex']
 actual.update(elf_sha256=o['elf'],firmware=o['firmware'],role=o['role'],elf_path=o['elf_path'])
 return actual,body

def run(o,body,inputs):
 a=o['address'];m=unicorn.Uc(unicorn.UC_ARCH_ARM,unicorn.UC_MODE_ARM);m.mem_map(a&~4095,8192);m.mem_write(a,body);m.mem_map(RECEIVER,0x10000);m.mem_map(STUB,4096);m.mem_write(STUB,b'\x1e\xff\x2f\xe1')
 receiver=bytearray([0xa5])*256;m.mem_write(RECEIVER,bytes(receiver));m.reg_write(UC_ARM_REG_R0,RECEIVER);m.reg_write(UC_ARM_REG_SP,SP);m.reg_write(UC_ARM_REG_LR,STOP);m.reg_write(UC_ARM_REG_FP,0x12345678)
 outward=[];instructions=[];writes=[];reads=[];kind=mode();core=None
 def word(where,value):m.mem_write(where,struct.pack('<I',value&0xffffffff))
 if kind=='data':
  count,children=inputs;word(RECEIVER+0x48,count);word(RECEIVER+0x5c,children)
 elif kind=='cast':m.reg_write(UC_ARM_REG_R1,inputs[0]&0xffffffff)
 elif kind=='constructor':
  m.reg_write(UC_ARM_REG_R1,RECEIVER+0x1000);m.mem_write(RECEIVER+0x1000,inputs[0].encode()+b'\0')
  call=next(i for i in Cs(CS_ARCH_ARM,CS_MODE_ARM).disasm(body,a) if i.mnemonic=='bl');core=int(call.op_str[1:],16);m.mem_map(core&~4095,4096);m.mem_write(core,b'\x1e\xff\x2f\xe1')
 elif kind=='root':
  depth,root_indices=inputs
  word(RECEIVER+0x50,RECEIVER+0x100 if depth else 0)
  for index in range(depth):
   node=RECEIVER+(index+1)*0x100;word(node,RECEIVER+0x7000);word(node+0x50,node+0x100 if index+1<depth else 0)
  word(RECEIVER+0x7000,STUB)
 def code(_model,pc,width,_data):
  if pc==core:
   outward.append(['Core::Portable::ComponentC2 boundary',m.reg_read(UC_ARM_REG_R0)-RECEIVER,m.reg_read(UC_ARM_REG_R1)-RECEIVER]);m.reg_write(UC_ARM_REG_PC,m.reg_read(UC_ARM_REG_LR));return
  if pc==STUB:
   node=m.reg_read(UC_ARM_REG_R0);idx=(node-RECEIVER)//256-1;typeid=m.reg_read(UC_ARM_REG_R1);outward.append(['synthetic parent castTo',idx,typeid]);assert typeid==0x53765274
   m.reg_write(UC_ARM_REG_R0,node if idx in inputs[1] else 0);m.reg_write(UC_ARM_REG_PC,m.reg_read(UC_ARM_REG_LR));return
  assert a<=pc<=a+len(body)-width;instructions.append(pc-a)
 def access(_model,kind,address,width,value,_data):
  if RECEIVER<=address<RECEIVER+0x1000:
   (writes if kind==unicorn.UC_MEM_WRITE else reads).append([address-RECEIVER,width,value if kind==unicorn.UC_MEM_WRITE else int.from_bytes(m.mem_read(address,width),'little')])
 m.hook_add(unicorn.UC_HOOK_CODE,code);m.hook_add(unicorn.UC_HOOK_MEM_READ|unicorn.UC_HOOK_MEM_WRITE,access);m.emu_start(a,STOP,count=1000)
 assert m.reg_read(UC_ARM_REG_PC)==STOP and m.reg_read(UC_ARM_REG_SP)==SP and m.reg_read(UC_ARM_REG_FP)==0x12345678
 value=m.reg_read(UC_ARM_REG_R0)
 if kind=='constructor':
  assert value==RECEIVER and outward==[['Core::Portable::ComponentC2 boundary',0,0x1000]]
  assert sorted((r[0],r[1]) for r in writes)==[(0,4),(4,4),(40,1),(132,1)]
  output=[m.mem_read(RECEIVER+40,1)[0],m.mem_read(RECEIVER+132,1)[0]]
 elif kind=='root':output=[int(value!=0),(value-RECEIVER)//256-1 if value else -1];assert not writes
 else:output=[int(value==RECEIVER)] if kind=='cast' else [value];assert not writes
 return dict(inputs=inputs,output=output,instruction_offsets=instructions,receiver_reads=reads,receiver_writes=writes,outward_calls=outward)

def observe():
 kind=mode();cases=[]
 if kind=='constructor':cases=[[x] for x in ('','alpha','server node','0123456789012345678901234567890')]
 elif kind=='cast':cases=[[x] for x in (0x5376436f,0x436f6d70,0x53765274,0,-1,1,0x5376436e,0x53764370,0x436f6d6f,0x436f6d71)]
 elif kind=='root':cases=[[0,[]],[1,[]],[1,[0]],[2,[1]],[3,[2]],[3,[0,2]],[5,[4]]]
 else:
  cases=[[0 if private else count,children] for private,storable,count,children in product(range(2),range(2),range(3),range(3))]
  cases += [[count,children] for count,children in product((-2147483648,-1,0,1,2147483647),(-1,0,1))]
 for row in json.loads(PACKET.read_text())['originals']:
  o,body=original(row);cases_out=[run(o,body,case) for case in cases]
  # Preserve each firmware's independently checked symbol range.
  cases_out_entry=dict(original=o,cases=cases_out)
  if 'targets' not in locals():targets=[]
  targets.append(cases_out_entry)
 return dict(**({'caller_evidence':[caller_evidence(t['original']['elf_path'],t['original']['elf_sha256']) for t in targets]} if kind=='data' else {}),unicorn_version=unicorn.__version__,mode=kind,targets=targets,portable_case_count=36 if kind=='data' else len(cases),limitations=['Constructor Core C2 is an observed call boundary, not executed or reconstructed.','getRoot parent cast callbacks are synthetic; actual provider tree replay is separate.','ARM receiver state uses original application offsets; host replay never uses raw offsets.'])

def caller_evidence(elf_path,elf_sha):
 data=Path(elf_path).read_bytes();assert sha256(data).hexdigest()==elf_sha
 elf=ELFFile(BytesIO(data));s,=elf.get_section_by_name('.symtab').get_symbol_by_name('_ZNK8Presonus2UC15ServerComponent8writeAllERN4Core16AttributeHandlerERNS1_11SyncContextE');sec=elf.get_section(s['st_shndx']);offset=sec['sh_offset']+s['st_value']-sec['sh_addr'];body=data[offset:offset+s['st_size']];a=s['st_value'];ins=list(Cs(CS_ARCH_ARM,CS_MODE_ARM).disasm(body,a))
 gate=next(i for i in ins if i.mnemonic=='ldr' and i.op_str=='r3, [sl, #0x48]')
 gate_branch=next(i for i in ins if i.address==gate.address+8);skip=int(gate_branch.op_str[1:],16)
 total=next(i for i in ins if i.mnemonic=='ldr' and i.op_str=='r1, [sl, #0x38]')
 total_branch=next(i for i in ins if i.address==total.address+8);empty=int(total_branch.op_str[1:],16)
 guard=next(i for i in ins if i.mnemonic=='ands' and i.op_str=='r5, r3, #4');public=guard.address+8
 cases=[]
 for flags in ([],[0],[2],[4],[6],[4,0],[6,2],[4,6]):
  public_count=sum(not(f&4) for f in flags);m=unicorn.Uc(unicorn.UC_ARCH_ARM,unicorn.UC_MODE_ARM);m.mem_map(a&~4095,8192);m.mem_write(a,body);m.mem_map(RECEIVER,0x10000);m.mem_map(STUB,4096)
  def word(w,v):m.mem_write(w,struct.pack('<I',v))
  word(RECEIVER+0x48,public_count);word(RECEIVER+0x38,len(flags));word(RECEIVER+0x34,RECEIVER+0x2000)
  for i,flag in enumerate(flags):
   param=RECEIVER+0x3000+i*0x100;info=RECEIVER+0x4000+i*0x100;word(RECEIVER+0x2000+i*4,param);word(param+12,info);word(info+0x3c,flag)
  handler=RECEIVER+0x5000;word(handler,RECEIVER+0x6000);word(RECEIVER+0x6000,STUB)
  m.reg_write(UC_ARM_REG_R10,RECEIVER);m.reg_write(UC_ARM_REG_R8,handler);m.reg_write(UC_ARM_REG_SP,SP);m.reg_write(UC_ARM_REG_FP,SP+0x100)
  seen=[];callbacks=[];end=[]
  def hook(_model,pc,width,_data):
   if pc in (public,empty,skip):end.append(pc-a);m.emu_stop();return
   if pc==STUB:callbacks.append('AttributeHandler begin section');m.reg_write(UC_ARM_REG_PC,m.reg_read(UC_ARM_REG_LR));return
   assert a<=pc<a+len(body);seen.append(pc-a)
  m.hook_add(unicorn.UC_HOOK_CODE,hook);m.emu_start(gate.address,STOP,count=200)
  assert len(end)==1 and (end[0]==public-a)==bool(public_count)
  cases.append(dict(flags=flags,public_count=public_count,first_public_parameter_reached=end[0]==public-a,instruction_offsets=seen,terminal_offset=end[0],outward_calls=callbacks))
 return dict(original=dict(elf_sha256=elf_sha,elf_path=elf_path,mangled=s.name,address=a,size=len(body),section=s['st_shndx'],file_offset=offset,range_sha256=sha256(body).hexdigest()),scope='Execute original application writeAll parameter gate/list/private-filter prefix only; stop before value serialization. AttributeHandler begin callback synthetic; no Core body execution.',cases=cases,field_mapping={'parameter_total':56,'parameter_array':52,'server_parameter_gate':72,'parent':80,'children_total':92,'private_flag':4},interpretation='Native writeAll skips private flag bit4. Positive gate enables iteration of total parameter count at+0x38, independently of storable bit2. The selected provider offers publicParamCount at ParamList offset32; using its actual hasPublicParams is an intentional source port, not proof of original field declarations.')
