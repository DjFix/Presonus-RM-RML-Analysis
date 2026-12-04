"""Bounded authentic ARM callback oracle; CCL remove/getParam are explicit boundaries."""
import argparse, hashlib, io, json, pathlib, struct
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

def main():
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args()
 ctx=json.loads(pathlib.Path('temp/recovery-work/sqlite-issued/remaining4-field-fxbook02/remaining4_field02/CONTEXT.json').read_text());rows=[];ranges=[]
 for item in ctx['originals']:
  o=item['original'];data=pathlib.Path(o['elf_path']).read_bytes();assert hashlib.sha256(data).hexdigest()==o['elf']
  elf=ELFFile(io.BytesIO(data));sec=elf.get_section(o['section']);offset=sec['sh_offset']+o['address']-sec['sh_addr'];body=data[offset:offset+o['size']];assert hashlib.sha256(body).hexdigest()==o['range_sha256'];ranges.append(dict(o,file_offset_verified=offset))
  for cached in range(3):
   for sender in (1,2):
    for result in range(3):
     for msg in (-1,0,3,4,5,6):
      u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0x10000,0x200000);u.mem_write(o['address'],body);u.mem_map(0x400000,0x10000)
      this=0x400000;vtable=0x404000;get=0x405000;stop=0x406000;ptr=lambda x:0 if x==0 else 0x407000+x*256
      w=lambda addr,val:u.mem_write(addr,struct.pack('<I',val));r=lambda addr:struct.unpack('<I',u.mem_read(addr,4))[0]
      w(this,vtable);w(vtable+0x28,get);w(this+0x980,ptr(cached));w(this+0x74,0);calls=[]
      remove=1172192 if o['role']=='client' else 1164004
      def hook(uc,addr,size,user):
       if addr==get:
        calls.append('get');assert uc.reg_read(UC_ARM_REG_R0)==this;uc.reg_write(UC_ARM_REG_R0,ptr(result));uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
       elif addr==remove:
        assert uc.reg_read(UC_ARM_REG_R0)==ptr(sender);assert uc.reg_read(UC_ARM_REG_R1)==this+0x97c;calls.append('remove');uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
       elif addr==stop:uc.emu_stop()
      u.hook_add(UC_HOOK_CODE,hook);u.reg_write(UC_ARM_REG_SP,0x40f000);u.reg_write(UC_ARM_REG_LR,stop);u.reg_write(UC_ARM_REG_R0,this);u.reg_write(UC_ARM_REG_R1,ptr(sender));u.reg_write(UC_ARM_REG_R2,msg & 0xffffffff);u.emu_start(o['address'],stop,count=500)
      rows.append([o['role'],cached,sender,result,msg,0 if r(this+0x980)==0 else cached,r(this+0x74),calls.count('get'),calls.count('remove')])
 out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True);(out/'field-fixture.json').write_text(json.dumps({'ranges':ranges,'rows':rows,'boundary':'getParam virtual return is controlled; real CCL bodies excluded; removeObserver call receiver/conversion observed'},indent=2)+'\n');(out/'field-fixture.txt').write_text(''.join(' '.join(map(str,row[1:]))+'\n' for row in rows));print('native ARM cases',len(rows))
if __name__=='__main__':main()
