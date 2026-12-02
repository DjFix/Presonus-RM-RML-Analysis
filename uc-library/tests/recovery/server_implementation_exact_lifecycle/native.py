"""Exact assigned app-body successor, reusing established bounded guest allocator model.
No native allocator/Core implementation is executed. Guest release unmaps fixture
pages; pinned provider and real host deallocator are observed independently.
"""
import importlib.util,io,json,struct,hashlib
from pathlib import Path
from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
from elftools.elf.elffile import ELFFile
R=Path(__file__).resolve().parent
# Resolve repository by its real canonical source tree rather than caller cwd.
while not (R/'uc-library').is_dir():R=R.parent
LEGACY=R/'uc-library/tests/recovery/sqlite02_serverimplementation_deleting_destroy/native.py'
spec=importlib.util.spec_from_file_location('established_roster_native',LEGACY);old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
P=R/'evidence/recovery/2026-12-02/compiled-next-queue02/packets/server_implementation_client_lifecycle'
def observe():
 entries=[]
 for target in json.loads((P/'RANGES.json').read_text()):
  path=R/('rootfs/CS18_v13840/home/root/surface' if target['role']=='client' else 'rootfs/RML16AI_Rack_13731/home/root/mixer');image=path.read_bytes();assert old.sha(image)==target['elf'];elf=ELFFile(io.BytesIO(image));sym=old.row(elf,target['mangled']);actual,body=old.contents(elf,image,sym)
  for k in ('address','size','file_offset'):assert target[k]==actual[k]
  assert actual['range_sha256']==target['sha256']
  mode='find_client' if 'findClient' in target['mangled'] else {'D0':'deleting_destroy','D1':'complete_destroy','D2':'base_destroy'}[next(x for x in ('D0','D1','D2') if x+'Ev' in target['mangled'])]
  boundaries={}
  if mode.endswith('destroy'):
   table,tdata=old.contents(elf,image,old.row(elf,old.TABLE));point=table['address']+8
   assert struct.unpack_from('<I',body,124 if mode=='deleting_destroy' else 116)[0]==point
   if mode!='base_destroy':assert struct.unpack_from('<I',tdata,16 if mode=='deleting_destroy' else 12)[0]==target['address']
   calls={}
   for off in (88,104)+( (112,) if mode=='deleting_destroy' else () ):
    ins,=Cs(CS_ARCH_ARM,CS_MODE_ARM).disasm(body[off:off+4],target['address']+off);assert ins.mnemonic=='bl';calls[off]=int(ins.op_str.removeprefix('#'),16)
   deletion=old.row(elf,old.DELETE);vector=old.row(elf,old.VECTOR_D1)
   assert calls[88]==deletion['st_value'] and calls[104]==vector['st_value']
   if mode=='deleting_destroy':assert calls[112]==deletion['st_value']
   boundaries={'vtable':table,'vtable_address_point':point,'call_addresses':{'delete':calls[88],'vector_destructor':calls[104]}}
   cases=[([],0),([7],0),(old.IDS,0)]
  else:cases=[([],0),(old.IDS,0),(old.IDS,-2147483648),(old.IDS,7),(old.IDS,-9),(old.IDS,2147483647),(old.IDS,-2147483647)]
  entries.append({'original':target,'mode':mode,'boundaries':boundaries,'cases':[old.execute(actual,body,mode,ids,q,boundaries) for ids,q in cases]})
 return {'schema':1,'engine':'Unicorn '+old.__version__,'established_model':{'path':str(LEGACY.relative_to(R)),'sha256':hashlib.sha256(LEGACY.read_bytes()).hexdigest(),'native_allocator_or_Core_execution':False,'assumptions':'Fixture pointers are distinct page allocations; delete boundary unmaps pages, vector boundary models pinned provider storage release. Stable roster, nonnull initialized children, no reentrancy/exceptions/corruption. Not original allocator equivalence.'},'entries':entries}
if __name__=='__main__':print(json.dumps(observe(),indent=2))
