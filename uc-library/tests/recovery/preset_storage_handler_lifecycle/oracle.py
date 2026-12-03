"""Bounded original application execution; allocator is an explicit call boundary.
No native Core body, allocator implementation, device or syscall executes.
"""
import hashlib
import json
from pathlib import Path
import struct
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_PC, UC_ARM_REG_SP, UC_ARM_REG_LR

ROOT = Path(__file__).resolve().parents[4]
ELF = ROOT / 'rootfs/RML16AI_Rack_13731/home/root/mixer'

def generate(fixture):
    targets = fixture['ranges']
    blob = ELF.read_bytes()
    assert hashlib.sha256(blob).hexdigest() == targets[0]['elf']
    cases = []
    with ELF.open('rb') as handle:
        elf = ELFFile(handle)
        for target in targets:
            entries = elf.get_section_by_name('.symtab').get_symbol_by_name(target['mangled'])
            assert entries
            symbol = entries[0]
            section = elf.get_section(symbol['st_shndx'])
            offset = section['sh_offset'] + symbol['st_value'] - section['sh_addr']
            assert (symbol['st_value'], symbol['st_size'], offset) == (target['address'], target['size'], target['file_offset'])
            code = blob[offset:offset + target['size']]
            assert hashlib.sha256(code).hexdigest() == target['sha256']
            for seed in (0x19, 0xA7):
                uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
                base = target['address'] & ~0xFFF
                uc.mem_map(base, 0x1000)
                uc.mem_write(target['address'], code)
                uc.mem_map(0xA000, 0x1000)
                obj, stack, stop = 0x1000000, 0x9000000, 0x100F000
                uc.mem_map(obj, 0x10000)
                uc.mem_map(stack, 0x10000)
                before = bytes([seed]) * 64
                uc.mem_write(obj, before)
                pcs, writes, calls = [], [], []
                deleting = 'D0Ev' in target['mangled']
                limit = target['address'] + target['size'] - 4
                def instruction(u, pc, size, unused):
                    if pc == stop:
                        u.emu_stop()
                    elif pc == 0xAC10:
                        assert deleting and u.reg_read(UC_ARM_REG_R0) == obj
                        calls.append(dict(target='_ZdlPv', receiver=obj))
                        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
                    else:
                        assert target['address'] <= pc < limit, hex(pc)
                        pcs.append(pc)
                def write(u, access, addr, size, value, unused):
                    if obj <= addr < obj + 64:
                        assert addr == obj and size == 4
                        writes.append([0, size, value])
                    else:
                        assert stack <= addr and addr + size <= stack + 0x10000
                uc.hook_add(UC_HOOK_CODE, instruction)
                uc.hook_add(UC_HOOK_MEM_WRITE, write)
                uc.reg_write(UC_ARM_REG_R0, obj)
                uc.reg_write(UC_ARM_REG_SP, stack + 0x8000)
                uc.reg_write(UC_ARM_REG_LR, stop)
                uc.emu_start(target['address'], stop + 4, count=100)
                assert uc.reg_read(UC_ARM_REG_PC) == stop
                assert writes == [[0, 4, 0x16EBE0]]
                assert uc.mem_read(obj + 4, 60) == before[4:]
                assert len(calls) == int(deleting)
                assert uc.reg_read(UC_ARM_REG_R0) == obj
                cases.append(dict(mangled=target['mangled'], seed=seed, writes=writes,
                                  calls=calls, executed_pcs=pcs, non_vptr_bytes_preserved=True))
    return dict(elf_sha256=targets[0]['elf'], ranges=targets, cases=cases,
                limitation='Synthetic readable receiver/stack, actual app instructions only. Delete observed at real call boundary, not native allocator execution. No Core native body, layout, ARM ABI interoperability or hardware claim.')

