"""Execute the original endpoint, registrar lookup and server metadata bodies."""
import hashlib
import io
import json
from pathlib import Path
import struct
import sys

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, __version__
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP,
)

LOOKUP = "_ZNK8Presonus2UC15ServerRegistrar4findEib"
METADATA = "_ZNK8Presonus2UC6Server7getInfoERNS0_10ServerInfoE"
SERVERS = [
    dict(id=71, strings=["local", "Desk", "", "Rev A"], flags=0x12345678),
    dict(id=-41, strings=["also local", "Aux", "Monitor", "Rev B"], flags=1),
    dict(id=71, strings=["shadow", "Remote", "Unselected", ""], flags=0x11111111),
    dict(id=812, strings=["remote", "", "Rack", "Rev C"], flags=0xFEDCBA98),
]
CASES = [
    ([], [], 71, -41),
    ([0, 1], [2, 3], 71, 812),
    ([0, 1], [2, 3], -41, 71),
    ([0, 1], [2, 3], 812, 71),
    ([0, 1], [2, 3], 888, 812),
    ([], [2, 3], 71, 812),
]
INITIAL = dict(size=0x69966996, strings=["set 1", "set 2", "set 3", "set 4"], flags=0x20000002)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def body(elf, image, name):
    row, = elf.get_section_by_name(".symtab").get_symbol_by_name(name)
    address, size, index = (row[key] for key in ("st_value", "st_size", "st_shndx"))
    section = elf.get_section(index)
    assert section.name == ".text" and section["sh_type"] == "SHT_PROGBITS"
    assert row["st_info"]["type"] == "STT_FUNC"
    relative = address - section["sh_addr"]
    assert 0 <= relative <= section["sh_size"] - size
    offset = section["sh_offset"] + relative
    code = image[offset:offset + size]
    return dict(mangled=name, address=address, size=size, section=index,
                section_name=section.name, file_offset=offset,
                range_sha256=sha(code), range_hex=code.hex())


def execute(original, lookup, metadata, case):
    local, remote, requested, distractor = case
    machine = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    pages = set()

    def put(addr, data):
        for page in range(addr & ~4095, ((addr + len(data) - 1) & ~4095) + 4096, 4096):
            if page not in pages:
                machine.mem_map(page, 4096)
                pages.add(page)
        machine.mem_write(addr, data)

    def put_words(addr, *words):
        put(addr, struct.pack("<" + "I" * len(words), *(word & 0xFFFFFFFF for word in words)))

    ranges = (original, lookup, metadata)
    for row in ranges:
        put(row["address"], bytes.fromhex(row["range_hex"]))
    guard, registrar = struct.unpack_from("<II", bytes.fromhex(original["range_hex"]), 152)
    put_words(guard, 1)  # Current initialized singleton, with no lazy startup exercised.
    local_arr, remote_arr = 0x810000, 0x811000
    put_words(registrar + 4, local_arr, len(local), len(local))
    put_words(registrar + 24, remote_arr, len(remote), len(remote))
    receiver, result, stack, stop = 0x812000, 0x813000, 0x81A800, 0x81B000
    put_words(receiver + 0x44, requested, distractor)
    initial_strings = [0x813040 + 16 * i for i in range(4)]
    for address, value in zip(initial_strings, INITIAL["strings"], strict=True):
        put(address, value.encode("ascii") + b"\x00")
    put_words(result, INITIAL["size"], *initial_strings, INITIAL["flags"])
    objects = [0x815000 + 4096 * i for i in range(len(SERVERS))]
    for address, server in zip(objects, SERVERS, strict=True):
        for index, string in enumerate(server["strings"]):
            put(address + 4 + 64 * index, string.encode("ascii") + b"\x00")
        put_words(address + 0x104, server["flags"], server["id"])
    if local:
        put_words(local_arr, *(objects[index] for index in local))
    if remote:
        put_words(remote_arr, *(objects[index] for index in remote))
    put(stack - 1024, bytes(1024))
    put_words(stop, 0)
    machine.reg_write(UC_ARM_REG_R0, receiver)
    machine.reg_write(UC_ARM_REG_R1, result)
    machine.reg_write(UC_ARM_REG_SP, stack)
    machine.reg_write(UC_ARM_REG_LR, stop)
    calls, writes = [], []

    def on_code(uc, pc, _size, _data):
        assert any(row["address"] <= pc < row["address"] + row["size"] for row in ranges), hex(pc)
        r0 = uc.reg_read(UC_ARM_REG_R0)
        r1 = uc.reg_read(UC_ARM_REG_R1)
        if pc == lookup["address"]:
            assert r0 == registrar and r1 == requested & 0xFFFFFFFF
            assert uc.reg_read(UC_ARM_REG_R2) == 0
            calls.append(["lookup", requested, False])
        elif pc == metadata["address"]:
            assert r1 == result
            calls.append(["getInfo", objects.index(r0)])

    def on_write(_uc, _access, address, size, value, _data):
        if result <= address < result + 24:
            assert size == 4
            writes.append([address - result, value])
        else:
            assert stack - 1024 <= address < stack, hex(address)

    machine.hook_add(UC_HOOK_CODE, on_code)
    machine.hook_add(UC_HOOK_MEM_WRITE, on_write)
    machine.emu_start(original["address"], stop, count=1000)
    assert machine.reg_read(UC_ARM_REG_PC) == stop and machine.reg_read(UC_ARM_REG_SP) == stack
    status = machine.reg_read(UC_ARM_REG_R0)
    size, *values, flags = struct.unpack("<6I", machine.mem_read(result, 24))
    selected = next((call[1] for call in calls if call[0] == "getInfo"), None)
    addresses = initial_strings if selected is None else [objects[selected] + 4 + 64 * i for i in range(4)]
    assert values == addresses
    strings = [bytes(machine.mem_read(value, 32)).split(b"\0", 1)[0].decode("ascii") for value in values]
    assert [entry[0] for entry in writes] == ([] if selected is None else [4, 8, 12, 16, 20])
    return dict(local=local, remote=remote, requested=requested, distractor=distractor,
                calls=calls, writes=writes, selected=selected, status=status,
                result=dict(size=size, strings=strings, flags=flags))


def main(packet):
    context = json.loads(Path(packet).read_text())
    entries = []
    for entry in context["originals"]:
        original = entry["original"]
        image = Path(original["elf_path"]).read_bytes()
        assert sha(image) == original["elf"]
        elf = ELFFile(io.BytesIO(image))
        assert elf.elfclass == 32 and elf.little_endian and elf["e_machine"] == "EM_ARM"
        actual = body(elf, image, original["mangled"])
        assert all(original[key] == value for key, value in actual.items())
        lookup = body(elf, image, LOOKUP)
        metadata = body(elf, image, METADATA)
        entries.append(dict(original=original, dependencies=[lookup, metadata],
                            cases=[execute(actual, lookup, metadata, case) for case in CASES]))
    print(json.dumps(dict(engine=f"Unicorn {__version__}", servers=SERVERS,
                          initial=INITIAL, entries=entries), indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
