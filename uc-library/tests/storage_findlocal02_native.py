"""Exact ARM findLocalFile execution; pinned CCL/libc imports are modeled boundaries.
No Core firmware body is executed or reconstructed. Cache lookup/constructor are
explicit app boundaries backed by supplied native-layout cache memory. Portable
replay uses actual production manager/cache and official CCL implementations.
"""
import argparse
import hashlib
import io
import os
from functools import lru_cache
import json
from pathlib import Path
import struct
import subprocess
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *

ROOT = Path(__file__).resolve().parents[2]
CANONICAL = Path('/home/rs/projects/opencs/ai-line-analysis')
SYMBOL = '_ZNK8Presonus5Mixer18MixerComponentBase13findLocalFileEN4Core11ConstStringE'
ELFHASH = '9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
RANGEHASH = 'a0ac26c78196ca9d40274c4529bb1ac67b6f40c5a65682ee14ea00b5340ccbce'
SCRATCH = ROOT / 'temp/recovery-work/storage-findlocal02'
PROVIDER = CANONICAL / 'temp/core-upstream/root-integration-01/upstream-core/sdk'
CASES = ['', '/', '//', '///', 'file', 'channel', 'channel/file', 'presets/channel/file',
         'presets/scene/file', 'presets/missing/file', '/else/channel/file',
         'presets//file', 'presets/channel/', 'presets/channel//file',
         '/home/root', '/home/rooted', '/home/root/file', 'x/home/root/file',
         'presets/channel/'+'a'*300, 'x'*300, 'presets/channel/a.b', '__NULL__']
FOLDERS = ['/local/channel', '/local/channel/', '', 'z'*254]

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

@lru_cache(maxsize=1)
def verified_metadata(elfdata):
    elf = ELFFile(io.BytesIO(elfdata)); table = elf.get_section_by_name('.symtab')
    sym = table.get_symbol_by_name(SYMBOL)[0]
    section = elf.get_section(sym['st_shndx']); offset = section['sh_offset']+sym['st_value']-section['sh_addr']
    assert (sym['st_value'], sym['st_size'], sym['st_shndx'],offset)==(220672,424,12,187904)
    assert hashlib.sha256(elfdata[offset:offset+424]).hexdigest()==RANGEHASH
    return [(seg['p_vaddr'],seg.data()) for seg in elf.iter_segments() if seg['p_type']=='PT_LOAD']

def native(elfdata, name, folder, initialized):
    segments = verified_metadata(elfdata)
    u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x1000000)
    for address, data in segments:u.mem_write(address,data)
    def r(i):return u.reg_read(UC_ARM_REG_R0+i)
    def s(p):
        if not p:return b''
        out=bytearray()
        while True:
            b=bytes(u.mem_read(p+len(out),1))
            if b==b'\0':return bytes(out)
            out.extend(b)
    def w(p,v):u.mem_write(p,v[:255]+b'\0')
    def word(p,v):u.mem_write(p,struct.pack('<I',v))
    def ret(v=None):
        if v is not None:u.reg_write(UC_ARM_REG_R0,v)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    singleton=struct.unpack('<I',bytes(u.mem_read(0x35fa0,4)))[0]
    word(singleton,0x810000 if initialized else 0)
    u.mem_write(0x800000,('' if name == '__NULL__' else name).encode()+b'\0')
    w(0x820045,folder.encode());w(0x830045,b'/home/root/scenes/')
    events=[]
    def hook(uc,pc,size,user):
        if pc==0x900000:uc.emu_stop();return
        if 0x35e00<=pc<0x35f9c:return
        a,b,c,d=r(0),r(1),r(2),r(3)
        if pc==0xad18:
            x=s(a).find(s(b));ret(a+x if x>=0 else 0)
        elif pc==0x129ba4:w(a,s(b));ret(a)
        elif pc==0x127acc:
            val=s(a);index=val.rfind(b'/')
            if index<0:w(b,val)
            elif index+1<len(val):w(b,val[index+1:])
            ret()
        elif pc==0xb0e4:
            x=s(a).find(bytes([b&255]));ret(a+x if x>=0 else 0)
        elif pc==0x39510:
            val=s(a);index=c if c<0x80000000 else c-0x100000000
            count=d if d<0x80000000 else d-0x100000000
            if 0<=index<len(val):
                if count<0:count=len(val)-index
                if count>0:w(b,val[index:index+count])
            ret()
        elif pc==0xae68:u.mem_write(a,bytes(u.mem_read(b,c)));ret(a)
        elif pc==0x84b08:
            key=s(b);events.append(['lookup',key.decode()]);ret((0x820000 if key==b'channel' else 0x830000 if key==b'scene' else 0) if initialized else 0)
        elif pc==0x1289f4:
            val=s(a);val+=b'' if val.endswith(b'/') else b'/'
            w(a,val[:255]+s(b));ret(a)
        elif pc==0xa7e4:events.append(['allocate',a]);ret(0x810000)
        elif pc==0x847b4:events.append(['manager_ctor']);ret(a)
        elif pc==0x126cfc:events.append(['addInstance']);ret()
        else:raise AssertionError(hex(pc))
    u.hook_add(UC_HOOK_CODE,hook)
    u.reg_write(UC_ARM_REG_R0,0x840000);u.reg_write(UC_ARM_REG_R1,0x850000);u.reg_write(UC_ARM_REG_R2,0x800000)
    u.reg_write(UC_ARM_REG_SP,0xf00000);u.reg_write(UC_ARM_REG_LR,0x900000)
    u.emu_start(0x35e00,0x900004,count=10000)
    assert u.reg_read(UC_ARM_REG_PC)==0x900000
    assert u.reg_read(UC_ARM_REG_R0)==0x840000
    return {'output':s(0x840000).decode(),'events':events,
            'singleton_initialized':bool(struct.unpack('<I',bytes(u.mem_read(singleton,4)))[0])}

def run(argv):
    env=dict(os.environ, TMPDIR=str(SCRATCH), TMP=str(SCRATCH), TEMP=str(SCRATCH), PYTHONDONTWRITEBYTECODE='1')
    p=subprocess.run([str(x) for x in argv],check=True,text=True,capture_output=True,env=env)
    return {'argv':[str(x) for x in argv],'stdout':p.stdout,'stderr':p.stderr,'returncode':p.returncode}

def compile_replay():
    SCRATCH.mkdir(parents=True,exist_ok=True)
    flags=['c++','-std=c++17','-DCORE_USE_OPENSSL=1','-DNDEBUG=1','-DPRESONUS_HAS_UPSTREAM_CORE=1','-Ulinux',
           '-Iuc-library/include','-isystem',str(PROVIDER/'include/presonus-core-5'),'-ffunction-sections','-fdata-sections','-MD']
    results=[]
    for source,obj in [('uc-library/src/Presonus/Mixer/MixerComponentBase.cpp','production'),('uc-library/tests/storage_findlocal02_replay.cpp','replay')]:
        results.append(run([*flags,'-MF',SCRATCH/(obj+'.d'),'-c',source,'-o',SCRATCH/(obj+'.o')]))
    # No linking until every nonowned project input matches canonical source.
    import shlex
    closure=[]
    owned={'uc-library/src/Presonus/Mixer/MixerComponentBase.cpp','uc-library/include/presonus/mixer/MixerComponentBase.hpp','uc-library/tests/storage_findlocal02_replay.cpp'}
    for obj in ['production','replay']:
        tokens=shlex.split((SCRATCH/(obj+'.d')).read_text().replace('\\\n',' '))[1:]
        for token in tokens:
            p=Path(token).resolve();h=sha(p)
            if p.is_relative_to(ROOT):
                rel=str(p.relative_to(ROOT))
                if rel not in owned:assert sha(CANONICAL/rel)==h,rel
            entry={'path':str(p),'sha256':h}
            sdk_include=PROVIDER/'include/presonus-core-5'
            if p.is_relative_to(sdk_include):
                source=CANONICAL/'third_party/ccl-framework'/p.relative_to(sdk_include)
                if source.exists():
                    assert sha(source)==h,str(p)
                    entry['pinned_source'] = str(source)
                    entry['pinned_source_sha256'] = h
            closure.append(entry)
    archives=[CANONICAL/'temp/core-upstream/root-integration-01/libpresonus_uc.a',PROVIDER/'lib/libcorelib.a',PROVIDER/'lib/libpresonus_core_allocator.a']
    bindings=[{'path':str(p),'sha256':sha(p)} for p in archives]
    results.append(run(['c++',SCRATCH/'replay.o',SCRATCH/'production.o','-Wl,--gc-sections','-Wl,-Map='+str(SCRATCH/'replay.map'),'-Wl,--start-group',*archives,'-Wl,--end-group','-pthread','-ldl','-lz','-o',SCRATCH/'replay']))
    (SCRATCH/'compile.json').write_text(json.dumps({'commands':results,'closure':closure,'archives':bindings,'executable_sha256':sha(SCRATCH/'replay')},indent=2)+'\n')

def symbols():
    rows=run(['nm','--defined-only',SCRATCH/'production.o'])['stdout'].splitlines()
    assert any(line.split()[-2:]==['T',SYMBOL] for line in rows)
    reloc=run(['objdump','-r',SCRATCH/'replay.o'])['stdout']
    assert SYMBOL in reloc
    linked=run(['nm','--defined-only',SCRATCH/'replay'])['stdout'].splitlines()
    assert sum(line.split()[-2:]==['T',SYMBOL] for line in linked)==1
    print('Exact production definition, replay call relocation and linked definition verified')

def oracle(output):
    p=CANONICAL/'rootfs/RM16AI_Rack_13731/home/root/mixer';data=p.read_bytes();assert hashlib.sha256(data).hexdigest()==ELFHASH
    cases=[]
    for folder in FOLDERS:
        for name in CASES:
            cases.append({'name':name,'folder':folder,'before':native(data,name,folder,False),'after':native(data,name,folder,True)})
    output.write_text(json.dumps({'elf_sha256':ELFHASH,'range_sha256':RANGEHASH,'cases':cases},indent=2)+'\n')
    print(len(cases),'native scenarios, each cold and registered')

def replay(fixture, executable):
    cases=json.loads(fixture.read_text())['cases']
    for case in cases:
        actual=run([executable,case['name'],case['folder']])['stdout'].splitlines()
        expected=[case['before']['output'],case['after']['output'],'2']
        assert actual==expected,(case,actual,expected)
    print(len(cases),'portable scenarios matched independently generated native fixtures')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['compile','symbols','native','native-check','replay']);p.add_argument('--fixture',type=Path,default=SCRATCH/'fixtures.json');p.add_argument('--executable',type=Path,default=SCRATCH/'replay');a=p.parse_args()
    if a.action=='compile':compile_replay()
    elif a.action=='symbols':symbols()
    elif a.action=='native':oracle(a.fixture)
    elif a.action=='native-check':
        regenerated=SCRATCH/'native-recheck.json'
        oracle(regenerated)
        assert regenerated.read_bytes()==a.fixture.read_bytes(), 'native fixture mismatch'
        print('Regenerated original ARM observations equal sealed fixture')
    else:replay(a.fixture,a.executable.resolve())
