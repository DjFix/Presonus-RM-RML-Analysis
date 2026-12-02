"""Direct original DigitalPot D1 + application Control D2; no Core execution."""
import importlib.util
import struct
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, __version__
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP
from elftools.elf.elffile import ELFFile
import hashlib

HELPER = Path('uc-library/tools/recovery/queue04_digital_pot_d1_native_helpers.py')
spec = importlib.util.spec_from_file_location('d0_native_helpers', HELPER)
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
D1 = '_ZN8Presonus5Panel17DigitalPotControlD1Ev'
INPUTS = [(Path('rootfs/CS18_v13840/home/root/surface'), helper.SURFACE),
          (Path('rootfs/RML16AI_Rack_13731/home/root/mixer'), helper.MIXER)]
PINS = {helper.SURFACE: '37b0808c9dbb87d660b1941abe22cd7bcc2d04be0fd5c23c13409ee5bb3c7e5f',
        helper.MIXER: 'b84c636fbb8638c9819c6a2d2cc3f0c2b65355b176e455ec8d22a21033e40ee2'}

def execute(path, expected):
    with path.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == expected
        f.seek(0)
        elf = ELFFile(f)
        original, code = helper.exact(elf, D1)
        parent, parent_code = helper.exact(elf, helper.D2)
        vtable, vtable_code = helper.exact(elf, helper.TABLE)
        control_vtable, _ = helper.exact(elf, helper.CONTROL_TABLE)
        observer, _ = helper.exact(elf, helper.OBSERVERS)
    assert original['sha256'] == PINS[expected]
    assert parent['sha256'] == helper.PINS[expected][1]
    assert helper.branch(code, original['address'], 28) == parent['address']
    assert all(helper.branch(parent_code, parent['address'], i) == observer['address'] for i in (124, 144, 164))
    vt, = struct.unpack_from('<I', code, len(code)-4)
    pvt, timers, _, _ = struct.unpack_from('<IIII', parent_code, len(parent_code)-16)
    assert vt == vtable['address'] + 8
    assert struct.unpack_from('<I', vtable_code, 16)[0] == original['address']
    assert pvt == control_vtable['address'] + 8
    receiver, stack, stop = 0x42000000, 0x43000000, 0x44000000
    parameters = [0x45000000 + 4096*i for i in range(3)]
    cases = []
    for count in (0, 1, 3):
        cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        pages = {a & ~4095 for a in (receiver, stack, stop, timers, observer['address'], *parameters)}
        for row, data in ((original,code),(parent,parent_code)):
            pages.update((row['address'] & ~4095, (row['address']+len(data)-1) & ~4095))
        for page in pages:
            cpu.mem_map(page,4096)
        for row,data in ((original,code),(parent,parent_code)):
            cpu.mem_write(row['address'],data)
        def write(at,value): cpu.mem_write(at,struct.pack('<I',value))
        def read(at): return struct.unpack('<I',cpu.mem_read(at,4))[0]
        write(receiver,0x55555555)
        write(receiver+4,0x7f7f7f7f)
        bound = parameters[:count]
        for i,p in enumerate(bound): write(receiver+8+i*4,p)
        writes,events = [],[]
        def observe(arm,pc,size,ctx):
            this = arm.reg_read(UC_ARM_REG_R0)
            if pc == parent['address']:
                assert this == receiver and read(receiver) == vt
                events.append('Control D2')
            elif original['address'] <= pc < original['address']+len(code)-4 or parent['address'] <= pc < parent['address']+len(parent_code)-16:
                return
            elif pc == observer['address']:
                assert this in bound and arm.reg_read(UC_ARM_REG_R1) == receiver and read(receiver) == pvt
                events.append('removeObserver '+str(parameters.index(this)))
                bound.remove(this)
                arm.reg_write(UC_ARM_REG_PC,arm.reg_read(UC_ARM_REG_LR))
            else:
                raise AssertionError('Unexpected native call/PC '+hex(pc))
        def capture(arm,access,at,size,value,ctx):
            if receiver <= at < receiver+4096: writes.append([at-receiver,size,value])
        cpu.hook_add(UC_HOOK_CODE,observe)
        cpu.hook_add(UC_HOOK_MEM_WRITE,capture)
        for reg,value in ((UC_ARM_REG_R0,receiver),(UC_ARM_REG_SP,stack+2048),(UC_ARM_REG_LR,stop)):cpu.reg_write(reg,value)
        cpu.emu_start(original['address'],stop,count=300)
        assert cpu.reg_read(UC_ARM_REG_PC)==stop and cpu.reg_read(UC_ARM_REG_SP)==stack+2048
        assert cpu.reg_read(UC_ARM_REG_R0)==receiver
        assert events==['Control D2',*('removeObserver '+str(i) for i in range(count))]
        assert not bound and read(receiver)==pvt and read(receiver+8)==0 and read(receiver+4)==0x7f7f7f7f
        assert writes == [[0,4,vt],[0,4,pvt],[8,4,0]]
        cases.append(dict(bound_count=count,events=events,receiver_retained=True,receiver_writes=writes))
    return dict(elf_sha256=expected,elf_path=str(path),original=original,control_d2=parent,vtable=vtable,remove_observer_boundary=observer,native_cases=cases)

def generate():
    return dict(unicorn_version=__version__,rows=[execute(*row) for row in INPUTS])
