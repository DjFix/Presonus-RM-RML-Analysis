"""Exact NumberPrepender D1/D0 app-body and portable lifecycle replay."""
import argparse,hashlib,json,subprocess,struct
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_LR,UC_ARM_REG_SP,UC_ARM_REG_PC

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(argv):
 p=subprocess.run([str(x) for x in argv],capture_output=True,text=True)
 if p.returncode:raise RuntimeError(str(argv)+'\n'+p.stdout+p.stderr)
 return p.stdout+p.stderr
def native():
 rows=[]
 paths={'client':'rootfs/CS18_v13840/home/root/surface','server':'rootfs/RML16AI_Rack_13731/home/root/mixer'}
 for t in targets:
  path=paths[t['role']];assert sha(path)==t['elf']
  with open(path,'rb') as f:
   e=ELFFile(f); syms=e.get_section_by_name('.symtab'); [s]=syms.get_symbol_by_name(t['mangled']);sec=e.get_section(s['st_shndx'])
   off=sec['sh_offset']+s['st_value']-sec['sh_addr'];f.seek(off);code=f.read(s['st_size'])
   assert (s['st_value'],s['st_size'],off,sec.name)==(t['address'],t['size'],t['file_offset'],t['section'])
   assert hashlib.sha256(code).hexdigest()==t['sha256']
   vptr=struct.unpack('<I',code[-4:])[0]; [vt]=syms.get_symbol_by_name('_ZTVN4Core9FormatterE');assert vptr==vt['st_value']+8
  deleting='D0Ev' in t['mangled'];target={'client':0xad5c,'server':0xac10}[t['role']]
  for seed in (0x11,0x77,0xee):
   u=Uc(UC_ARCH_ARM,UC_MODE_ARM);a=t['address'];receiver=0x2000000;stack=0x3000000;stop=0x4000000
   for page in {a&~4095,(a+len(code)-1)&~4095,target&~4095,receiver,stack,stop}:u.mem_map(page,4096)
   u.mem_write(a,code);initial=bytes([seed])*64;u.mem_write(receiver,initial)
   u.reg_write(UC_ARM_REG_R0,receiver);u.reg_write(UC_ARM_REG_SP,stack+2048);u.reg_write(UC_ARM_REG_LR,stop)
   writes=[];frees=[]
   def write(uc,access,addr,size,value,data):
    if receiver<=addr<receiver+4096:writes.append([addr-receiver,size,value])
   def hook(uc,pc,size,data):
    if pc==target:
     assert deleting and uc.reg_read(UC_ARM_REG_R0)==receiver
     assert bytes(uc.mem_read(receiver,64))==struct.pack('<I',vptr)+initial[4:]
     frees.append({'symbol':'_ZdlPv@@GLIBCXX_3.4','same_receiver':True,'model':'unmap ARM heap allocation at imported allocator boundary; no firmware allocator body executed'})
     uc.mem_unmap(receiver,4096);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
   u.hook_add(UC_HOOK_MEM_WRITE,write);u.hook_add(UC_HOOK_CODE,hook)
   u.emu_start(a,stop,count=100)
   assert u.reg_read(UC_ARM_REG_PC)==stop
   assert writes==[[0,4,vptr]] and len(frees)==int(deleting)
   if not deleting:assert bytes(u.mem_read(receiver,64))==struct.pack('<I',vptr)+initial[4:]
   rows.append({'original':t,'seed':seed,'writes':writes,'allocator_boundary_model':frees,'returned_receiver':u.reg_read(UC_ARM_REG_R0)==receiver,'vptr_symbol':'_ZTVN4Core9FormatterE+8'})
 return rows

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--exe',required=True);p.add_argument('--object',required=True);p.add_argument('--fixtures',required=True);p.add_argument('--out',required=True);a=p.parse_args()
 fixture=json.loads(Path(a.fixtures).read_text());targets=fixture['targets']
 for path,h in fixture['source_bindings'].items():assert sha(path)==h,path
 assert run(['git','-C','third_party/ccl-framework','rev-parse','HEAD']).strip()==fixture['provider_commit']
 # Inspect both canonical production object and executable, preserving compiler-specific limits.
 symbols={}
 for path in (a.object,a.exe):
  names=run(['nm','--defined-only',path]);text=''
  for v in ('D0','D1'):
   name='_ZN8Presonus5Mixer15NumberPrepender'+v+'Ev';assert name in {line.split()[-1] for line in names.splitlines() if line.split()}
   text+=run(['objdump','-dr','--disassemble='+name,path])
  assert '_ZdlPvm' in text or '__wrap__ZdlPvm' in text
  symbols[path]={'sha256':sha(path),'disassembly':text}
 rows=native();assert rows==fixture['native_cases']
 output=run([a.exe]);assert output==fixture['portable_output']
 receipt={'original_ARM_cases':len(rows),'host_cases':len(output.splitlines()),'readiness_admitted':False,'fixture_sha256':sha(a.fixtures),'symbols':symbols,'limitations':fixture['differences']}
 out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps({'original_ARM_cases':len(rows),'host_cases':len(output.splitlines())}))
