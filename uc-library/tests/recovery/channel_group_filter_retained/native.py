"""Observe original ChannelGroupFilter ARM ranges with a pinned CCL resize bridge."""
import hashlib
import itertools
import struct
import subprocess
from pathlib import Path

from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs
from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
    UC_ARM_REG_R2, UC_ARM_REG_SP,
)

OBJECT, PEER, ITEMS, STOP, STACK = (0x1000080, 0x1000100, 0x1001080, 0x1002000, 0x1004000)
RESIZE = '_ZN4Core6VectorIbE6resizeEi'
VISIBLE = '_ZNK8Presonus18ChannelGroupFilter7visibleEi'
ERROR = '_ZN4Core11ConstVectorIbE5errorE'
VISIBLE_SHA = {
    'client': 'e5837b1fa6213c62918ef74a9107406cd941e75b67f66acf86ef5ef53d1823dd',
    'server': 'b3dd9dd012fe70a904a81b6854023d60b50c727682032a34bd1ca48445f251ed',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(Path(path).read_bytes())


def symbol_range(elf, raw, name):
    symbol, = elf.get_section_by_name('.symtab').get_symbol_by_name(name)
    section = elf.get_section(symbol['st_shndx'])
    address, size = symbol['st_value'], symbol['st_size']
    relative = address - section['sh_addr']
    assert section.name == '.text' and symbol['st_info']['type'] == 'STT_FUNC'
    assert 0 <= relative <= section['sh_size'] - size
    offset = section['sh_offset'] + relative
    return {'address': address, 'size': size, 'offset': offset,
            'section': symbol['st_shndx']}, raw[offset:offset + size]


def words(uc, address, count):
    return struct.unpack(f'<{count}I', uc.mem_read(address, count * 4))


def signed(value):
    return struct.unpack('<i', struct.pack('<I', value))[0]


def mapped(code_rows, error_address):
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.mem_map(OBJECT & ~0xfff, 0x4000)
    pages = set()

    def map_page(address):
        page = address & ~0xfff
        if page not in pages:
            uc.mem_map(page, 0x1000)
            pages.add(page)

    for address, code in code_rows:
        map_page(address)
        map_page(address + len(code) - 1)
        uc.mem_write(address, code)
    if error_address is not None:
        map_page(error_address)
    return uc


def call(uc, address, obj, arg, value=0):
    for register, word in ((UC_ARM_REG_R0, obj), (UC_ARM_REG_R1, arg),
                           (UC_ARM_REG_R2, value), (UC_ARM_REG_SP, STACK),
                           (UC_ARM_REG_LR, STOP)):
        uc.reg_write(register, word & 0xffffffff)
    uc.emu_start(address, STOP, count=4096)
    assert uc.reg_read(UC_ARM_REG_PC) == STOP
    return uc.reg_read(UC_ARM_REG_R0)


def ctor_case(start, code, resize, provider, count, refuse):
    uc = mapped(((start, code), (resize, bytes(4))), None)
    uc.mem_write(OBJECT - 1, bytes([0x5a]) * 22)
    uc.mem_write(ITEMS - 1, bytes([0x5a]) * 66)
    events = []
    fills = []

    def guard(_uc, address, size, _data):
        if address == resize:
            obj = uc.reg_read(UC_ARM_REG_R0)
            requested = signed(uc.reg_read(UC_ARM_REG_R1))
            assert obj == OBJECT and words(uc, obj + 4, 4) == (0, 0, 0, 5)
            line = f'{requested} {int(refuse and requested > 0)}\n'
            output = subprocess.check_output([provider, 'provider'], input=line, text=True)
            ok, attempts, total, capacity, present, *items = map(int, output.split())
            assert len(items) == capacity and all(item == 1 for item in items)
            if present:
                uc.mem_write(ITEMS, bytes(items))
                uc.mem_write(obj + 4, struct.pack('<4I', ITEMS, total, capacity, 5))
            events.append({'symbol': RESIZE, 'requested': requested, 'result': ok,
                           'allocation_attempts': attempts, 'capacity': capacity})
            uc.reg_write(UC_ARM_REG_R0, ok)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        else:
            assert start <= address < start + len(code) - 4, (address, size)

    def writes(_uc, _access, address, size, value, _data):
        if STACK - 32 <= address < address + size <= STACK:
            return
        if OBJECT <= address < address + size <= OBJECT + 20:
            return
        assert ITEMS <= address < ITEMS + 64 and size == 1 and value == 0
        fills.append(address - ITEMS)

    uc.hook_add(UC_HOOK_CODE, guard)
    uc.hook_add(UC_HOOK_MEM_WRITE, writes)
    assert call(uc, start, OBJECT, count) == OBJECT
    vtable, pointer, total, capacity, delta = words(uc, OBJECT, 5)
    assert vtable == struct.unpack('<I', code[-4:])[0] and delta == 5
    assert fills == list(range(capacity))
    assert uc.mem_read(OBJECT - 1, 1) == uc.mem_read(OBJECT + 20, 1) == b'\x5a'
    assert uc.mem_read(ITEMS - 1, 1) == uc.mem_read(ITEMS + capacity, 1) == b'\x5a'
    return {'input': [count, int(refuse)], 'resize_calls': events,
            'result': [signed(total), capacity, int(bool(pointer)), *uc.mem_read(ITEMS, capacity)],
            'fill_offsets': fills}


def set_case(start, code, visible, visible_code, error_address, count, index, value, error):
    uc = mapped(((start, code), (visible, visible_code)), error_address)
    capacity = (count + 4) // 5 * 5
    uc.mem_write(OBJECT - 1, b'\x5a' + struct.pack('<5I', 0, ITEMS, count, capacity, 5) + b'\x5a')
    uc.mem_write(PEER, struct.pack('<5I', 0, 0, 0, 0, 5))
    uc.mem_write(ITEMS - 1, b'\x5a' + bytes(i % 2 for i in range(count))
                 + bytes(capacity - count) + b'\x5a')
    uc.mem_write(error_address, bytes([error]))
    store_events = []

    def guard(_uc, address, _size, _data):
        assert any(begin <= address < end for begin, end in
                   ((start, start + len(code) - 4), (visible, visible + len(visible_code) - 4)))

    def writes(_uc, _access, address, size, stored, _data):
        if STACK - 32 <= address < address + size <= STACK:
            return
        assert size == 1
        if address == error_address:
            store_events.append(['error', stored])
        else:
            assert ITEMS <= address < ITEMS + count
            store_events.append(['item', address - ITEMS, stored])

    uc.hook_add(UC_HOOK_CODE, guard)
    uc.hook_add(UC_HOOK_MEM_WRITE, writes)
    call(uc, start, OBJECT, index, value)
    assert uc.mem_read(OBJECT - 1, 1) == uc.mem_read(OBJECT + 20, 1) == b'\x5a'
    assert uc.mem_read(ITEMS - 1, 1) == uc.mem_read(ITEMS + capacity, 1) == b'\x5a'
    assert words(uc, OBJECT, 5) == (0, ITEMS, count, capacity, 5)
    expected_stores = []
    if index < 0:
        expected_stores = [['error', value]]
    elif index < count:
        expected_stores = [['item', index, value]]
    assert store_events == expected_stores
    new_error, = uc.mem_read(error_address, 1)
    result = [count, capacity, int(bool(capacity)), *uc.mem_read(ITEMS, capacity),
              new_error, call(uc, visible, OBJECT, index), call(uc, visible, PEER, -1), 1]
    return {'input': [count, index, value, error], 'stores': store_events, 'result': result}


def observe(context, provider):
    rows = []
    for entry in context['originals']:
        original = entry['original']
        path = Path(original['elf_path'])
        raw = path.read_bytes()
        assert digest(raw) == original['elf']
        with path.open('rb') as stream:
            elf = ELFFile(stream)
            target, code = symbol_range(elf, raw, original['mangled'])
            assert target == {key: original[key] for key in ('address', 'size', 'section')} | {
                'offset': original['file_offset']}
            assert digest(code) == original['range_sha256'] and code.hex() == original['range_hex']
            start = target['address']
            symtab = elf.get_section_by_name('.symtab')
            if original['mangled'].endswith('setVisibleEib'):
                visible, visible_code = symbol_range(elf, raw, VISIBLE)
                assert digest(visible_code) == VISIBLE_SHA[original['role']]
                error, = symtab.get_symbol_by_name(ERROR)
                error_address = error['st_value']
                assert elf.get_section(error['st_shndx'])['sh_type'] == 'SHT_NOBITS'
                assert struct.unpack('<I', code[-4:])[0] == error_address
                assert struct.unpack('<I', visible_code[-4:])[0] == error_address
                cases = [set_case(start, code, visible['address'], visible_code, error_address,
                                  count, index, value, error)
                         for count in (0, 1, 5, 6, 11)
                         for index in (-2147483648, -1, *range(count + 2), 2147483647)
                         for value, error in itertools.product((0, 1), repeat=2)]
                detail = {'error_symbol': ERROR, 'error_address': error_address,
                          'reader': {'symbol': VISIBLE, **visible,
                                     'range_sha256': digest(visible_code)}}
            else:
                resize, = symtab.get_symbol_by_name(RESIZE)
                instructions = list(Cs(CS_ARCH_ARM, CS_MODE_ARM).disasm(code[:-4], start))
                calls = [int(insn.op_str.lstrip('#'), 16) for insn in instructions if insn.mnemonic == 'bl']
                assert calls[:2] == [resize['st_value']] * 2 and len(calls) == 4
                pairs = [(n, False) for n in (0, 1, 4, 5, 6, 9, 10, 11, 16, 31, -1)]
                pairs += [(n, True) for n in (0, 1, 5, 6, 11)]
                cases = [ctor_case(start, code, resize['st_value'], provider, n, fail)
                         for n, fail in pairs]
                detail = {'resize_symbol': RESIZE, 'resize_address': resize['st_value'],
                          'call_targets': calls}
        identity = {field: value for field, value in original.items() if field != 'range_hex'}
        rows.append({'original': identity, **detail, 'cases': cases})
    return rows
