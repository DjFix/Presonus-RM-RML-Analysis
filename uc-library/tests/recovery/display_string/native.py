"""Execute only the bound original ARM app range; libc calls are explicit models."""
import hashlib
import struct
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
from elftools.elf.elffile import ELFFile

ELF_HASH = '304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0'
RANGE_HASH = 'acab3c22baa0780be8d403edd2fa6cad32f5763458a914917813eaae1bd7a34d'

def load(path):
    data = Path(path).read_bytes()
    assert hashlib.sha256(data).hexdigest() == ELF_HASH
    with open(path, 'rb') as stream:
        elf = ELFFile(stream)
        section = elf.get_section(12)
        offset = section['sh_offset'] + 0x64210 - section['sh_addr']
        assert offset == 0x5c210 and section.name == '.text'
    code = data[offset:offset + 308]
    assert hashlib.sha256(code).hexdigest() == RANGE_HASH
    return code

def execute(code, case):
    count, cursor, length, font, x, y, r, g, b, a, encoded = case
    text = None if encoded == '-' else bytes.fromhex('' if encoded == 'e' else encoded)
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.mem_map(0x60000, 0x10000); uc.mem_write(0x64210, code)
    uc.mem_map(0xb000, 0x1000)
    uc.mem_map(0x100000, 0x20000)
    obj, commands, storage, fontptr, color, source, sp, stop = (0x100000, 0x102000, 0x104000, 0x106000, 0x107000, 0x108000, 0x11e000, 0x6f000)
    def w(addr, value): uc.mem_write(addr, struct.pack('<I', value & 0xffffffff))
    w(obj + 4, commands); w(obj + 8, count); w(obj + 0x3f4, storage); w(obj + 0x3f8, cursor)
    uc.mem_write(commands, b'\xa5' * 1000); uc.mem_write(storage, b'\xa5' * 3200)
    w(fontptr + 32, font); uc.mem_write(color, bytes((r,g,b,a)))
    if text is not None: uc.mem_write(source, text + b'\0')
    w(sp, 0 if text is None else source); w(sp + 4, length); w(sp + 8, color)
    for reg, value in ((UC_ARM_REG_R0,obj),(UC_ARM_REG_R1,fontptr),(UC_ARM_REG_R2,x),(UC_ARM_REG_R3,y),(UC_ARM_REG_SP,sp),(UC_ARM_REG_LR,stop)):
        uc.reg_write(reg, value & 0xffffffff)
    calls = []
    def hook(uc, address, size, _):
        if address == stop: uc.emu_stop()
        elif address == 0xb02c:
            ptr=uc.reg_read(UC_ARM_REG_R0); n=0
            while bytes(uc.mem_read(ptr+n,1)) != b'\0': n+=1
            calls.append(['strlen',n]); uc.reg_write(UC_ARM_REG_R0,n); uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
        elif address == 0xb170:
            dst,src,n=[uc.reg_read(z) for z in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
            uc.mem_write(dst,bytes(uc.mem_read(src,n))); calls.append(['strncpy',n]); uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    uc.hook_add(UC_HOOK_CODE,hook); uc.emu_start(0x64210,stop+4,count=10000)
    assert uc.reg_read(UC_ARM_REG_PC) == stop
    command = bytearray(uc.mem_read(commands,1000))
    edges=[]
    if count < 50 and cursor < 50:
        pointer=struct.unpack_from('<I',command,count*20+4)[0]
        assert pointer == storage + cursor*64
        edges.append({'command':count,'text_slot':cursor,'native_pointer':pointer})
        struct.pack_into('<I',command,count*20+4,cursor+1)
    result = f"{struct.unpack('<I',uc.mem_read(obj+8,4))[0]} {struct.unpack('<I',uc.mem_read(obj+0x3f8,4))[0]} {command.hex()} {bytes(uc.mem_read(storage,3200)).hex()}"
    return result, {'calls':calls,'pointer_edges':edges}

def cases():
    for count,cursor in ((0,0),(49,0),(50,0),(51,49),(0,49),(0,50),(49,50),(50,50)):
        for length in (-1,0,63,64):
            for text in ('-','e','61',('c3a9'*40)):
                yield [count,cursor,length,-70001,-65537,131071,1,127,255,0,text]
