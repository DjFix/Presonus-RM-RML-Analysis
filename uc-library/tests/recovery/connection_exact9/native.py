"""Run separately sealed ARM Connection bodies with explicit provider boundaries."""
import argparse
import hashlib
import io
import json
import struct
from pathlib import Path

from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc, UcError
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
    UC_ARM_REG_R2, UC_ARM_REG_SP,
)

OBJECT, ROSTER, DISPATCHER, HANDLER = 0x10000000, 0x10003000, 0x10004000, 0x10005000
GET_TYPE, DONE, SP = 0x10006000, 0x10007000, 0x1000F000
SENDER = 0x10100000
REGISTERS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)
PREFIX = "_ZN8Presonus2UC"
VECTOR = "_ZN4Core6VectorIPN8Presonus2UC17RemoteEventSenderEE"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Native:
    def __init__(self, original):
        self.original = original
        self.data = Path(original["elf_path"]).read_bytes()
        assert sha(self.data) == original["elf"]
        self.elf = ELFFile(io.BytesIO(self.data))
        self.symbols = {s.name: s for s in self.elf.get_section_by_name(".symtab").iter_symbols()}
        section = self.elf.get_section(original["section"])
        symbol = self.symbols[original["mangled"]]
        assert symbol["st_value"] == original["address"]
        assert symbol["st_size"] == original["size"]
        assert symbol["st_shndx"] == original["section"]
        assert section.name == original["section_name"]
        delta = original["address"] - section["sh_addr"]
        assert 0 <= delta <= section["sh_size"] - original["size"]
        offset = section["sh_offset"] + delta
        assert offset == original["file_offset"]
        actual = self.data[offset:offset + original["size"]]
        assert actual.hex() == original["range_hex"]
        assert sha(actual) == original["range_sha256"]

    def address(self, name):
        return self.symbols[name]["st_value"]

    def plt(self, name):
        return self.address(next(n for n in self.symbols if n.startswith(name + "@@")))

    def run(self, operation, *, initial=(), remote=0, kind=1, capacity=5, fill=0):
        u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        segments = [p for p in self.elf.iter_segments() if p["p_type"] == "PT_LOAD"]
        low = min(p["p_vaddr"] for p in segments) & ~4095
        high = (max(p["p_vaddr"] + p["p_memsz"] for p in segments) + 4095) & ~4095
        u.mem_map(low, high - low)
        for segment in segments:
            u.mem_write(segment["p_vaddr"], segment.data())
        u.mem_map(OBJECT, 0x10000)
        u.mem_write(OBJECT, bytes([fill]) * 0x190)
        trace, live = [], {}
        next_slot = 0
        object_deleted = False

        def put(address, value):
            u.mem_write(address, struct.pack("<I", value & 0xffffffff))

        def get(address):
            return struct.unpack("<I", u.mem_read(address, 4))[0]

        def allocate(remote_id, local_id):
            nonlocal next_slot
            pointer = SENDER + 4096 * next_slot
            next_slot += 1
            u.mem_map(pointer, 4096)
            live[pointer] = local_id
            vtable = self.address("_ZTVN8Presonus2UC17RemoteEventSenderE") + 8
            for offset, value in enumerate((vtable, remote_id, local_id, OBJECT)):
                put(pointer + 4 * offset, value)
            return pointer

        def find_roster():
            return [get(ROSTER + 4 * i) for i in range(get(OBJECT + 0x170))]

        if operation.endswith("construct"):
            guard = self.address("_ZGVN4Core8Portable15StaticSingletonIN8Presonus2UC15EventDispatcherEE8instanceEvE10theInstance") if "_ZGVN4Core8Portable15StaticSingletonIN8Presonus2UC15EventDispatcherEE8instanceEvE10theInstance" in self.symbols else None
            if guard is None:
                # Locate the actual guard literal loaded by the sealed range.
                from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs
                from capstone.arm_const import ARM_OP_MEM, ARM_REG_PC
                original = self.original
                md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
                md.detail = True
                for instruction in md.disasm(bytes.fromhex(original["range_hex"]), original["address"]):
                    if (instruction.mnemonic == "ldr" and instruction.op_str.startswith("r0, [pc,")
                            and instruction.operands[1].type == ARM_OP_MEM
                            and instruction.operands[1].mem.base == ARM_REG_PC):
                        guard = get(instruction.address + 8 + instruction.operands[1].mem.disp)
                        break
                assert guard is not None
            put(guard, 1)  # Initialized singleton branch.
        else:
            virtual_table = OBJECT + 0x1000
            put(OBJECT, virtual_table)
            put(virtual_table + 0x10, GET_TYPE)
            put(OBJECT + 0x138, DISPATCHER)
            put(OBJECT + 0x16c, ROSTER)
            put(OBJECT + 0x170, len(initial))
            put(OBJECT + 0x174, capacity)
            for index, (remote_id, local_id) in enumerate(initial):
                put(ROSTER + index * 4, allocate(remote_id, local_id))

        def entry(name, code):
            return self.address(name), code

        hooks = dict([
            entry(PREFIX + "15BasicConnectionC2Ei", "base"),
            entry("_ZN4Core7Threads8CoreLockC1Ev", "lock"),
            entry(VECTOR + "6resizeEi", "resize"),
            entry(VECTOR + "D1Ev", "vector"),
            entry(PREFIX + "10EventQueueD1Ev", "queue"),
            entry(PREFIX + "15EventDispatcher10addHandlerEPNS0_13IEventHandlerEi", "register"),
            entry(PREFIX + "15EventDispatcher13removeHandlerEi", "unregister"),
            (self.plt("_Znwj"), "new"),
            (self.plt("_ZdlPv"), "delete"),
            (GET_TYPE, "kind"),
        ])

        def boundary(machine, pc, size, unused):
            nonlocal object_deleted
            if pc not in hooks:
                return
            name = hooks[pc]
            r0, r1, r2 = [machine.reg_read(r) for r in REGISTERS]
            result = r0
            if name == "base":
                assert r0 == OBJECT
                trace.append(["base", r1])
            elif name == "lock":
                assert r0 == OBJECT + 0x144
                trace.append(["lock"])
            elif name == "resize":
                assert r0 == OBJECT + 0x168
                trace.append(["resize", r1])
                put(OBJECT + 0x16c, ROSTER if r1 else 0)
                put(OBJECT + 0x174, ((r1 + 4) // 5) * 5)
                result = 1
            elif name == "vector":
                assert r0 == OBJECT + 0x168
                trace.append(["vector"])
            elif name == "queue":
                assert r0 in (OBJECT + 0xc, OBJECT + 0x144)
                trace.append(["incoming" if r0 == OBJECT + 0x144 else "outgoing"])
            elif name == "new":
                assert r0 == 16
                trace.append(["new", r0])
                result = allocate(0, 0)
            elif name == "kind":
                assert r0 == OBJECT
                trace.append(["kind", kind, len(find_roster())])
                result = kind
            elif name == "register":
                assert r0 == DISPATCHER and r1 == find_roster()[-1]
                assert get(r1 + 12) == OBJECT and get(r1 + 8) == 0
                result = 100
                while result in live.values():
                    result += 1
                trace.append(["register", get(r1 + 4), r2, result])
                live[r1] = result
            elif name == "unregister":
                assert r0 == DISPATCHER and r1 in live.values()
                trace.append(["unregister", r1])
                result = 1
            elif r0 == OBJECT:
                trace.append(["receiver_delete"])
                u.mem_unmap(OBJECT, 4096)
                object_deleted = True
            else:
                trace.append(["sender_delete", live.pop(r0)])
                u.mem_unmap(r0, 4096)
            machine.reg_write(UC_ARM_REG_R0, result)
            machine.reg_write(UC_ARM_REG_PC, machine.reg_read(UC_ARM_REG_LR))

        if operation.startswith("lookup_"):
            before = [bytes(u.mem_read(OBJECT, 0x190)), bytes(u.mem_read(ROSTER, 32)),
                      *[bytes(u.mem_read(p, 16)) for p in find_roster()]]
        u.hook_add(UC_HOOK_CODE, boundary)
        arguments = (OBJECT, HANDLER, remote) if operation.endswith("construct") else (OBJECT, remote, 0)
        for register, value in zip(REGISTERS, arguments):
            u.reg_write(register, value & 0xffffffff)
        u.reg_write(UC_ARM_REG_LR, DONE)
        u.reg_write(UC_ARM_REG_SP, SP)
        fault = None
        try:
            u.emu_start(self.original["address"], DONE, count=20000)
        except UcError as error:
            assert operation == "remove_sender" and not any(r == remote for r, _ in initial), (
                str(error), hex(u.reg_read(UC_ARM_REG_PC)), trace)
            fault = str(error)
        else:
            assert u.reg_read(UC_ARM_REG_PC) == DONE and u.reg_read(UC_ARM_REG_SP) == SP
        result = {"initial":initial, "remote":remote, "kind":kind, "capacity":capacity,
                  "fill":fill, "calls":trace, "fault":fault}
        if operation.endswith("construct"):
            assert get(OBJECT + 0x134) == HANDLER and get(OBJECT + 0x138) != 0
            result["writes"] = {hex(offset):get(OBJECT + offset) for offset in
                                (0, 0x134, 0x138, 0x13c, 0x140, 0x15c, 0x160,
                                 0x164, 0x168, 0x16c, 0x170, 0x174, 0x178, 0x17c, 0x180, 0x184)}
            result["flags"] = list(u.mem_read(OBJECT + 0x30, 2))
        elif operation.endswith("destroy"):
            assert not live
            result["receiver_deleted"] = object_deleted
        else:
            result["roster"] = [[get(p + 4), get(p + 8)] for p in find_roster()]
            if operation == "add_sender":
                pointer = u.reg_read(UC_ARM_REG_R0)
                assert pointer == find_roster()[-1]
                result["local"] = get(pointer + 8)
            elif operation == "make_local_id":
                result["local"] = u.reg_read(UC_ARM_REG_R0)
            elif operation.startswith("lookup_"):
                returned = u.reg_read(UC_ARM_REG_R0)
                result["lookup"] = find_roster().index(returned) if returned else -1
                assert not trace
                assert before == [bytes(u.mem_read(OBJECT, 0x190)), bytes(u.mem_read(ROSTER, 32)),
                                  *[bytes(u.mem_read(p, 16)) for p in find_roster()]]
        return result


def cases(operation):
    if operation.startswith("lookup_"):
        initial = ((101, 100), (0x80000000, 101), (101, 102), (0xffffffff, 103))
        return [dict(initial=initial, remote=key) for key in
                (0, 100, 101, 102, 103, 0x80000000, 0xffffffff)] + [dict(remote=101)]
    initial = ((1, 100), (0x80000000, 101), (0xffffffff, 102))
    if operation.endswith("construct"):
        return [dict(remote=value, fill=fill) for value, fill in ((0, 0), (-1, 85), (2, 170))]
    if operation.endswith("destroy"):
        return [{}, dict(initial=initial)]
    if operation == "add_sender":
        return [dict(remote=0xffffffff, capacity=0), dict(initial=initial + ((6, 103), (7, 104)), remote=1, kind=2)]
    if operation == "remove_sender":
        return [dict(initial=initial, remote=r) for r in (1, 0x80000000, 0xffffffff, 42)] + [dict(remote=42)]
    return [dict(initial=initial, remote=r) for r in (1, 0x80000000, 0xffffffff, 0x7fffffff)] + [dict(remote=0)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", default=Path(__file__).parent.name)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--support-scope", type=Path)
    args = parser.parse_args()
    operation = args.task.removeprefix("sqlite02_connection_")
    directory = Path("temp/recovery-work/sqlite-issued/packet", args.task)
    fixture = args.fixture or Path(__file__).parents[1] / args.task / "fixtures.json"
    if args.verify:
        originals = json.loads(fixture.read_text())
    elif args.support_scope:
        originals = []
        scope = json.loads(args.support_scope.read_text())
        for record in scope["incumbent_reproof_required"]:
            original = {k:record[k] for k in
                        ("elf", "mangled", "address", "size", "anchor", "role", "firmware")}
            path = ("rootfs/CS18_v13840/home/root/surface" if record["role"] == "client"
                    else "rootfs/RML16AI_Rack_13731/home/root/mixer")
            data = Path(path).read_bytes()
            assert sha(data) == record["elf"]
            elf = ELFFile(io.BytesIO(data))
            index = json.loads(record["section_json"])
            section = elf.get_section(index)
            offset = section["sh_offset"] + record["address"] - section["sh_addr"]
            raw = data[offset:offset+record["size"]]
            original.update(architecture="arm", elf_path=path, section=index,
                            section_name=section.name, file_offset=offset, range_hex=raw.hex(),
                            range_sha256=sha(raw))
            originals.append({"original":original})
    else:
        originals = json.loads((directory / "CONTEXT.json").read_text())["originals"]
    rows = []
    for value in originals:
        original = value["original"]
        native = Native(original)
        if operation == "lookup_support":
            scenario = "lookup_remote" if "10findSender" in original["mangled"] else "lookup_local"
            rows.append({"original":original, "operation":scenario,
                         "cases":[native.run(scenario, **row) for row in cases(scenario)]})
        else:
            rows.append({"original":original,
                         "cases":[native.run(operation, **row) for row in cases(operation)]})
    text = json.dumps(rows, indent=2) + "\n"
    if args.verify:
        assert fixture.read_text() == text
    else:
        fixture.write_text(text)


if __name__ == "__main__":
    main()
