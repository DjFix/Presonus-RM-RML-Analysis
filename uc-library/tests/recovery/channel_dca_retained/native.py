"""Run exact RM channel, link and DCA application bodies in an ARM fixture."""

import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

WORD = struct.Struct("<I")
FLOAT = struct.Struct("<f")
CHANNEL, LINK, HANDLERS, PARAMETERS, LEVELS, TRIMS, GROUP, STACK, STOP, TABLE = (
    range(0x800000, 0x80a000, 4096)
)
MINIMUM, VALUE, SET = TABLE + 0x100, TABLE + 0x104, TABLE + 0x108
LOOKUP = 0x119c4c
ENTRIES = {
    0x5ce4c: "add",
    0x5cd6c: "remove",
    0x5cb38: "change",
    0x823dc: "slave",
}
CALLEES = {
    0x5ce4c: "_ZN8Presonus5Mixer15DCALevelHandler12addDCAMasterEPNS0_20FilterGroupComponentE",
    0x5cd6c: "_ZN8Presonus5Mixer15DCALevelHandler15removeDCAMasterEPNS0_20FilterGroupComponentE",
    0x5cb38: "_ZN8Presonus5Mixer15DCALevelHandler11onDCAChangeEb",
    0x5caa0: "_ZN8Presonus5Mixer15DCALevelHandler10setDBValueEPN4Core8Portable9ParameterEf",
    0x823dc: "_ZNK8Presonus17LinkableComponent11isLinkSlaveEv",
}


def bits(value):
    return WORD.unpack(FLOAT.pack(value))[0]


def number(word):
    return FLOAT.unpack(WORD.pack(word))[0]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run_case(uc, original, binary, provider, case):
    mode, count, index, shape, slave, flags, toggle, sentinel = case
    trace, expected = [], []
    levels = [10., 11., 12.]
    trims = [-2., -1., 0.]
    addresses = [HANDLERS + i * 0x100 for i in range(3)]
    master = dict(zip(("target", "existing", "secondary"),
                      (PARAMETERS + i * 0x100 for i in range(3))))
    names = {address: name for name, address in master.items()}

    def put(address, value):
        uc.mem_write(address, WORD.pack(value & 0xffffffff))

    def read(address):
        return WORD.unpack(uc.mem_read(address, 4))[0]

    uc.mem_write(CHANNEL, bytes(0xa000))
    for field, value in ((0x8c, LINK), (0x94, CHANNEL+0x100), (0x98, count)):
        put(CHANNEL+field, value)
    for i in range(count):
        put(CHANNEL+0x100+4*i, 0 if shape == 3 and i == 1 else addresses[i])
    uc.mem_write(LINK+0x8c, bytes([slave]))
    for field, value in ((0x38, MINIMUM), (0x44, VALUE), (0x58, SET)):
        put(TABLE+field, value)
    values = {master[key]: value for key, value in provider.items()}

    for i, handler in enumerate(addresses):
        level, trim, roster, info = LEVELS+i*0x100, TRIMS+i*0x100, handler+0xc0, LEVELS+i*0x100+0x40
        put(level, TABLE)
        put(trim, TABLE)
        put(level+0xc, info)
        put(info+0x3c, 8 if flags & (1 << i) else 0)
        values[level], values[trim] = levels[i], trims[i]
        initial = [] if shape == 0 else [master["secondary" if i == 2 else "existing"]]
        if shape == 2 and i != 2:
            initial.append(master["target"])
        for field, value in ((0x84, level), (0x88, trim), (0x90, roster),
                             (0x94, len(initial)), (0x98, 5), (0x9c, 5),
                             (0xa0, 19 if i == 2 else 17)):
            put(handler+field, value)
        for j, parameter in enumerate(initial):
            put(roster+4*j, parameter)
    for address in master.values():
        put(address, TABLE)

    vector_error = read(original["address"]+original["size"]-4)
    assert read(vector_error) == 0
    expected.append("sentinel 1")
    if sentinel >= 0:
        put(vector_error, addresses[sentinel])

    def boundary(machine, pc, _size, _):
        r0, r1, r2 = [machine.reg_read(reg) for reg in
                      (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)]
        if pc in ENTRIES:
            if pc == 0x823dc:
                assert r0 == LINK
                trace.append(["slave", machine.mem_read(LINK+0x8c, 1)[0]])
            else:
                i = addresses.index(r0)
                if pc == 0x5cb38:
                    trace.append(["change", i, r1])
                else:
                    assert r1 == GROUP
                    trace.append([ENTRIES[pc], i])
            return  # Execute the complete original application callee.

        if pc == LOOKUP:
            assert r0 == GROUP and r1 in (17, 19)
            result = master["target"] if r1 == 17 else 0
            trace.append(["lookup", r1, bool(result)])
        elif pc == MINIMUM:
            assert r0 in values
            result = bits(-100.)
        elif pc == VALUE:
            result = bits(values[r0])
            trace.append(["read", r0, values[r0]])
        else:
            assert pc == SET and r2 == 1 and r0 in values
            i = (r0 - LEVELS) // 0x100
            assert r0 == LEVELS + i*0x100 and i in range(3)
            assert machine.mem_read(addresses[i]+0xa4, 1)[0] == 1
            command = [binary, "provider-set", str(i), str(values[r0]), str(number(r1)),
                       str(machine.mem_read(LINK+0x8c, 1)[0]), str(int(toggle and i == 0))]
            *messages, result = subprocess.check_output(command, text=True).splitlines()
            _, value, new_slave = result.split()
            expected.extend(messages)
            machine.mem_write(LINK+0x8c, bytes([int(new_slave)]))
            values[r0] = float(value)
            trace.append(["set", i, number(r1), r2, float(value), int(new_slave)])
            result = r0
        machine.reg_write(UC_ARM_REG_R0, result)
        machine.reg_write(UC_ARM_REG_PC, machine.reg_read(UC_ARM_REG_LR))

    hooks = [uc.hook_add(UC_HOOK_CODE, boundary, begin=pc, end=pc)
             for pc in (*ENTRIES, LOOKUP, MINIMUM, VALUE, SET)]
    argument = index if mode == "change" else GROUP
    for reg, value in ((UC_ARM_REG_R0, CHANNEL), (UC_ARM_REG_R1, argument),
                       (UC_ARM_REG_SP, STACK+0xff0), (UC_ARM_REG_LR, STOP)):
        uc.reg_write(reg, value & 0xffffffff)
    try:
        uc.emu_start(original["address"], STOP, count=20000)
        assert uc.reg_read(UC_ARM_REG_PC) == STOP
        assert read(CHANNEL+0x98) == count
        assert [read(CHANNEL+0x100+4*i) for i in range(count)] == [
            0 if shape == 3 and i == 1 else addresses[i] for i in range(count)]
        expected.append(f"slave {uc.mem_read(LINK+0x8c, 1)[0]}")
        for i, handler in enumerate(addresses):
            assert uc.mem_read(handler+0xa4, 1) == b"\0"
            roster = [names[read(handler+0xc0+j*4)] for j in range(read(handler+0x94))]
            roster = ["existing" if item == "secondary" else item for item in roster]
            state = f"state {i} {values[LEVELS+i*0x100]:g} {values[TRIMS+i*0x100]:g} {len(roster)}"
            expected.append(" ".join((state, *roster)))
    finally:
        put(vector_error, 0)
        for hook in hooks:
            uc.hook_del(hook)
    return {"args": case, "expected": expected, "native_boundaries": trace,
            "native_vector_error_address": vector_error}


def fixture(context, binary):
    entry, = json.loads(Path(context).read_bytes())["originals"]
    original = entry["original"]
    image = Path(original["elf_path"]).read_bytes()
    assert sha(image) == original["elf"]
    elf = ELFFile(io.BytesIO(image))
    table = elf.get_section_by_name(".symtab")

    def read_range(name):
        row, = table.get_symbol_by_name(name)
        index = row["st_shndx"]
        section = elf.get_section(index)
        relative = row["st_value"] - section["sh_addr"]
        offset = section["sh_offset"] + relative
        size = row["st_size"]
        assert row["st_info"]["type"] == "STT_FUNC"
        assert 0 <= relative <= section["sh_size"] - size
        payload = image[offset:offset+size]
        return dict(mangled=name, section=index, section_name=section.name, file_offset=offset,
                    address=row["st_value"], size=size, range_sha256=sha(payload),
                    range_hex=payload.hex())

    assert all(original[k] == v for k, v in read_range(original["mangled"]).items())
    dependencies = []
    for address, name in CALLEES.items():
        binding = read_range(name)
        assert binding["address"] == address
        del binding["range_hex"]
        dependencies.append(binding)

    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    for segment in elf.iter_segments():
        if segment["p_type"] == "PT_LOAD":
            start = segment["p_vaddr"] & ~4095
            end = (segment["p_vaddr"] + segment["p_memsz"] + 4095) & ~4095
            uc.mem_map(start, end-start)
            uc.mem_write(segment["p_vaddr"], segment.data())
    uc.mem_map(CHANNEL, 0xa000)

    result = subprocess.check_output([binary, "provider-init", "0", "0", "0", "0",
                                      "0", "0", "-1"], text=True).split()
    assert len(result) == 4 and result[3] == "1"
    provider = dict(zip(("target", "existing", "secondary"), map(float, result[:3])))
    if "onDCAChange" in original["mangled"]:
        cases = [["change", 3, index, shape, slave, flags, 0, -1]
                 for index in (0, 1, 2, 3, 2147483647)
                 for shape in (0, 3)
                 for slave, flags in ((0, 0), (1, 7), (255, 0))]
        sentinel_cases = [["change", n, index, 1, 0, 0, 0, sentinel]
                          for n in (0, 3) for index in (-2147483648, -1, n)
                          for sentinel in (-1, 2)]
    else:
        mode = "add" if "addDCAMaster" in original["mangled"] else "remove"
        cases = [[mode, n, 0, shape, slave, flags, toggle, -1]
                 for n in (0, 1, 3) for shape in (0, 1, 2)
                 for slave, flags, toggle in ((0, 0, 0), (1, 7, 0), (0, 2, 1), (255, 0, 0))]
        sentinel_cases = []
    return {"original": {k: v for k, v in original.items() if k != "range_hex"},
            "native_application_callees": dependencies,
            "cases": [run_case(uc, original, binary, provider, case) for case in cases],
            "sentinel_cases": [run_case(uc, original, binary, provider, case)
                               for case in sentinel_cases]}


if __name__ == "__main__":
    print(json.dumps(fixture(*sys.argv[1:]), indent=2))
