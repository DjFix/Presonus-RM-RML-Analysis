"""Run original ARM D0 and D1 with an instrumented allocator boundary."""

import argparse
import ctypes
import hashlib
import io
import json
import os
import struct
from pathlib import Path

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

ROOT = Path(os.environ.get("FRCH_REPOSITORY", str(Path(__file__).resolve().parents[4])))
ELF = ROOT / "rootfs/RML16AI_Rack_13731/home/root/mixer"
SUPPLEMENT = ROOT / "temp/recovery-work/control10x20-after-4fed70d11/packeting/g02-offline-runtime-supplement01"
SUPPLEMENT_SHA = "429eec958ee7632abc59e5604a9cf575149cdafbaf3264c4b39a386ae74d5966"
RUNTIME_BASE = 0x1000000

ELF_SHA = "9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07"
D0 = "_ZN28FileRequestCompletionHandlerD0Ev"
D1 = "_ZN28FileRequestCompletionHandlerD1Ev"
RANGE_SHA = "3e5e6147d9494764eda7d311eaa35b1b2270401d84c518d0d204d835a04bb3b6"


def map_delete_provider(guest):
    raw = (SUPPLEMENT / "SUPPLEMENT.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SUPPLEMENT_SHA
    plan = json.loads(raw)["plans"][1]
    library = plan["bound_libraries"]["usr/lib/libstdc++.so.6"]
    data = (SUPPLEMENT / "rootfs/RML16AI_Rack_13731/usr/lib/libstdc++.so.6.0.10").read_bytes()
    assert hashlib.sha256(data).hexdigest() == library["sha256"]
    elf = ELFFile(io.BytesIO(data))
    dynsym = elf.get_section_by_name(".dynsym")
    symbol, = dynsym.get_symbol_by_name("_ZdlPv")
    section = elf.get_section(symbol["st_shndx"])
    address, size = symbol["st_value"], symbol["st_size"]
    offset = section["sh_offset"] + address - section["sh_addr"]
    record = plan["runtime_symbol"]
    assert (address, size, section.name, offset) == (
        record["address"], record["size"], record["section"], record["file_offset"])
    assert hashlib.sha256(data[offset:offset+size]).hexdigest() == record["body_sha256"]

    segments = [segment for segment in elf.iter_segments() if segment["p_type"] == "PT_LOAD"]
    end = max(segment["p_vaddr"] + segment["p_memsz"] for segment in segments)
    guest.mem_map(RUNTIME_BASE, (end + 0xfff) & ~0xfff)
    for segment in segments:
        guest.mem_write(RUNTIME_BASE + segment["p_vaddr"], segment.data())
    plt = elf.get_section_by_name(".plt")
    free_slot, = [i for i, row in enumerate(elf.get_section_by_name(".rel.plt").iter_relocations())
                  if dynsym.get_symbol(row["r_info_sym"]).name == "free"]
    free_entry = RUNTIME_BASE + plt["sh_addr"] + 20 + 12 * free_slot
    return (RUNTIME_BASE + address, free_entry,
            dict(record, library_sha256=library["sha256"], supplement_sha256=SUPPLEMENT_SHA))


def observe():
    data = ELF.read_bytes()
    assert hashlib.sha256(data).hexdigest() == ELF_SHA
    elf = ELFFile(io.BytesIO(data))
    table = elf.get_section_by_name(".symtab")

    def symbol(name):
        item, = table.get_symbol_by_name(name)
        return item

    def original(name):
        item = symbol(name)
        section = elf.get_section(item["st_shndx"])
        address, size = item["st_value"], item["st_size"]
        offset = section["sh_offset"] + address - section["sh_addr"]
        return dict(mangled=name, section=section.name, address=address, size=size,
                    file_offset=offset, range_sha256=hashlib.sha256(data[offset:offset+size]).hexdigest())

    d0, d1 = original(D0), original(D1)
    assert (d0["section"], d0["address"], d0["size"], d0["file_offset"], d0["range_sha256"]) == (
        ".text", 0x58f5c, 44, 0x50f5c, RANGE_SHA)
    assert (d1["section"], d1["address"], d1["size"]) == (".text", 0x58f40, 28)

    segments = [segment for segment in elf.iter_segments() if segment["p_type"] == "PT_LOAD"]
    begin = min(segment["p_vaddr"] for segment in segments) & ~0xfff
    end = max(segment["p_vaddr"] + segment["p_memsz"] for segment in segments)
    guest = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    guest.mem_map(begin, ((end + 0xfff) & ~0xfff) - begin)
    for segment in segments:
        guest.mem_write(segment["p_vaddr"], segment.data())
    guest.mem_map(0x800000, 0x4000)

    receiver = 0x900000
    app_vptr = symbol("_ZTV28FileRequestCompletionHandler")["st_value"] + 8
    base_vptr = symbol("_ZTVN4Core8Portable23FileIOCompletionHandlerE")["st_value"] + 8
    assert struct.unpack("<2I", guest.mem_read(app_vptr, 8)) == (d1["address"], d0["address"])
    plt = elf.get_section_by_name(".plt")
    rel = elf.get_section_by_name(".rel.plt")
    dynsym = elf.get_section(rel["sh_link"])
    delete_slot, = [i for i, row in enumerate(rel.iter_relocations())
                   if dynsym.get_symbol(row["r_info_sym"]).name == "_ZdlPv"]
    delete_entry = plt["sh_addr"] + 20 + 12 * delete_slot
    assert delete_entry == 0xac10

    native_delete, native_free, provider = map_delete_provider(guest)
    allocator = ctypes.CDLL("libc.so.6")
    alloc = allocator.malloc
    alloc.argtypes, alloc.restype = [ctypes.c_size_t], ctypes.c_void_p
    delete = allocator.free
    delete.argtypes, delete.restype = [ctypes.c_void_p], None
    live = {}
    events = []
    visits = []

    def release(uc, address):
        delete(live.pop(address))
        uc.mem_unmap(address, 0x1000)

    def trace(uc, pc, _size, _user):
        if pc == delete_entry:
            assert uc.reg_read(UC_ARM_REG_R0) == receiver
            uc.reg_write(UC_ARM_REG_PC, native_delete)
        if pc == native_delete:
            visits.append(pc - RUNTIME_BASE)
        if pc == native_free:
            address = uc.reg_read(UC_ARM_REG_R0)
            assert address == receiver
            vptr, = struct.unpack("<I", uc.mem_read(address, 4))
            assert vptr == base_vptr
            release(uc, address)
            events.append(dict(pc=pc - RUNTIME_BASE, receiver=address, vptr=vptr,
                               heap_released=True))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def run(target):
        allocated = alloc(4)
        assert allocated
        live[receiver] = allocated
        guest.mem_map(receiver, 0x1000)
        guest.mem_write(receiver, struct.pack("<I", app_vptr))
        guest.reg_write(UC_ARM_REG_SP, 0x804000)
        guest.reg_write(UC_ARM_REG_LR, 0x800000)
        guest.reg_write(UC_ARM_REG_R0, receiver)
        guest.emu_start(target, 0x800000, count=100)
        assert guest.reg_read(UC_ARM_REG_PC) == 0x800000
        assert guest.reg_read(UC_ARM_REG_R0) == receiver

    guest.hook_add(UC_HOOK_CODE, trace)
    run(d1["address"])
    d1_vptr, = struct.unpack("<I", guest.mem_read(receiver, 4))
    assert receiver in live and d1_vptr == base_vptr and not events
    release(guest, receiver)

    run(d0["address"])
    assert receiver not in live and len(events) == len(visits) == 1
    assert not any(start <= receiver <= end for start, end, _ in guest.mem_regions())
    return dict(elf_sha256=ELF_SHA, deleting=d0, complete=d1,
                vtable_address_point=app_vptr, base_vtable_address_point=base_vptr,
                complete_vptr=d1_vptr, complete_deallocations=0, deleting_events=events,
                deleting_provider=provider, original_delete_entries=visits)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path)
    args = parser.parse_args()
    observed = observe()
    if args.fixtures:
        assert observed == json.loads(args.fixtures.read_text()), "native lifecycle fixture mismatch"
        print("ARM D0 guest deallocation and ARM sibling D1 non-deallocation reproduced")
    else:
        print(json.dumps(observed, indent=2))
