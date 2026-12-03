"""Execute the original application D2, leaving Core at its provider boundary."""

import hashlib
import json
import struct
from pathlib import Path

from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs
from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_ARM, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

ROOT = Path("/home/rs/projects/opencs/ai-line-analysis")
TASK = Path(__file__).resolve().parent.name
BASE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate():
    original = json.loads((BASE / "targeted-fixtures.json").read_text())["original"]
    path = ROOT / original["elf_path"]
    assert sha(path) == original["elf"]
    with path.open("rb") as stream:
        elf = ELFFile(stream)
        segment_data = [(s["p_vaddr"], s["p_memsz"], s.data())
                        for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
        symbols = elf.get_section_by_name(".symtab")

        def symbol(name):
            result, = symbols.get_symbol_by_name(name)
            return result

        target = symbol(original["mangled"])
        address, size = target["st_value"], target["st_size"]
        assert (address, size, target["st_shndx"]) == (
            original["address"], original["size"], original["section"])
        section = elf.get_section(target["st_shndx"])
        offset = address - section["sh_addr"]
        body = section.data()[offset:offset + size]
        assert offset + section["sh_offset"] == original["file_offset"]
        assert section.name == original["section_name"]
        assert body.hex() == original["range_hex"]
        assert hashlib.sha256(body).hexdigest() == original["range_sha256"]
        base_name = "_ZN4Core8Portable9ComponentD2Ev"
        base = symbol(base_name)["st_value"]
        vtable_name = "_ZTVN8Presonus2UC15ServerComponentE"
        vtable = symbol(vtable_name)
        vptrs = (vtable["st_value"] + 8, vtable["st_value"] + 68)
        assert all(value < vtable["st_value"] + vtable["st_size"] for value in vptrs)
        delete = {s["st_value"] for s in symbols.iter_symbols()
                  if s.name.startswith(("_ZdlPv", "_ZdaPv")) and s["st_value"]}
        assert delete

    receiver, stack, stop = 0x3000000, 0x4000000, 0x5000000
    rows = []
    for fill in (0, 0x55, 0xFF):
        machine = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        first = min(a for a, _, _ in segment_data) & ~4095
        last = (max(a + n for a, n, _ in segment_data) + 4095) & ~4095
        machine.mem_map(first, last - first)
        for a, _, data in segment_data:
            machine.mem_write(a, data)
        for a in (receiver, stack, stop):
            machine.mem_map(a, 0x10000)
        initial = bytes([fill]) * 512
        machine.mem_write(receiver, initial)
        machine.reg_write(UC_ARM_REG_R0, receiver)
        machine.reg_write(UC_ARM_REG_SP, stack + 0x8000)
        machine.reg_write(UC_ARM_REG_LR, stop)
        trace, calls, writes = [], [], []

        def visit(uc, pc, _size, _data):
            trace.append(pc)
            assert pc not in delete, f"unexpected delete at {pc:#x}"
            if pc == base:
                ptr = uc.reg_read(UC_ARM_REG_R0)
                assert ptr == receiver
                actual = struct.unpack("<II", uc.mem_read(ptr, 8))
                assert actual == vptrs
                calls.append({"symbol": base_name, "address": pc,
                              "receiver": ptr, "vptrs": list(actual)})
                uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
            else:
                assert address <= pc < address + size - 4, hex(pc)

        def record_write(_uc, _access, loc, width, value, _data):
            if receiver <= loc < receiver + len(initial):
                writes.append([loc - receiver, width, value])

        machine.hook_add(UC_HOOK_CODE, visit)
        machine.hook_add(UC_HOOK_MEM_WRITE, record_write)
        machine.emu_start(address, stop, count=100)
        assert machine.reg_read(UC_ARM_REG_PC) == stop
        assert machine.reg_read(UC_ARM_REG_SP) == stack + 0x8000
        assert len(calls) == 1 and writes == [[0, 4, vptrs[0]], [4, 4, vptrs[1]]]
        assert bytes(machine.mem_read(receiver, len(initial))) == (
            struct.pack("<II", *vptrs) + initial[8:])
        rows.append({"initial_fill": fill, "trace": trace, "calls": calls,
                     "receiver_writes": writes, "returned_to": stop,
                     "delete_entries": sorted(delete), "delete_calls": 0})
    return {"original": original, "cases": rows, "vtable": vtable_name,
            "instructions": [[i.address, i.mnemonic, i.op_str] for i in
                             Cs(CS_ARCH_ARM, CS_MODE_ARM).disasm(body[:-4], address)],
            "literal_hex": body[-4:].hex(),
            "boundary": "CCL Component D2 intercepted before its first instruction."}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    result = generate()
    with args.out.open("x") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
