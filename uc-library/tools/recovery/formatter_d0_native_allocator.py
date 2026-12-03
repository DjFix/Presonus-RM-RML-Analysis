"""Execute role-specific D0 through relocated firmware libc and libstdc++."""
import hashlib
import io
import json
from pathlib import Path
import struct
import sys

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_INTR
from unicorn.arm_const import (
    UC_ARM_REG_CPSR, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0,
    UC_ARM_REG_R7, UC_ARM_REG_SP,
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Image:
    def __init__(self, path, sha256, base=0):
        self.data = path.read_bytes()
        assert digest(self.data) == sha256, path
        self.elf = ELFFile(io.BytesIO(self.data))
        self.base = base

    def symbol(self, name, section=".dynsym"):
        matches = self.elf.get_section_by_name(section).get_symbol_by_name(name)
        return next(symbol for symbol in matches if symbol["st_shndx"] != "SHN_UNDEF")

    def address(self, name):
        return self.base + self.symbol(name)["st_value"]

    def load(self, arm):
        segments = [s for s in self.elf.iter_segments() if s["p_type"] == "PT_LOAD"]
        start = self.base + min(s["p_vaddr"] & ~4095 for s in segments)
        end = self.base + max((s["p_vaddr"] + s["p_memsz"] + 4095) & ~4095 for s in segments)
        arm.mem_map(start, end - start)
        for segment in segments:
            arm.mem_write(self.base + segment["p_vaddr"], segment.data())

    def relocate(self, arm, providers):
        for section in self.elf.iter_sections():
            if section.name not in (".rel.dyn", ".rel.plt"):
                continue
            symbols = self.elf.get_section(section["sh_link"])
            for rel in section.iter_relocations():
                address = self.base + rel["r_offset"]
                kind = rel["r_info_type"]
                if kind == 23:  # R_ARM_RELATIVE
                    put(arm, address, self.base + word(arm, address))
                elif kind in (2, 21, 22):  # ABS32, GLOB_DAT, JUMP_SLOT
                    symbol = symbols.get_symbol(rel["r_info_sym"])
                    value = providers.get(symbol.name)
                    if value is None and symbol["st_shndx"] != "SHN_UNDEF":
                        value = self.base + symbol["st_value"]
                    if value is not None:
                        put(arm, address, value + (word(arm, address) if kind == 2 else 0))
                    else:
                        put(arm, address, 0)


def word(arm, address):
    return struct.unpack("<I", arm.mem_read(address, 4))[0]


def put(arm, address, value):
    arm.mem_write(address, struct.pack("<I", value))


def call(arm, entry, argument):
    arm.reg_write(UC_ARM_REG_SP, 0x7100fff0)
    arm.reg_write(UC_ARM_REG_LR, 0x71010000)
    arm.reg_write(UC_ARM_REG_R0, argument)
    try:
        arm.emu_start(entry, 0x71010000, count=500000)
    except UcError as error:
        raise RuntimeError(f"{entry:#x}: PC={arm.reg_read(UC_ARM_REG_PC):#x} LR={arm.reg_read(UC_ARM_REG_LR):#x} {error}") from error
    assert arm.reg_read(UC_ARM_REG_PC) == 0x71010000, hex(entry)
    return arm.reg_read(UC_ARM_REG_R0)


def run_role(root, original, allocator, role, heap_base):
    app = Image(root / original["elf_path"], original["elf"])
    cxx = Image(root / allocator["operator_delete"]["path"], allocator["operator_delete"]["sha256"], 0x20000000)
    libc = Image(root / allocator["free"]["path"], allocator["free"]["sha256"], 0x30000000)
    loader_path = Path(allocator["free"]["path"]).with_name("ld-2.9.so")
    loader = Image(root / loader_path, "2f9c215d1ff20fd3ac9417eacfcd288a0bbf5cedb14117b7a5f92f69a17c3b67", 0x40000000)
    arm = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    arm.reg_write(UC_ARM_REG_CPSR, 0x10)
    for image in (app, cxx, libc, loader):
        image.load(arm)
    arm.mem_map(0x71000000, 0x10000)
    arm.mem_map(heap_base, 0x400000)
    heap_end = heap_base
    syscalls = []

    def syscall(uc, interrupt, _):
        nonlocal heap_end
        nr = uc.reg_read(UC_ARM_REG_R7)
        argument = uc.reg_read(UC_ARM_REG_R0)
        syscalls.append(nr)
        if nr != 45 or not (argument == 0 or heap_base <= argument < heap_base + 0x400000):
            raise RuntimeError(f"unexpected syscall {nr} interrupt {interrupt} argument {argument:#x}")
        if argument:
            heap_end = argument
        uc.reg_write(UC_ARM_REG_R0, heap_end)

    arm.hook_add(UC_HOOK_INTR, syscall)
    loader.relocate(arm, {})
    # Single-thread loader callbacks used by dladdr during allocator initialization.
    arm.mem_map(0x72000000, 0x1000)
    put(arm, 0x72000000, 0xe12fff1e)  # bx lr
    for offset in (0x548, 0x54c):
        put(arm, loader.address("_rtld_global") + offset, 0x72000000)
    # Linux ARM kuser_get_tls returns the modeled thread pointer.
    arm.mem_map(0xffff0000, 0x1000)
    arm.mem_map(0x73000000, 0x1000)
    put(arm, 0xffff0fe0, 0xe59f0000)  # ldr r0, [pc]
    put(arm, 0xffff0fe4, 0xe12fff1e)  # bx lr
    put(arm, 0xffff0fe8, 0x73000800)
    # ARM kuser_cmpxchg contract, serialized by the single-thread emulator.
    for index, instruction in enumerate((0xe5923000, 0xe0533000, 0x05821000, 0xe2730000, 0xe12fff1e)):
        put(arm, 0xffff0fc0 + 4 * index, instruction)
    libc.relocate(arm, {name: loader.address(name) for name in ("_rtld_global", "_rtld_global_ro", "__libc_enable_secure", "_dl_argv", "__tls_get_addr")})
    cxx.relocate(arm, {"free": libc.address("free")})
    app.relocate(arm, {"_ZdlPv": cxx.address("_ZdlPv")})
    address = original["address"]
    symbol = app.symbol(original["mangled"], ".symtab")
    section = app.elf.get_section(original["section"])
    offset = section["sh_offset"] + address - section["sh_addr"]
    assert symbol["st_value"] == address and symbol["st_size"] == original["size"]
    assert symbol["st_shndx"] == original["section"] and section.name == original["section_name"]
    assert offset == original["file_offset"]
    body = app.data[offset:offset + original["size"]]
    assert digest(body) == original["range_sha256"]
    assert bytes(arm.mem_read(address, len(body))) == body

    d1_symbol = app.symbol(original["mangled"].replace("D0Ev", "D1Ev"), ".symtab")
    d1 = d1_symbol["st_value"]
    malloc = libc.address("malloc")
    cxx_delete = cxx.address("_ZdlPv")
    free = libc.address("free")
    plt_delete = role["operator_delete"]["address"]
    vptr = struct.unpack("<I", body[-4:])[0]
    vtable = app.symbol(original["mangled"].replace("_ZN", "_ZTVN").replace("D0Ev", "E"), ".symtab")
    complete_vptr = vtable["st_value"] + 8
    assert word(arm, complete_vptr) == d1
    assert word(arm, complete_vptr + 4) == address
    assert vptr == app.symbol("_ZTVN4Core9FormatterE", ".symtab")["st_value"] + 8
    events = []
    name = role.get("name_address", 0x72000004)
    for index in range(256):
        if arm.mem_read(name + index, 1) == bytes(1):
            break
    else:
        raise AssertionError("formatter name is not NUL-terminated")

    def observe(uc, pc, _size, _):
        pointer = uc.reg_read(UC_ARM_REG_R0)
        assert word(uc, pointer + 4) == name
        events.append((pc, pointer, word(uc, pointer)))

    for point in (plt_delete, cxx_delete, free):
        arm.hook_add(UC_HOOK_CODE, observe, begin=point, end=point)

    pointer = call(arm, malloc, 8)
    guard = call(arm, malloc, 8)
    assert heap_base <= pointer < guard < heap_end
    # Seed the proven native complete vptr and borrowed empty-name pointer.
    for receiver in (pointer, guard):
        put(arm, receiver, complete_vptr)
        put(arm, receiver + 4, name)
    assert call(arm, word(arm, word(arm, guard)), guard) == guard
    assert word(arm, guard) == vptr
    assert not events
    spare = call(arm, malloc, 8)
    assert spare not in (pointer, guard)
    before = word(arm, pointer)
    assert before == complete_vptr
    assert call(arm, word(arm, before + 4), pointer) == pointer
    assert events == [(p, pointer, vptr) for p in (plt_delete, cxx_delete, free)], events
    reused = call(arm, malloc, 8)
    assert reused == pointer, (pointer, reused)
    return {
        "role": original["role"], "original": original, "allocator": allocator,
        "d1_address": d1, "malloc": malloc, "events": events,
        "loader": {"path": str(loader_path), "sha256": digest(loader.data)},
        "complete_vptr_before_d0": before, "borrowed_name": name, "borrowed_name_length": index,
        "receiver": pointer, "guard": guard, "allocation_after_d1": spare,
        "allocation_after_d0": reused, "vptr": vptr, "syscalls": syscalls,
    }


def main():
    root, context_path = map(Path, sys.argv[1:])
    context = json.loads(context_path.read_text())
    binding = context["task"]["review"]["equivalence"]
    data = (Path.cwd() / binding["path"]).read_bytes()
    assert digest(data) == binding["sha256"]
    prior = json.loads(data)
    results = []
    for index, record in enumerate(context["originals"]):
        original = record["original"]
        role = next(item for item in prior["roles"] if item["anchor"] == original["anchor"])
        allocator = prior["captured_arm_allocator_inputs"][original["role"]]
        results.append(run_role(root, original, allocator, role, 0x50000000 + index * 0x01000000))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
