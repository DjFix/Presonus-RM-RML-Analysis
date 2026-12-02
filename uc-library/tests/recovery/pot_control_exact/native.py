"""Bounded original ARM app execution; Core/math/deallocator boundaries intercepted.

No Core instructions execute. Synthetic ARM offsets are oracle state only.
Finite binary32, int32-representable arithmetic; counts 0,1,2,4,8 only.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

SHA = "304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0"
NAMES = ["_ZN8Presonus10PotControl12changeFramesEv", "_ZN8Presonus10PotControl8setFrameEi", "_ZN8Presonus10PotControlC1ERKN4Core5TRectIiEE", "_ZN8Presonus10PotControlD0Ev", "_ZN8Presonus10PotControlD1Ev", "_ZN8Presonus10PotControlD2Ev"]
EXPECTED = ["d11333a474910f3a7e7ef9d992accf5bb128315c626978468dd58892389e1982", "5ee49b0b911e7773aa938ecdb16da3de096b740a26c02e11e4d9a8388e97f621", "55f98290b4d303aed89682a94c437b2defe0ecf03efddbbf4a02974dad14fc23", "a0ae1462901a54bca57dfb560b3286940a3d11c320aa6a0d66e82760550950b8", "e620c3602b32ba075e64e224b99af4d21a507f01f9ed22509c83242e83cd66c7", "bf56605996d3fa28e77fba485d8575307cf6127a497aea36257b4bb53575526b"]
def bits(v):
    return struct.unpack("<I", struct.pack("<f", v))[0]
def flt(v):
    return struct.unpack("<f", struct.pack("<I", v))[0]
def signed(v):
    return struct.unpack("<i", struct.pack("<I", v))[0]
def generate(root):
    path = root / "rootfs/CS18_v13840/home/root/surface"
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SHA
    ranges = []
    with path.open("rb") as stream:
        elf = ELFFile(stream)
        for name, digest in zip(NAMES, EXPECTED):
            symbol = next(s for s in elf.get_section_by_name(".symtab").iter_symbols() if s.name == name)
            section = elf.get_section(symbol["st_shndx"])
            off = section["sh_offset"] + symbol["st_value"] - section["sh_addr"]
            body = raw[off:off + symbol["st_size"]]
            assert hashlib.sha256(body).hexdigest() == digest
            ranges.append(dict(mangled=name, address=symbol["st_value"], size=symbol["st_size"], section=section.name, file_offset=off, sha256=digest))
        segments = [(s["p_vaddr"], s.data()) for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
    def run(index, command):
        u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        u.mem_map(0, 0x400000)
        for address, data in segments:
            if address < 0x400000:
                u.mem_write(address, data[:0x400000-address])
        u.mem_protect(0, 0x400000, 5)
        u.mem_map(0x500000, 0x40000)
        obj, vt, param, pvt, stop = 0x500000, 0x501000, 0x502000, 0x503000, 0x530000
        pointers = [0x504000, 0x505000, 0x506000]
        def w(address, value):
            u.mem_write(address, struct.pack("<I", value & 0xffffffff))
        def r(address):
            return struct.unpack("<I", u.mem_read(address, 4))[0]
        def reg(n):
            return u.reg_read([UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2][n])
        w(obj, vt)
        w(vt+0x68, stop+4)
        w(param, pvt)
        w(pvt+0x60, stop+8)
        parts = command.split()
        if index == 0:
            present, flags, count = map(int, parts[1:4])
            value = bits(float(parts[4]))
            w(obj+0x40, flags)
            w(obj+0x6c, count)
        elif index == 1:
            w(obj+0x68, int(parts[1]))
        elif index >= 3:
            mode = int(parts[2])
            selected = [0, 0, 0] if mode == 0 else pointers if mode == 1 else [pointers[0]]*3
            for i, pointer in enumerate(selected):
                w(obj+0x58+4*i, pointer)
            for pointer in pointers:
                w(pointer+0x34, selected.count(pointer))
        trace, pcs, captured = [], [], []
        def hook(uc, pc, size, data):
            if pc == stop:
                u.emu_stop()
                return
            target = ranges[index]
            if target['address'] <= pc < target['address']+target['size']:
                pcs.append(pc)
                return
            result = None
            if pc == 0xf6cf8 and index == 0:
                trace.append('getParameter')
                result = param if present else 0
            elif pc == stop+8 and index == 0:
                trace.append('getNormalized')
                result = value
            elif pc == stop+4 and index == 0:
                trace.append('setFrame')
                captured.append(signed(reg(1)))
            elif pc == 0x1877e0 and index == 0:
                result = int(flt(reg(0)) > flt(reg(1)))
            elif pc == 0x187314 and index == 0:
                result = bits(signed(reg(0)))
            elif pc == 0x1873f0 and index == 0:
                result = bits(flt(reg(0))*flt(reg(1)))
            elif pc == 0x1877f8 and index == 0:
                result = int(flt(reg(0)))
            elif pc == 0x10e9fc and index == 1:
                trace.append('invalidate')
                captured.append(signed(r(obj+0x68)))
            elif pc == 0xfb6f4 and index == 2:
                assert reg(0) == obj and reg(2) == 0
                trace.append('ControlC2_boundary')
                w(obj+0x40, 0)  # Actual pinned CCL TViewBase default options.
            elif pc == 0xfb15c and index >= 3:
                assert all(r(p+0x34) == 0 for p in pointers)
                trace.append('ControlD2_boundary_after_release')
            elif pc == 0xad5c and index >= 3:
                assert reg(0) == obj and trace == ['ControlD2_boundary_after_release']
                trace.append('operator_delete_boundary')
            else:
                raise AssertionError(('unexpected executable boundary', hex(pc)))
            if result is not None:
                u.reg_write(UC_ARM_REG_R0, result & 0xffffffff)
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
        u.hook_add(UC_HOOK_CODE, hook)
        u.reg_write(UC_ARM_REG_R0, obj)
        u.reg_write(UC_ARM_REG_R1, int(parts[2]) & 0xffffffff if index == 1 else 0x507000)
        u.reg_write(UC_ARM_REG_SP, 0x51ff00)
        u.reg_write(UC_ARM_REG_LR, stop)
        u.emu_start(ranges[index]['address'], stop, count=250)
        assert u.reg_read(UC_ARM_REG_PC) == stop
        if index == 0:
            assert len(captured) == 1
            out = [len(captured), captured[0], trace.count('getNormalized')]
        elif index == 1:
            out = [signed(r(obj+0x68)), trace.count('invalidate'), captured[0] if captured else 0]
        elif index == 2:
            out = [r(obj+0x40), r(obj+0x64), signed(r(obj+0x68)), r(obj+0x6c), int(all(r(obj+o) == 0 for o in [0x58,0x5c,0x60]))]
        else:
            out = [trace.count('operator_delete_boundary'), trace.count('ControlD2_boundary_after_release')] + [r(p+0x34) for p in pointers]
        return dict(command=command, target=NAMES[index], expected=out, executed_pcs=pcs, boundary_trace=trace)
    cases = [run(2, 'ctor')]
    for old, frame in itertools.product([-2147483648,-1,0,1,7,2147483647], repeat=2):
        cases.append(run(1, f'set {old} {frame}'))
    for present, flags, count, value in itertools.product([0,1],[0,0x400000],[0,1,2,4,8],[-1,0,0.009999999,0.01,0.010000001,0.5,1,1.25]):
        cases.append(run(0, f'change {present} {flags} {count} {value}'))
    for variant, mode in itertools.product(range(3),range(3)):
        cases.append(run(3+variant, f'destroy {variant} {mode}'))
    return dict(elf_sha256=SHA, ranges=ranges, cases=cases, limitations=['App instructions only; all Core boundaries intercepted, math helpers modeled for bounded finite binary32 inputs.', 'Constructor base options 0 is pinned CCL provider adaptation, not recovered original base behavior.', 'Destructor oracle verifies release before base and D0 delete boundary; actual C++ provider/deallocator observation is separate.'])
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    result = generate(args.root)
    if args.verify:
        assert result == json.loads(args.verify.read_text())
    if args.out:
        args.out.write_text(json.dumps(result, indent=2)+'\n')
    print(len(result['cases']), 'original-instruction observations')
