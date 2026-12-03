"""Execute exact original ARM entries; real pinned CCL provider RPC boundaries.

Native app instructions determine dispatch, guards, group order, mode, save/load
continuation and filter forwarding. Core implementations are never recovered.
ARM object layouts exist only in this isolated execution model, not production.
"""
import argparse
import os
from functools import lru_cache
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
from elftools.elf.elffile import ELFFile
import unicorn
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *

ROOT = Path(os.environ["CLIPBOARD_ROOT"]).resolve()
BASE = Path(__file__).resolve().parent
PREFIX = 'sqlite_clipboard_three_'
BOUND = json.loads((BASE/"ORIGINALS.json").read_text())
ELF_PATH = ROOT / 'rootfs/CS18_v13840/home/root/surface'
SHA = '304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0'
SAVE_FILTER = '_ZNK8Presonus7Surface19FatChannelClipboard15CopyPasteFilter10shouldSaveEiPKcPv'
OBJECT, DATA, VTABLE, MIXER, OWNER, SOURCE = [0x1000000 + i * 0x1000 for i in range(6)]
TARGETS, PARAM, INFO, CONTROLLER, CHANNEL = [0x1010000 + i * 0x1000 for i in range(5)]
SAVE, LOAD, GROUP, STOP = [0x1018000 + i * 0x100 for i in range(4)]
STACK = 0x103f000
REGS = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]

def digest(b): return hashlib.sha256(b).hexdigest()

@lru_cache(maxsize=1)
def image():
    raw = ELF_PATH.read_bytes()
    assert digest(raw) == SHA
    elf = ELFFile(io.BytesIO(raw))
    symbols = {s.name:s for s in elf.get_section_by_name('.symtab').iter_symbols()}
    return raw, elf, symbols

def record(raw,elf,symbols,name):
    s=symbols[name]; sec=elf.get_section(s['st_shndx']); start=s['st_value'];size=s['st_size']
    assert sec['sh_addr'] <= start < start+size <= sec['sh_addr']+sec['sh_size']
    offset=sec['sh_offset']+start-sec['sh_addr'];body=raw[offset:offset+size]
    return dict(mangled=name,address=start,size=size,section=s['st_shndx'],file_offset=offset,range_sha256=digest(body))

class Machine:
    def __init__(self):
        self.raw,self.elf,self.symbols=image()
        self.u=Uc(UC_ARCH_ARM,UC_MODE_ARM);self.pages=set();self.calls=[];self.writes=[];self.executed=Counter()
        for segment in self.elf.iter_segments():
            if segment['p_type']=='PT_LOAD':
                self.map(segment['p_vaddr'],segment['p_memsz']);self.u.mem_write(segment['p_vaddr'],segment.data())
        self.map(OBJECT,0x40000)
        self.u.hook_add(UC_HOOK_CODE,self.hook)
        self.u.hook_add(UC_HOOK_MEM_WRITE,lambda u,a,addr,size,value,d:self.writes.append([addr,size,value]))
        self.handlers={};self.put(VTABLE+4,self.symbols[SAVE_FILTER]['st_value']);self.put(OBJECT,VTABLE)
    def map(self,a,size):
        for p in range(a&~4095,(a+size+4095)&~4095,4096):
            if p not in self.pages:self.u.mem_map(p,4096);self.pages.add(p)
    def put(self,a,*values): self.u.mem_write(a,b''.join(struct.pack('<I',v&0xffffffff) for v in values))
    def get(self,a): return struct.unpack('<I',self.u.mem_read(a,4))[0]
    def string(self,a): return bytes(self.u.mem_read(a,256)).split(b'\0')[0].decode()
    def ret(self,value=0):self.u.reg_write(UC_ARM_REG_R0,value&0xffffffff);self.u.reg_write(UC_ARM_REG_PC,self.u.reg_read(UC_ARM_REG_LR))
    def bind(self,name,fn):
        plt={'__dynamic_cast':0xae58,'strlen':0xb02c,'strncpy':0xb170}
        self.handlers[plt[name] if name in plt else self.symbols[name]['st_value']]=(name,fn)
    def hook(self,u,pc,size,data):
        allowed = [self.symbols[n] for n in [*[x["mangled"] for x in BOUND], SAVE_FILTER]]
        if pc not in self.handlers and not any(x['st_value'] <= pc < x['st_value'] + x['st_size'] for x in allowed):
            raise AssertionError(('unmodeled instruction outside application originals', hex(pc)))
        self.executed[pc]+=1
        if pc in self.handlers:
            name,fn=self.handlers[pc];args=[u.reg_read(r) for r in REGS];self.calls.append([name,*args]);fn(*args)
    def run(self,name,args):
        for r,v in zip(REGS,args):self.u.reg_write(r,v&0xffffffff)
        self.u.reg_write(UC_ARM_REG_SP,STACK);self.u.reg_write(UC_ARM_REG_LR,STOP)
        self.u.emu_start(self.symbols[name]['st_value'],STOP,count=100000)
        assert self.u.reg_read(UC_ARM_REG_PC)==STOP
        assert self.u.reg_read(UC_ARM_REG_SP)==STACK
        return self.u.reg_read(UC_ARM_REG_R0)
    def proof(self): return dict(calls=self.calls,writes=self.writes,executed=[[k,v] for k,v in sorted(self.executed.items())],stack_restored=True,returned=True)

def filter_native(case):
    # Inputs come from real pinned Parameter/controller/typed-object providers.
    t,obj,controller,channel,tag=case
    m=Machine();m.put(PARAM+12,INFO);m.put(INFO+4,tag)
    m.bind('_ZNK4Core8Portable9Parameter13getControllerEv',lambda *a:m.ret(CONTROLLER if controller else 0))
    m.bind('__dynamic_cast',lambda *a:m.ret(CHANNEL if channel else 0))
    name=BOUND[0]["mangled"]
    before=bytes(m.u.mem_read(PARAM,0x4000))
    result=m.run(name,[OBJECT,t,DATA,PARAM if obj else 0])
    assert before==bytes(m.u.mem_read(PARAM,0x4000))
    return result,m.proof()

class Provider:
    def __init__(self,exe,c):
        self.p=subprocess.Popen([str(exe),'provider',str(c)],cwd=ROOT,text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        self.filters=[]
    def rpc(self,command):
        self.p.stdin.write(command+'\n');self.p.stdin.flush()
        while True:
            line=self.p.stdout.readline();assert line,(command,self.p.poll())
            if line.startswith('FILTER '):
                values=line.split()[1:];inp=list(map(int,values[:5]));value,proof=filter_native(inp)
                self.filters.append(dict(input=inp,name=values[5],result=value,execution=proof))
                self.p.stdin.write(str(value)+'\n');self.p.stdin.flush()
            else:return line.strip()
    def close(self):
        self.p.stdin.close();assert self.p.wait(timeout=10)==0

def application_native(exe,n,c):
    m=Machine();provider=Provider(exe,c)
    def resize(a,capacity,*_):
        m.put(a+4,DATA);m.put(a+12,capacity);m.ret(1)
    m.bind('_ZN4Core6VectorIPNS_8Portable9ComponentEE6resizeEi',resize)
    m.put(OBJECT,0 if c==0 else OWNER,SOURCE if c!=1 else 0,VTABLE,DATA,1,5,5)
    m.put(DATA,0xdeadbeef)
    if n==2:
        m.bind('__dynamic_cast',lambda *a:m.ret(0 if c==2 else MIXER))
        m.put(MIXER,VTABLE);m.put(VTABLE+0x20,GROUP)
        def group(a,t,*_):
            id=int(provider.rpc('group '+str(t)).split()[1]);m.ret(TARGETS+id*0x100 if id else 0)
        m.handlers[GROUP]=('actual-MixerClientComponentBase.getChannelGroup',group)
        name=BOUND[1]["mangled"]
        m.run(name,[OBJECT,0 if c==0 else OWNER])
        assert m.get(OBJECT)==(0 if c==0 else OWNER)
        ids=[(m.get(m.get(OBJECT+12)+i*4)-TARGETS)//0x100 for i in range(m.get(OBJECT+16))]
        trace=provider.rpc('trace').split()[1:]
        expected='RESULT'+''.join(' '+str(i) for i in ids)+' |'+''.join(' '+s for s in trace)
    else:
        m.put(SOURCE,VTABLE);m.put(VTABLE+0x24,SAVE);m.put(VTABLE+0x20,LOAD)
        def collect(a,out,*_):
            ids=list(map(int,provider.rpc('collect').split()[1:]));m.put(out+4,DATA,len(ids),len(ids));m.put(DATA,*(TARGETS+i*0x100 for i in ids))
            for i in ids:m.put(TARGETS+i*0x100,VTABLE)
            m.ret()
        m.bind('_ZN8Presonus7Surface19FatChannelClipboard20collectPasteChannelsERN4Core6VectorIPNS2_8Portable9ComponentEEE',collect)
        m.bind('_ZN4Core8Portable18AttributeAllocator10getDefaultEv',lambda *a:m.ret(INFO))
        for name in ['_ZN4Core8Portable10AttributesC1ERNS0_18AttributeAllocatorE','_ZN4Core8Portable17AttributesBuilderC1ERNS0_10AttributesEb','_ZN4Core6VectorINS_8Portable17AttributesBuilder5StateEED1Ev','_ZN4Core8Portable10AttributesD1Ev','_ZN4Core6VectorIPNS_8Portable9ComponentEED1Ev']:
            m.bind(name,lambda *a:m.ret())
        def save(a,storage,*_):
            assert a==SOURCE;mode=m.string(storage);assert mode=='ignoreAltMemory';assert m.get(storage+32)!=0
            m.ret(int(provider.rpc('save '+mode).split()[1]))
        def load(a,storage,*_):
            mode=m.string(storage);assert mode=='ignoreAltMemory';assert m.get(storage+32)!=0
            m.ret(int(provider.rpc('load '+str((a-TARGETS)//0x100)+' '+mode).split()[1]))
        m.handlers[SAVE]=('actual-Component.save',save);m.handlers[LOAD]=('actual-Component.load',load)
        m.bind('strlen',lambda a,*_:m.ret(len(m.string(a))))
        def strncpy(dest,src,count,*_):m.u.mem_write(dest,bytes(m.u.mem_read(src,count)));m.ret(dest)
        m.bind('strncpy',strncpy)
        name=BOUND[2]["mangled"]
        m.run(name,[OBJECT]);expected=provider.rpc('result')
        assert m.get(OBJECT)==(0 if c==0 else OWNER) and m.get(OBJECT+4)==(SOURCE if c!=1 else 0)
    provider.close()
    return dict(case=c,expected=expected,execution=m.proof(),filter_executions=provider.filters)

def generate(exe,n):
    raw,elf,symbols=image();bound=BOUND[n-1];r=record(raw,elf,symbols,bound["mangled"])
    for k,v in r.items():assert bound[k]==v,(k,bound[k],v)
    if n==1:
        rows=[]
        for tag,controller,t,obj in [(218,0,0,0),(218,2,1348563553,0),(218,0,1348563553,1),(218,1,1348563553,1),(218,2,1348563553,1),(217,2,1348563553,1),(-1,2,1348563553,1),(219,2,1348563553,1),(218,2,1129270640,1)]:
            args=[str(tag),str(controller),str(t),str(obj)]
            provider=subprocess.check_output([str(exe),'filter-provider',*args],cwd=ROOT,text=True).split()[1:];inp=list(map(int,provider));res,proof=filter_native(inp)
            rows.append(dict(args=args,provider=inp,expected=f'RESULT {res} {res} 1',execution=proof))
    else:rows=[application_native(exe,n,c) for c in range(8)]
    return dict(version=1,elf_sha256=SHA,original=r,native_helper=record(raw,elf,symbols,SAVE_FILTER),unicorn=unicorn.__version__,cases=rows,limitations='Native ARM app entries executed. Core/provider constructors/destructors and vector allocation are bounded capture boundaries; live pinned CCL serialization, parameter, typed-object, filter and mixer-tree operations supply observations. Original ARM RTTI/layout, allocator failures, exceptions, hardware and ABI are unverified. Provider selection models collectPasteChannels dependency over real CCL tree; it is not credited as another reconstruction.')

