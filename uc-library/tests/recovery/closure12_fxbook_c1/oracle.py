"""Proposed exact C1 oracle. Run only after Root reviews and authorizes execution.

Execute the real application C1 and BookC2 bodies. Never load/execute Core bodies.
A separate intercepted-base observation measures preservation of r2/r3 only.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn import __version__ as unicorn_version
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                               UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_LR,
                               UC_ARM_REG_PC)

ELF_SHA = '9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
C1 = '_ZN8Presonus5Panel6FXBookC1EiPNS0_17FxPresetComponentEPN4Core8Portable9ParameterE'
BOOK = '_ZN8Presonus5Panel4BookC2Ei'
RANGES = ((C1, 0x6d7e0, 60, 415712, 'fae4d70a74df8409113ffc5f2d1fecda9937aee6ee6dc78e455b214176b295bf'),
          (BOOK, 0x97bfc, 60, 588796, 'c69082edb48fb364bc10e2af419e96fe7112130fe31317b1171b48e12ff96108'))
INPUTS = ((0, 0, 0), (1, 0x220004, 0x230008), (-1, 0x220004, 0),
          (-2147483648, 0, 0x230008), (2147483647, 0xffffffff, 0xffffffff),
          (17, 0x220004, 0x220004))
THIS, STOP = 0x100100, 0x300000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_ranges(path):
    raw = path.read_bytes()
    if digest(raw) != ELF_SHA:
        raise ValueError('ELF SHA mismatch')
    bodies, bound = {}, []
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        symbols = elf.get_section_by_name('.symtab')
        if symbols is None:
            raise ValueError('Original ELF .symtab required')
        for name, address, size, offset, sha in RANGES:
            rows = list(symbols.get_symbol_by_name(name) or [])
            rows = [s for s in rows if s['st_info']['type'] == 'STT_FUNC'
                    and s['st_value'] == address and s['st_size'] == size]
            if len(rows) != 1:
                raise ValueError('Exact original row missing or ambiguous: ' + name)
            section = elf.get_section(rows[0]['st_shndx'])
            if section.name != '.text' or section['sh_type'] == 'SHT_NOBITS':
                raise ValueError('Unexpected original section')
            if not (section['sh_addr'] <= address and address + size <= section['sh_addr'] + section['sh_size']):
                raise ValueError('Original range escapes section')
            mapped = section['sh_offset'] + address - section['sh_addr']
            if mapped != offset:
                raise ValueError('Original mapped offset mismatch')
            body = raw[offset:offset + size]
            if digest(body) != sha:
                raise ValueError('Exact range SHA mismatch')
            bodies[address] = body
            bound.append({'mangled': name, 'address': address, 'size': size,
                          'section': '.text', 'file_offset': offset, 'sha256': sha})
    return bodies, bound


def observe_case(bodies, values, intercept):
    value, preset, parameter = values
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.mem_map(0x60000, 0x40000)
    for address, body in bodies.items():
        uc.mem_write(address, body)
    uc.mem_map(0x100000, 0x1000)
    uc.mem_map(0x200000, 0x10000)
    uc.mem_map(STOP, 0x1000)
    uc.mem_write(THIS, b'\xa5' * 0x100)
    for reg, data in ((UC_ARM_REG_R0, THIS), (UC_ARM_REG_R1, value & 0xffffffff),
                      (UC_ARM_REG_R2, preset), (UC_ARM_REG_R3, parameter),
                      (UC_ARM_REG_SP, 0x208000), (UC_ARM_REG_LR, STOP)):
        uc.reg_write(reg, data)
    calls, writes, pcs = [], [], []

    def code(mu, address, size, unused):
        # Do not silently run zero-filled memory or unrelated code.
        valid = (0x6d7e0 <= address < 0x6d818 or
                 (not intercept and 0x97bfc <= address < 0x97c34))
        if address == 0x97bfc:
            calls.append({'target': address, 'this': mu.reg_read(UC_ARM_REG_R0),
                          'value_u32': mu.reg_read(UC_ARM_REG_R1)})
            if intercept:
                for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3):
                    mu.reg_write(reg, 0xdeadbeef)
                mu.reg_write(UC_ARM_REG_PC, mu.reg_read(UC_ARM_REG_LR))
                return
        if not valid:
            raise ValueError('Unexpected execution address: ' + hex(address))
        pcs.append(address)

    def write(mu, access, address, size, data, unused):
        if THIS <= address and address + size <= THIS + 0x100:
            writes.append([address - THIS, size, data & ((1 << (size * 8)) - 1)])
        elif not (0x200000 <= address and address + size <= 0x210000):
            raise ValueError('Unexpected write outside object/stack: ' + hex(address))

    uc.hook_add(UC_HOOK_CODE, code)
    uc.hook_add(UC_HOOK_MEM_WRITE, write)
    uc.emu_start(0x6d7e0, STOP, count=200)
    if uc.reg_read(UC_ARM_REG_PC) != STOP:
        raise ValueError('Execution did not return to stop sentinel')
    if calls != [{'target': 0x97bfc, 'this': THIS, 'value_u32': value & 0xffffffff}]:
        raise ValueError('Unexpected exact C1 base call')
    derived = [[0x98, 4, preset], [0, 4, 0x32a220], [0x9c, 4, parameter]]
    base = [[0, 4, 0x359800], [0x94, 4, 0], [4, 4, THIS + 12],
            [0x8c, 4, value & 0xffffffff], [8, 4, 0], [0x90, 4, 0]]
    if writes != (derived if intercept else base + derived):
        raise ValueError('Native ordered writes differ: ' + repr(writes))
    final = bytes(uc.mem_read(THIS, 0x100))
    touched = {i for offset, size, unused in writes for i in range(offset, offset + size)}
    if not all(b == 0xa5 for i, b in enumerate(final) if i not in touched):
        raise ValueError('Unexpected object byte changed')
    if uc.reg_read(UC_ARM_REG_R0) != THIS:
        raise ValueError('C1 receiver return observation differs')
    def word(offset):
        return struct.unpack_from('<I', final, offset)[0]
    result = {'input': list(values), 'base_intercepted': intercept, 'native_calls': calls,
              'native_writes': writes, 'executed_addresses': pcs,
              'returned_this': True, 'untouched_sentinel_verified': True,
              'memory_sha256': digest(final)}
    if not intercept:
        integer = struct.unpack_from('<i', final, 0x8c)[0]
        # Derived from native memory; source-port adaptation compares array identity
        # relationally, without pretending host offsets or pointers match ARM.
        result['portable_expected'] = {'initial_value': integer, 'preset': word(0x98),
                                       'parameter': word(0x9c), 'count': word(8),
                                       'active_position': word(0x90), 'previous_position': word(0x94),
                                       'internal_storage': word(4) == THIS + 12,
                                       'owns_portable_storage': True}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--elf', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out)
    if out.exists():
        raise ValueError('Refuse to replace an existing fixture')
    bodies, ranges = read_ranges(Path(args.elf))
    result = {'version': 1, 'elf_sha256': ELF_SHA, 'original_ranges': ranges,
              'engine': 'Unicorn ' + unicorn_version, 'producer_sha256': digest(Path(__file__).read_bytes()),
              'cases': [observe_case(bodies, values, False) for values in INPUTS],
              'intercepted_base_cases': [observe_case(bodies, values, True) for values in INPUTS],
              'scope': 'Exact C1 native instructions plus real BookC2 native instructions; six cases each. No C2 FXBook credit; no Core code. Borrowed identities not dereferenced. Host internal storage/ownership is a source-port relation, not ARM layout proof.'}
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()
