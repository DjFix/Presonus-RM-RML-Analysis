"""Original app + hash-bound shipped libstdc++ delete; actual host allocation/free.
Core bodies remain opaque boundaries; firmware libc/dynamic loading excluded.
"""
import ctypes
import hashlib
import json
import pathlib
import struct
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

HERE = pathlib.Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'uc-library/CMakeLists.txt').is_file())
BINDINGS = json.loads((HERE / 'targets.json').read_text())
OBJ, BITMAP, STACK, STOP = 0x400000, 0x410000, 0x500000, 0x600000
LIBBASE, BRIDGE = 0x800000, 0x601000
LIBC = ctypes.CDLL(None)
LIBC.posix_memalign.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_size_t, ctypes.c_size_t]
LIBC.free.argtypes = [ctypes.c_void_p]

def sha(b):
    return hashlib.sha256(b).hexdigest()

def run(row, subject_a, subject_b, image):
    blob = (ROOT / row['input_elf']).read_bytes()
    assert sha(blob) == row['original_elf_sha256']
    raw = blob[row['file_offset']:row['file_offset'] + row['size']]
    assert sha(raw) == row['bytes_sha256']
    u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    u.mem_map(0, 0x300000)
    eh = struct.unpack_from('<16sHHIIIIIHHHHHH', blob)
    for i in range(eh[12]):
        s = struct.unpack_from('<IIIIIIIIII', blob, eh[6] + i * eh[11])
        if s[2] & 2 and s[1] != 8 and s[5]:
            u.mem_write(s[3], blob[s[4]:s[4] + s[5]])
    provider = BINDINGS['allocator_provider']
    provider_blob = (ROOT / provider['provider_path']).read_bytes()
    assert sha(provider_blob) == provider['provider_sha256']
    ds = provider['delete_symbol']
    assert sha(provider_blob[ds['file_offset']:ds['file_offset'] + ds['size']]) == ds['sha256']
    u.mem_map(LIBBASE, 0x100000)
    ph = struct.unpack_from('<16sHHIIIIIHHHHHH', provider_blob)
    for i in range(ph[10]):
        seg = struct.unpack_from('<IIIIIIII', provider_blob, ph[5] + i * ph[9])
        if seg[0] == 1:
            u.mem_write(LIBBASE + seg[2], provider_blob[seg[1]:seg[1] + seg[4]])
    u.mem_write(LIBBASE + 0xaa540, struct.pack('<I', BRIDGE))
    allocation = ctypes.c_void_p()
    assert LIBC.posix_memalign(ctypes.byref(allocation), 4096, 4096) == 0
    u.mem_map_ptr(OBJ, 0x1000, 7, allocation.value)
    for a in (BITMAP, STACK, STOP, BRIDGE):
        u.mem_map(a, 0x1000)
    u.mem_write(OBJ, bytes([0xa5]) * 0x100)
    is_ctor = 'C2E' in row['mangled']
    if not is_ctor:
        for off, value in ((0x58, BITMAP if image else 0), (0x60, subject_a), (0x64, subject_b)):
            u.mem_write(OBJ + off, struct.pack('<I', value))
        u.mem_write(BITMAP + 0x34, struct.pack('<I', 3))
    u.reg_write(UC_ARM_REG_R0, OBJ)
    u.reg_write(UC_ARM_REG_R1, 0x430000)
    u.reg_write(UC_ARM_REG_R2, 0x440000)
    u.reg_write(UC_ARM_REG_SP, STACK + 0xf00)
    u.reg_write(UC_ARM_REG_LR, STOP)
    result = {'mangled': row['mangled'], 'subject0x60': subject_a, 'subject0x64': subject_b,
              'image_present': image, 'events': [], 'executed_app_addresses': [], 'deallocated': False, 'provider_instructions': [], 'real_host_free_calls': 0}

    def code(uc, pc, size, _):
        if row['address'] <= pc < row['address'] + row['size']:
            result['executed_app_addresses'].append(pc)
            return
        if LIBBASE <= pc < LIBBASE + 0x100000:
            assert pc - LIBBASE in (0x88af4, 0x88af8, 0x88afc, 0x3e514, 0x3e518, 0x3e51c)
            result['provider_instructions'].append(pc - LIBBASE)
            return
        if pc == BRIDGE:
            assert uc.reg_read(UC_ARM_REG_R0) == OBJ
            LIBC.free(allocation)
            result['real_host_free_calls'] += 1
            uc.mem_unmap(OBJ, 0x1000)
            result['deallocated'] = True
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
            return
        names = {0xfaef0: 'Slider_C2_boundary', 0x11e2e0: 'removeObserver_boundary',
                 0xfb15c: 'Control_D2_boundary', 0xad5c: 'operator_delete_adapter'}
        if pc not in names:
            raise RuntimeError('Unexpected execution outside original app range: ' + hex(pc))
        args = [uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)]
        result['events'].append({'boundary': names[pc], 'address': pc, 'arguments': args})
        if pc == 0xad5c:
            assert args[0] == OBJ
            uc.reg_write(UC_ARM_REG_PC, LIBBASE + ds['address'])
            return
        # Return without simulating Core operations. Original app direct writes
        # remain observable; base state, observer list and exceptions are excluded.
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def write(uc, access, address, size, value, _):
        if OBJ <= address < OBJ + 0x100 or BITMAP <= address < BITMAP + 0x100:
            result['events'].append({'memory_write': address, 'size': size, 'value': value})

    u.hook_add(UC_HOOK_CODE, code)
    u.hook_add(UC_HOOK_MEM_WRITE, write)
    u.emu_start(row['address'], STOP, count=1000)
    result['returned_r0'] = u.reg_read(UC_ARM_REG_R0)
    result['bitmap_refcount_after'] = struct.unpack('<I', u.mem_read(BITMAP + 0x34, 4))[0]
    try:
        result['object_words_after'] = list(struct.unpack('<26I', u.mem_read(OBJ, 104)))
        result['object_readable_after'] = True
    except UcError:
        result['object_readable_after'] = False
    if not result['deallocated']:
        LIBC.free(allocation)
    return result

def provider_metadata():
    return BINDINGS['allocator_provider']

