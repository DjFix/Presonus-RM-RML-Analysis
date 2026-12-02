"""Exact original app instructions, with explicit imported-delete boundary model."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
from elftools.elf.elffile import ELFFile
import unicorn
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC
BASE=Path('evidence/recovery/2026-12-03/compiled-next-queue04')
PACKET=BASE/'packets/formatter_lifecycle'
def sha(data): return hashlib.sha256(data).hexdigest()
def observe(packet=PACKET, expansion=BASE/'expansions01/SYMBOL-IDENTITIES.json'):
    packet=Path(packet)
    task=json.loads((packet/'TASK.json').read_text())
    expansions=json.loads(Path(expansion).read_text())['roles']
    images={}; result=[]
    for original in task['targets']:
        role=expansions[original['role']]
        if original['elf'] not in images:
            image=Path(role['elf_path']).read_bytes()
            assert sha(image)==original['elf']
            images[original['elf']]=image
        image=images[original['elf']];elf=ELFFile(BytesIO(image));symbols=elf.get_section_by_name('.symtab')
        symbol,=symbols.get_symbol_by_name(original['mangled']);section=elf.get_section(symbol['st_shndx'])
        offset=section['sh_offset']+symbol['st_value']-section['sh_addr']
        assert section.name==original['section'] and offset==original['file_offset']
        assert symbol['st_value']==original['address'] and symbol['st_size']==original['size']
        body=image[offset:offset+original['size']]
        assert sha(body)==original['sha256'] and body==Path(original['binary']).read_bytes()
        table,=symbols.get_symbol_by_name('_ZTVN4Core9FormatterE');point=table['st_value']+8
        assert struct.unpack('<I',body[-4:])[0]==point
        endpoint=0xad5c if original['role']=='client' else 0xac10
        imported,=[s for s in symbols.iter_symbols() if s.name=='_ZdlPv@@GLIBCXX_3.4' and s['st_value']==endpoint]
        assert imported['st_shndx']=='SHN_UNDEF'
        cases=[]
        for index in range(3):
            receiver=0x20000000+index*0x2000;stack=0x21001000;end=0x22000000
            model=unicorn.Uc(unicorn.UC_ARCH_ARM,unicorn.UC_MODE_ARM)
            pages=set()
            for address in (original['address'],original['address']+len(body)-1,receiver,stack-4096,end,endpoint):
                page=address&~4095
                if page not in pages:model.mem_map(page,4096);pages.add(page)
            model.mem_write(original['address'],body)
            initial=struct.pack('<I',0x87654321)+bytes((index*41+j)%256 for j in range(4,64))
            model.mem_write(receiver,initial);writes=[];calls=[];released=[];instructions=[]
            def code(_,pc,width,_arg):
                if pc==endpoint:
                    pointer=model.reg_read(UC_ARM_REG_R0)
                    before=bytes(model.mem_read(receiver,64))
                    assert pointer==receiver and before==struct.pack('<I',point)+initial[4:]
                    calls.append({'symbol':'_ZdlPv@@GLIBCXX_3.4','address':pc,'receiver':pointer,'memory_before_release':before.hex()})
                    model.mem_unmap(receiver,4096);released.append(receiver)
                    model.reg_write(UC_ARM_REG_PC,model.reg_read(UC_ARM_REG_LR))
                else:
                    assert original['address']<=pc<original['address']+original['size']-4
                    instructions.append(pc)
            def write(_,access,address,width,value,_arg):
                if receiver<=address<receiver+4096:writes.append([address,width,value])
                else:assert stack-4096<=address<stack
            model.hook_add(unicorn.UC_HOOK_CODE,code);model.hook_add(unicorn.UC_HOOK_MEM_WRITE,write)
            model.reg_write(UC_ARM_REG_R0,receiver);model.reg_write(UC_ARM_REG_SP,stack);model.reg_write(UC_ARM_REG_LR,end)
            model.emu_start(original['address'],end,count=100)
            assert model.reg_read(UC_ARM_REG_PC)==end and model.reg_read(UC_ARM_REG_SP)==stack
            assert writes==[[receiver,4,point]] and released==[receiver] and len(calls)==1
            cases.append({'index':index,'receiver':receiver,'initial_memory':initial.hex(),'writes':writes,'calls':calls,'released':released,'instruction_addresses':instructions,'returned_receiver':model.reg_read(UC_ARM_REG_R0)})
        result.append({'original':original,'provider_vtable':table['st_value'],'provider_address_point':point,'cases':cases})
    return {'unicorn_version':unicorn.__version__,'domain':'36 app D0 executions; imported allocator is a boundary model that observes state and really unmaps receiver. Core code and native allocator implementation excluded.','targets':result}
if __name__=='__main__':print(json.dumps(observe(),indent=2))
