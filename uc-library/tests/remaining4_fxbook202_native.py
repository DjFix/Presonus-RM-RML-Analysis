"""Execute original Book constructor/add/D2, Page D0 and both FXBook variants."""
import argparse,hashlib,io,json,pathlib,re,struct
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC

def main():
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args();elfpath=pathlib.Path('rootfs/RML16AI_Rack_13731/home/root/mixer');data=elfpath.read_bytes();assert hashlib.sha256(data).hexdigest()=='9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
 elf=ELFFile(io.BytesIO(data));text=pathlib.Path('evidence/recovery/2026-12-03/implementation-intake-plan-final/work/final-remainder-after-next47/scoped-fxbook2-context01/ELF_CONTEXT.md').read_text();ranges=[]
 for line in text.splitlines():
  if line.startswith('{"elf_sha256"'):
   x=json.loads(line)
   if 'range_sha256' not in x:continue
   section=elf.get_section(x['section_index']);off=section['sh_offset']+x['address']-section['sh_addr'];assert off==x['file_offset'];assert hashlib.sha256(data[off:off+x['size']]).hexdigest()==x['range_sha256'];ranges.append(x)
 rows=[]
 for variant in (0,1):
  for mask in ('','0','1','101','0'*32,'1'*32,'10'*16):
   u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0x8000,0x500000)
   for seg in elf.iter_segments():
    if seg['p_type']=='PT_LOAD':u.mem_write(seg['p_vaddr'],seg.data())
   u.mem_map(0x1000000,0x20000);this=0x1000000;pagebase=0x1001000;vt=0x1010000;stop=0x1011000;trace=[]
   w=lambda addr,val:u.mem_write(addr,struct.pack('<I',val));r=lambda addr:struct.unpack('<I',u.mem_read(addr,4))[0]
   w(vt+4,623552)
   def hook(uc,addr,size,user):
    if addr==44048:
     receiver=uc.reg_read(UC_ARM_REG_R0);trace.append(-1 if receiver==this else (receiver-pagebase)//0x100);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    elif addr==stop:uc.emu_stop()
   u.hook_add(UC_HOOK_CODE,hook)
   def call(addr,arg=0):
    u.reg_write(UC_ARM_REG_SP,0x101f000);u.reg_write(UC_ARM_REG_LR,stop);u.reg_write(UC_ARM_REG_R0,this);u.reg_write(UC_ARM_REG_R1,arg);u.emu_start(addr,stop,count=20000);assert u.reg_read(UC_ARM_REG_PC)==stop
   call(621624,17)
   for i,bit in enumerate(mask):
    ptr=pagebase+i*0x100;w(ptr,vt);w(ptr+0x48,ptr+0x80);w(ptr+0x4c,0);call(621960,ptr if bit=='1' else 0)
   # Full insertion must retain caller ownership and preserve count.
   if len(mask)==32:call(621960,pagebase+32*0x100)
   count=r(this+8);call(453768 if variant==0 else 453672)
   rows.append({'variant':variant,'mask':mask or '-', 'count':count,'delete_trace':trace})
 out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True);(out/'fxbook-fixture.json').write_text(json.dumps({'ranges':ranges,'rows':rows,'boundary':'Real original Page D0 runs with zero child roster; allocator import records actual receiver. Child Element destruction covered by host provider separately.'},indent=2)+'\n');(out/'fxbook-fixture.txt').write_text(''.join(f"{x['variant']} {x['mask']} {x['count']} {','.join(map(str,x['delete_trace'])) or '-'}\n" for x in rows));print('native ARM lifecycle cases',len(rows))
if __name__=='__main__':main()
