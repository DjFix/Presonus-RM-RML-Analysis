"""Offline exact application D0; imported delete is an explicit boundary.
No Core instructions, native allocator instructions, syscalls or device operations.
Writes only a caller-selected fresh scratch receipt, never input fixtures.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'uc-library').is_dir())
PACKET = Path(__file__).resolve().parent / 'targets'
ELF = ROOT / 'rootfs/RML16AI_Rack_13731/home/root/mixer'
OBJ, QUEUES, STACK, STOP = 0x1000000, 0x1010000, 0x1100000, 0x1200000

def sha(data):
    return hashlib.sha256(data).hexdigest()

def generate():
    target = json.loads((PACKET / 'TASK.json').read_text())['targets'][0]
    raw = ELF.read_bytes()
    assert sha(raw) == target['elf']
    with ELF.open('rb') as f:
        elf = ELFFile(f)
        candidates = [s for s in elf.get_section_by_name('.symtab').iter_symbols() if s.name == target['mangled']]
        assert len(candidates) == 1
        symbol = candidates[0]
        section = elf.get_section(symbol['st_shndx'])
        offset = section['sh_offset'] + symbol['st_value'] - section['sh_addr']
        assert (symbol['st_value'], symbol['st_size'], section.name, offset) == (target['address'], target['size'], '.text', target['file_offset'])
        assert sha(raw[offset:offset+symbol['st_size']]) == target['sha256']
        plt = elf.get_section_by_name('.plt')
        rels = elf.get_section_by_name('.rel.plt')
        dyn = elf.get_section(rels['sh_link'])
        index, remainder = divmod(0xac10 - plt['sh_addr'] - 20, 12)
        assert remainder == 0
        relocation = list(rels.iter_relocations())[index]
        assert dyn.get_symbol(relocation['r_info_sym']).name == '_ZdlPv'
        assert relocation['r_offset'] == 4536376
        segments = [(s['p_vaddr'], s.data()) for s in elf.iter_segments() if s['p_type'] == 'PT_LOAD']
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.mem_map(0, 0x800000)
    for address, data in segments:
        uc.mem_write(address, data)
    uc.mem_protect(0, 0x800000, 5)
    for address, size in [(OBJ, 0x1000), (QUEUES, 0x1000), (STACK, 0x10000), (STOP, 0x1000)]:
        uc.mem_map(address, size)
    uc.mem_write(OBJ, b'\xa5' * 128)
    uc.mem_write(OBJ + 4, struct.pack('<II', QUEUES, QUEUES + 0x100))
    before = bytes(range(256)) * 2
    uc.mem_write(QUEUES, before)
    uc.reg_write(UC_ARM_REG_R0, OBJ)
    uc.reg_write(UC_ARM_REG_SP, STACK + 0xff00)
    uc.reg_write(UC_ARM_REG_LR, STOP)
    writes, pcs, deletes = [], [], []
    live = {OBJ}
    def write(machine, access, address, size, value, data):
        if OBJ <= address and address + size <= OBJ + 128:
            writes.append([address - OBJ, size, value])
        else:
            assert STACK <= address and address + size <= STACK + 0x10000
    def code(machine, address, size, data):
        if address == STOP:
            machine.emu_stop()
            return
        if address == 0xac10:
            pointer = machine.reg_read(UC_ARM_REG_R0)
            assert pointer == OBJ and pointer in live
            assert bytes(machine.mem_read(pointer, 4)) == struct.pack('<I', 0x3685c8)
            live.remove(pointer)
            deletes.append(pointer)
            machine.mem_unmap(OBJ, 0x1000)
            machine.reg_write(UC_ARM_REG_PC, machine.reg_read(UC_ARM_REG_LR))
            return
        assert target['address'] <= address and address + size <= target['address'] + target['size']
        pcs.append(address)
    uc.hook_add(UC_HOOK_MEM_WRITE, write)
    uc.hook_add(UC_HOOK_CODE, code)
    uc.emu_start(target['address'], STOP, count=100)
    assert uc.reg_read(UC_ARM_REG_PC) == STOP
    assert uc.reg_read(UC_ARM_REG_R0) == OBJ
    assert writes == [[0, 4, 0x3685c8]] and deletes == [OBJ] and not live
    assert bytes(uc.mem_read(QUEUES, len(before))) == before
    return {'original': target, 'range_verified': True, 'instructions': pcs, 'object_writes': writes, 'delete_calls': deletes, 'live_after': False, 'borrowed_queue_sentinels_unchanged': True, 'delete_binding': {'entry': 0xac10, 'symbol': '_ZdlPv', 'relocation_offset': 4536376}, 'domain': 'one initialized live guest object; actual original application instructions; imported delete boundary retires/unmaps allocation; no allocator internals or Core bodies executed', 'producer_sha256': sha(Path(__file__).read_bytes())}

if __name__ == '__main__':
    destination = Path(sys.argv[1]).resolve()
    assert destination.is_relative_to(ROOT / 'temp/recovery-work')
    with destination.open('x') as output:
        json.dump(generate(), output, indent=2)
        output.write('\n')
