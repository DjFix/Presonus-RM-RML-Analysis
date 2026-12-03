"""Fail-closed app PC and numeric-runtime provider boundaries; no Core instructions."""
import json,hashlib
from pathlib import Path
def install(n):
 R=n.ROOT;TEST=Path(__file__).resolve().parent
 bindings=json.loads((TEST/'runtime-bindings.json').read_text())['runtime_boundaries']
 for r in bindings:
  path=R/r['path'];image=path.read_bytes()
  assert hashlib.sha256(image).hexdigest()==r['elf_sha256'], ('runtime ELF changed',path)
  _,_,elf,syms=n.load('client' if 'CS18' in r['path'] else 'server')
  symbol=syms[r['name']];section=elf.get_section(symbol['st_shndx']);offset=section['sh_offset']+symbol['st_value']-section['sh_addr']
  assert symbol['st_value']==r['address'] and symbol['st_size']==r['size'] and offset==r['file_offset']
  assert hashlib.sha256(image[offset:offset+r['size']]).hexdigest()==r['range_sha256'], ('runtime range changed',r['name'])
 original_hook=n.Machine.hook;allow={};trace=[]
 runtime_map={(str(R/r['path']),r['address']):r['name'] for r in json.loads((TEST/'runtime-bindings.json').read_text())['runtime_boundaries']}
 # Hash-bound application-only ranges for explicit descriptor classes; never any Core instructions.
 classes=['Element','MetaElement','ElementFactory','RootElement','ParamElement','ParamListElement','ForEachStatement','ForEachParamStatement','IncludeElement','FallbackElement','ParamRangeElement','ParamRange','DataElement','StringElement','StringListElement','TemplateElement','ComponentElement']
 for role in ['client','server']:
  path,image,elf,syms=n.load(role);ranges=[]
  for name,s in syms.items():
   if not any(name.startswith(prefix+'8Presonus2UC'+str(len(c))+c) for c in classes for prefix in ['_ZN','_ZNK']):continue
   if s['st_info']['type']!='STT_FUNC' or not s['st_size'] or not isinstance(s['st_shndx'],int):continue
   sec=elf.get_section(s['st_shndx']);offset=sec['sh_offset']+s['st_value']-sec['sh_addr'];ranges.append(dict(mangled=name,address=s['st_value'],size=s['st_size'],sha256=hashlib.sha256(image[offset:offset+s['st_size']]).hexdigest()))
  allow[str(path)]=ranges
 def guarded(self,m,pc,size,arg):
  runtime=runtime_map.get((str(self.path),pc))
  if runtime=='__aeabi_d2iz':
   import math,struct
   lo=m.reg_read(n.UC_ARM_REG_R0);hi=m.reg_read(n.UC_ARM_REG_R1)
   value=struct.unpack('<d',struct.pack('<II',lo,hi))[0]
   assert math.isfinite(value) and -2147483648<=value<2147483648, ('excluded d2iz input',value)
   converted=math.trunc(value)
   trace.append(dict(runtime_boundary='__aeabi_d2iz/__fixdfsi',pc=pc,input_words=[lo,hi],value=value,result=converted))
   self.ret(converted);return
  if runtime=='__aeabi_l2d':
   import struct
   lo=m.reg_read(n.UC_ARM_REG_R0);hi=m.reg_read(n.UC_ARM_REG_R1)
   integer=struct.unpack('<q',struct.pack('<II',lo,hi))[0]
   value=float(integer);low,high=struct.unpack('<II',struct.pack('<d',value))
   trace.append(dict(runtime_boundary=runtime,pc=pc,input_words=[lo,hi],integer=integer,result_words=[low,high]))
   m.reg_write(n.UC_ARM_REG_R0,low);m.reg_write(n.UC_ARM_REG_R1,high);self.ret();return
  boundary=pc in self.boundaries or pc in [self.LOOK,self.STORE,self.STOP]
  if not boundary:assert any(r['address']<=pc and pc+size<=r['address']+r['size'] for r in allow[str(self.path)]),('unapproved app PC',hex(pc))
  trace.append([str(self.path),pc,boundary]);return original_hook(self,m,pc,size,arg)
 n.Machine.hook=guarded
 return allow,trace
