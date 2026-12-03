"""Execute exact original application ARM instructions; Core calls are boundary models."""
from pathlib import Path
import hashlib,json,struct,sys
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE
from unicorn.arm_const import *
E=Path(__file__).resolve().parent
ELF=Path('rootfs/RML16AI_Rack_13731/home/root/mixer')
raw=ELF.read_bytes(); assert hashlib.sha256(raw).hexdigest()=='9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
with ELF.open('rb') as f:
 elf=ELFFile(f); segments=[(s['p_vaddr'],s.data()) for s in elf.iter_segments() if s['p_type']=='PT_LOAD']
 symbols={s.name:s for s in elf.get_section_by_name('.symtab').iter_symbols()}
 sym={name:s['st_value'] for name,s in symbols.items()}
 native=json.loads((E/'ranges.json').read_text())['items']
 for n in native:
  s=elf.get_section(int(n['section_json'])); off=s['sh_offset']+n['address']-s['sh_addr']; assert off==n['file_offset'];assert hashlib.sha256(raw[off:off+n['size']]).hexdigest()==n['range_sha256']
 rtti=sym['_ZTI20BackgroundFileWriter'];sec=next(s for s in elf.iter_sections() if s['sh_addr']<=rtti<s['sh_addr']+s['sh_size']);off=sec['sh_offset']+rtti-sec['sh_addr'];assert struct.unpack_from('<I',raw,off+8)[0]==sym['_ZTIN8Presonus2UC10FileWriterE']

execution_audit=[]
def run(n,success=0,mode=0,save=1):
 u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0x8000,0x600000);u.mem_map(0x800000,0x20000)
 for addr,data in segments:u.mem_write(addr,data)
 def w(a,v):u.mem_write(a,struct.pack('<I',v))
 def r(a):return struct.unpack('<I',u.mem_read(a,4))[0]
 obj=0x800000;stream=0x802000;heap=0x803000;vt=0x804000;tree=0x805000;param=0x806000;stop=0x810000
 w(obj,sym['_ZTV20BackgroundFileWriter']+8);w(obj+4,stream);u.mem_write(obj+8,bytes([success]));u.mem_write(obj+9,b'offline-file.json\0');u.mem_write(obj+0x109,bytes([mode]));w(stream,vt);w(vt+4,0x810004)
 w(0x493964,1);w(obj+0x24,tree);w(tree,vt+0x100);w(vt+0x124,0x810008);w(obj+0x1b4,param);w(param,vt+0x200);w(vt+0x258,0x81000c)
 trace=[];mem=[];pcs=[]
 allowed=[(item['address'],item['address']+item['size']) for item in native]
 for name in ['_ZN8Presonus2UC18FileRequestHandler6finishEv','_ZN8Presonus2UC18FileRequestHandlerD2Ev']:
  item=symbols[name];allowed.append((item['st_value'],item['st_value']+item['st_size']))
 hooks={sym['_ZN4Core8Portable18AttributeAllocator10getDefaultEv']:'allocator',sym['_ZN4Core8Portable10AttributesC1ERNS0_18AttributeAllocatorE']:'attributes',sym['_ZN4Core8Portable17AttributesBuilderC1ERNS0_10AttributesEb']:'builder',sym['_ZN8Presonus13FileMuteGroup10cacheMutesERKN4Core8Portable10AttributesE']:'cache',sym['_ZN4Core8Portable12ArchiveUtils16saveInBackgroundEPKcRKNS0_10AttributesEPNS0_23FileIOCompletionHandlerENS0_8Archiver6FormatENS0_18FileStorageContext4ModeEi']:'archive',sym['_ZN4Core8Portable10AttributesD1Ev']:'attributes.destroy',sym['_ZN4Core6VectorINS_8Portable17AttributesBuilder5StateEED1Ev']:'builder.destroy',0xa7e4:'allocate',sym['_ZN4Core2IO12MemoryStreamC1Ej']:'memory.construct',sym['_ZN4Core2IO12MemoryStream4takeERS1_']:'take',sym['_ZN4Core8Portable13FileIOManager11addSaveTaskEPKcPNS_2IO12MemoryStreamEPNS0_23FileIOCompletionHandlerENS0_18FileStorageContext4ModeE']:'save',0xac10:'delete'}
 def hook(u,a,size,_):
  regs=[u.reg_read(x) for x in [UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3]];sp=u.reg_read(UC_ARM_REG_SP);kind=hooks.get(a);ret=0
  if a==stop:u.emu_stop();return
  if a in [sym['_ZN8Presonus2UC18FileRequestHandler6finishEv'],sym['_ZN8Presonus2UC18FileRequestHandlerD2Ev']]:pcs.append(a);trace.append('base.finish' if a==sym['_ZN8Presonus2UC18FileRequestHandler6finishEv'] else 'base.destroy');return
  if a==0x810004:trace.append('stream.destroy')
  elif a==0x810008:trace.append(['tree.save',save]);ret=save
  elif a==0x81000c:trace.append(['parameter.set',regs[1],regs[2],u.mem_read(obj+0xac,1)[0]])
  elif kind=='allocator':trace.append(kind);ret=0x807000
  elif kind=='attributes':trace.append(kind)
  elif kind=='builder':trace.append([kind,regs[2]])
  elif kind=='cache':trace.append([kind,u.mem_read(obj+0xac,1)[0]])
  elif kind=='archive':trace.append([kind,regs[2],regs[3],r(sp),r(sp+4),u.mem_read(obj+0xac,1)[0]]);ret=0x1234
  elif kind=='allocate':trace.append([kind,regs[0]]);ret=heap
  elif kind=='memory.construct':trace.append([kind,regs[1]]);w(heap,vt)
  elif kind=='take':trace.append([kind,regs[0]==heap,regs[1]==stream])
  elif kind=='save':trace.append([kind,regs[1]==obj+9,regs[2]==heap,regs[3],r(sp)])
  elif kind=='delete':trace.append(['delete',regs[0]==obj])
  elif kind:trace.append(kind)
  else:
   assert any(start<=a<end for start,end in allowed),('Unmodeled execution boundary',hex(a))
   pcs.append(a);return
  u.reg_write(UC_ARM_REG_R0,ret);u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
 u.hook_add(UC_HOOK_CODE,hook);u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_SP,0x81f000);u.reg_write(UC_ARM_REG_LR,stop);u.emu_start(n['address'],0,count=10000)
 assert u.reg_read(UC_ARM_REG_PC)==stop,hex(u.reg_read(UC_ARM_REG_PC))
 execution_audit.append(dict(mangled=n['mangled'],success=success,mode=mode,save=save,executed_pcs=pcs,allowed_application_ranges=allowed))
 return {'trace':trace,'storing':u.mem_read(obj+0xac,1)[0],'result_word':u.reg_read(UC_ARM_REG_R0)}
cases=[]
for n in native:
 scenarios=[{}]
 if '6finish' in n['mangled']:scenarios=[{'success':a,'mode':b} for a in [0,1] for b in [0,1]]
 if 'FileMuteGroup5store' in n['mangled']:scenarios=[{'save':x} for x in [0,1]]
 for state in scenarios:cases.append({'mangled':n['mangled'],'state':state,'native':run(n,**state)})
Path(sys.argv[1]).write_text(json.dumps({'elf_sha256':hashlib.sha256(raw).hexdigest(),'ranges':native,'rtti_base':'Presonus::UC::FileWriter','cases':cases,'limitations':['Actual application instructions executed with independent boundary models for Core, parameter virtual dispatch, tree save and existing cacheMutes. No Core binary body executed. Allocation/exception unwinding excluded.','Native lifecycle executes actual FileRequestHandler destructor and finish; stream virtual delete and unsized operator delete are logged boundaries, not device/runtime execution.']},indent=2)+'\n')
print('Executed native cases',len(cases))

Path(sys.argv[1]).with_name('native-execution-audit.json').write_text(json.dumps(execution_audit,indent=2)+'\n')
