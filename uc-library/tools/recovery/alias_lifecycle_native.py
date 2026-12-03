"""Execute original ARM destructor instructions up to the external boundaries."""
import hashlib
import json
import struct
from pathlib import Path

import unicorn as uc
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

BASE_DESTRUCTOR = "_ZN4Core8Portable9ComponentD2Ev"


def run_native(root, targets):
    path = Path(root) / targets[0]["elf_path"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with path.open("rb") as stream:
        elf = ELFFile(stream)
        symbols = elf.get_section_by_name(".symtab")
        base, = symbols.get_symbol_by_name(BASE_DESTRUCTOR)
        slots = []
        for section in elf.iter_sections():
            if isinstance(section, RelocationSection):
                table = elf.get_section(section["sh_link"])
                for reloc in section.iter_relocations():
                    symbol = table.get_symbol(reloc["r_info_sym"])
                    if symbol.name == "_ZdlPv" and reloc["r_info_type"] == 22:
                        slots.append((reloc["r_offset"], symbol["st_value"]))
        (delete_slot, delete_plt), = slots
        segments = [(seg["p_vaddr"], seg.data()) for seg in elf.iter_segments()
                    if seg["p_type"] == "PT_LOAD"]
        ranges = []
        for target in targets:
            assert digest == target["elf"]
            symbol, = symbols.get_symbol_by_name(target["mangled"])
            address, size, section_index = (
                symbol[key] for key in ("st_value", "st_size", "st_shndx")
            )
            assert (address, size, section_index) == tuple(
                target[key] for key in ("address", "size", "section")
            )
            section = elf.get_section(section_index)
            offset = section["sh_offset"] + address - section["sh_addr"]
            stream.seek(offset)
            blob = stream.read(size)
            assert section.name == target["section_name"] and offset == target["file_offset"]
            assert blob.hex() == target["range_hex"]
            assert hashlib.sha256(blob).hexdigest() == target["range_sha256"]
            ranges.append(target)

    cases = []
    for variant, target in enumerate(ranges):
        for receiver in (0x1001000, 0x1009000):
            machine = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_ARM)
            machine.mem_map(0, 0x500000)
            for address, data in segments:
                machine.mem_write(address, data)
            machine.mem_map(receiver, 0x1000)
            machine.mem_map(0x1010000, 0x10000)
            stop, delete_boundary = 0x1011000, 0x1012000
            machine.mem_write(delete_slot, struct.pack("<I", delete_boundary))
            trace, stores = [], []
            start = target["address"]

            def on_code(emulator, pc, width, _):
                if pc == base["st_value"] or pc == delete_boundary:
                    argument = emulator.reg_read(UC_ARM_REG_R0)
                    trace.append({
                        "callee": BASE_DESTRUCTOR if pc == base["st_value"] else "_ZdlPv",
                        "callee_address": pc, "receiver": argument,
                        "return": emulator.reg_read(UC_ARM_REG_LR),
                    })
                    if pc == delete_boundary:
                        assert argument == receiver
                        emulator.mem_unmap(argument, 0x1000)
                    emulator.reg_write(UC_ARM_REG_PC, emulator.reg_read(UC_ARM_REG_LR))
                else:
                    assert (
                        start <= pc and pc + width <= start + target["size"]
                        or delete_plt <= pc < delete_plt + 12
                    ), hex(pc)

            def on_write(_emulator, _access, address, width, value, _):
                if receiver <= address < receiver + 0x1000:
                    stores.append([address - receiver, width, value])

            machine.hook_add(uc.UC_HOOK_CODE, on_code)
            machine.hook_add(uc.UC_HOOK_MEM_WRITE, on_write)
            machine.reg_write(UC_ARM_REG_R0, receiver)
            machine.reg_write(UC_ARM_REG_SP, 0x101F000)
            machine.reg_write(UC_ARM_REG_LR, stop)
            machine.emu_start(start, stop, count=128)
            assert machine.reg_read(UC_ARM_REG_PC) == stop
            assert [call["callee"] for call in trace] == (
                [BASE_DESTRUCTOR, "_ZdlPv"] if variant == 0 else [BASE_DESTRUCTOR]
            )
            assert all(call["receiver"] == receiver for call in trace)
            try:
                machine.mem_read(receiver, 4)
                released = False
            except uc.UcError as error:
                assert error.errno == uc.UC_ERR_READ_UNMAPPED
                released = True
            assert released == (variant == 0)
            assert [entry[:2] for entry in stores] == [[0, 4], [4, 4]], stores
            cases.append(dict(variant=variant, receiver=receiver, trace=trace,
                              stores=stores, modeled_release=released))
    return dict(elf_sha256=digest, ranges=ranges, cases=cases, unicorn=uc.__version__,
                base_address=base["st_value"], delete_plt=delete_plt,
                delete_slot=delete_slot)
