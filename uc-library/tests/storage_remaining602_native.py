"""Six exact original ARM targets, explicit imported provider boundaries, and real provider replay.
Native imported CCL methods are modeled from pinned source; no Core firmware body
is recovered or executed. Native cache parsing state is supplied independently.
"""
import argparse
import functools
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import struct
import subprocess
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
ROOT=Path(__file__).resolve().parents[2]
CANONICAL=Path('/home/rs/projects/opencs/ai-line-analysis')
SCRATCH=ROOT/'temp/recovery-work/storage-remaining602'
PROVIDER=CANONICAL/'temp/core-upstream/root-integration-01/upstream-core/sdk'
SYMBOLS=[]
for i in range(1,7):
    p=ROOT/f'temp/recovery-work/sqlite-issued/storage-remaining6-followup02/storage_remaining6_{i}02/CONTEXT.json'
    SYMBOLS.append(json.loads(p.read_text())['task']['originals'][0])
WRAPS=['remove','_ZN8Presonus5Mixer14MixerComponent9getFilterENS0_18MixerComponentBase6FilterEPN4Core8Portable9ComponentE',
'_ZN8Presonus2UC20ServerImplementation13sendToClientsERNS0_5EventEi','_ZN8Presonus5Mixer17AVBCascadeManager12presetStoredEPKci',
'_ZN8Presonus5Panel15PresetNameCache13parseFileNameERKN4Core8Portable8FileNameERNS2_13CStringBufferILi64EEERNS7_ILi32EEERi',
'_ZN8Presonus5Panel15PresetNameCache11cachePresetEPKcS3_i','_ZN4Core8Portable9FileUtils10deleteFileEPKc',
'_ZN4Core8Portable12ArchiveUtils16saveInBackgroundEPKcRKNS0_10AttributesEPNS0_23FileIOCompletionHandlerENS0_8Archiver6FormatENS0_18FileStorageContext4ModeEi',
'_ZN4Core8Portable13FileIOManager15addExternalTaskEPNS0_14BackgroundTaskEPKcPNS0_23FileIOCompletionHandlerEb',
'_ZN4Core8Portable12ArchiveUtils10saveToFileEPKcRKNS0_10AttributesENS0_8Archiver6FormatEPNS0_18FileStorageContextEi']

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(argv,extra_env=None):
    SCRATCH.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,**{k:str(SCRATCH) for k in ['TMPDIR','TMP','TEMP']},PYTHONDONTWRITEBYTECODE='1')
    env.update(extra_env or {})
    p=subprocess.run([str(x) for x in argv],check=True,text=True,capture_output=True,env=env)
    return dict(argv=[str(x) for x in argv],returncode=p.returncode,stdout=p.stdout,stderr=p.stderr)

def scenarios():
    cases=[]
    for method in range(1,7):
        variants=[(1,'channel',1,1,1,0,0)]
        if method==1:variants=[(slot,'channel',1,1,nc,exc,0) for slot in [-3,0,3] for nc in [0,2] for exc in ([0,1] if nc else [0])]
        if method==2:variants=[(slot,ext,1,child,1,0,fail) for slot in [0,1] for ext in ['channel','geq','reverb','delay','unknown','scene'] for child in ([0,1] if ext=='channel' else [1]) for fail in ([0,1] if ext=='channel' and child else [0])]
        if method==3:variants=[(slot,'channel',1,1,nc,exc,0) for slot in [0,1,3] for nc in [0,2] for exc in ([0,1] if nc else [0])]
        if method==4:variants=[(slot,'scene',notify,1,1,0,0) for slot in [-1,0,1,3] for notify in [0,1]]
        if method==5:variants=[(slot,'scene',notify,1,nc,exc,0) for slot in [1,3] for notify in [1,2] for nc in [0,2] for exc in ([0,1] if nc else [0])]
        if method==6:variants=[(slot,'scene',0,1,1,0,0) for slot in [1,3]]
        for variant in variants:cases.append(dict(method=method,args=list(variant)))
    cases.append(dict(method=6,args=[1,"scene",0,1,1,0,0],throw_save=True))
    cases.extend([dict(method=1,args=[1,"channel",1,1,1,0,0],display_name="D"*300),dict(method=3,args=[1,"channel",1,1,1,0,0],display_name="D"*300)])
    return cases

@functools.lru_cache(maxsize=1)
def metadata():
    path=CANONICAL/'rootfs/RM16AI_Rack_13731/home/root/mixer';data=path.read_bytes()
    assert hashlib.sha256(data).hexdigest()==SYMBOLS[0]['elf']
    elf=ELFFile(io.BytesIO(data));table=elf.get_section_by_name('.symtab');proof=[]
    for original in SYMBOLS:
        entry=table.get_symbol_by_name(original['mangled'])[0];sec=elf.get_section(entry['st_shndx']);offset=sec['sh_offset']+entry['st_value']-sec['sh_addr']
        assert (entry['st_value'],entry['st_size'],entry['st_shndx'])==(original['address'],original['size'],12)
        assert hashlib.sha256(data[offset:offset+original['size']]).hexdigest()==original['range_sha256']
        proof.append(dict(**original,file_offset=offset,section_name=sec.name))
    return [(s['p_vaddr'],s.data()) for s in elf.iter_segments() if s['p_type']=='PT_LOAD'],proof

def native(case):
    method=case['method'];slot,extension,notify,child,roster,exc,fail=case['args']
    segments,proof=metadata();u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x1000000)
    for addr,data in segments:u.mem_write(addr,data)
    THIS=0x800000;CACHE=0x810000;PARAM=0x820000;FILTER=0x830000;VT=0x840000;HEAP=0x850000;STOP=0x900000
    regs=[UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3]
    def r(i):return u.reg_read(regs[i])
    def word(p):return struct.unpack('<I',bytes(u.mem_read(p,4)))[0]
    def put(p,v):u.mem_write(p,struct.pack('<I',v&0xffffffff))
    def s(p):
        if not p:return ''
        return bytes(u.mem_read(p,1024)).split(b'\0',1)[0].decode()
    def w(p,v,maxlen=256):u.mem_write(p,v.encode()[:maxlen-1]+b'\0')
    def ret(v=None):
        if v is not None:u.reg_write(UC_ARM_REG_R0,v&0xffffffff)
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    type_='scene' if extension=='scene' else extension if extension in ['geq','reverb','delay'] else 'channel'
    filename=f'presets/{type_}/{slot+1}.  New  .{extension}'
    mapped='/local/presets/'+filename.rsplit('/',1)[1]
    w(0x860000,filename);u.mem_write(0x861000,case.get('display_name','Display').encode()+b'\0');w(0x862000,'target' if child else 'absent')
    put(THIS,VT);put(VT+0x80,0x910000);put(PARAM,VT+0x100);put(VT+0x24,0x910004);put(VT+0x124,0x910004)
    put(0x494c0c,0x870000);put(0x493964,1);put(0x493968,1)
    trace=[];queued={};attributes={};currentkey='';nextalloc=HEAP;currentid='';url='';eventtype=0
    def emit(*values):trace.append(list(values))
    active=[];halt=False
    def hook(uc,pc,size,user):
        nonlocal nextalloc,currentkey,currentid,url,eventtype,halt
        if pc==STOP:uc.emu_stop();return
        if any(lo<=pc<hi for lo,hi in active):return
        a,b,c,d=r(0),r(1),r(2),r(3);sp=uc.reg_read(UC_ARM_REG_SP)
        if pc in [0x129ba4,0xbc80,0x1cf90,0x1debc]:w(a,s(b),64 if pc==0x1cf90 else 32 if pc==0x1debc else 256);ret(a)
        elif pc==0x128dc4:
            val=s(a).rsplit('/',1)[-1];w(b,val.rsplit('.',1)[1] if '.' in val else '');ret(1)
        elif pc==0xaf70:ret(0 if s(a)==s(b) else 1)
        elif pc==0x84b98:ret(CACHE)
        elif pc==0x851c4:
            w(c,'  New  ',64);w(d,'',32);put(word(sp),slot);emit('parse','  New  ','',slot,1);ret(1)
        elif pc==0x85ae0:
            # Imported pinned/provider contract, valid bounded slots only.
            w(a,f'/local/presets/{slot+1:02}.Old.{type_}');ret(a)
        elif pc==0x127998:emit('delete',s(a));ret(0)
        elif pc==0x857d4:emit('cache',s(b),s(c),d if d<0x80000000 else d-0x100000000);ret()
        elif pc==0x39574:w(a,s(a).strip(),64);ret(a)
        elif pc==0x35e00:w(a,mapped);ret(a)
        elif pc==0x119c64:ret(PARAM if child else 0)
        elif pc==0x910000:emit('filter',b,int(c!=0));ret(FILTER)
        elif pc==0x910004:
            assert word(b+0x20)==FILTER # Native OutputStorage.filter +0x20
            emit('save')
            if case.get('throw_save'):halt=True;uc.emu_stop()
            else:ret(1)
        elif pc==0x121dbc:ret(0x880000)
        elif pc in [0x121a68,0x117950,0x2f178,0x1228b0,0x122720,0x10f578,0x11697c]:ret()
        elif pc==0xa7e4:
            ptr=nextalloc;nextalloc+=0x1000;ret(ptr)
        elif pc==0x118ec8:
            assert d==0 and word(sp)==0 and word(sp+4)==0
            emit('background',s(a),d,word(sp),word(sp+4));queued.update(handler=c,filename=s(a));ret(0 if fail else 1)
        elif pc==0x12a104:
            emit('external',s(c),int(d!=0),word(sp));queued.update(task=b,handler=d,filename=s(c));ret(1)
        elif pc==0x119098:
            emit('file',s(a),c,d,word(sp));ret(0)
        elif pc==0xae68:u.mem_write(a,bytes(u.mem_read(b,c)));ret(a)
        elif pc==0x1004e4:currentid=s(b);attributes.clear();ret(a)
        elif pc==0x122b78:currentkey=s(b);ret(0x890000)
        elif pc==0x12445c:attributes[currentkey]=s(b);ret()
        elif pc==0x11b9dc:w(b,'notification');ret()
        elif pc==0x100484:url=s(b);ret()
        elif pc==0x1008e0:eventtype=c;assert d==0;ret(a)
        elif pc==0xfdbd4:
            emit('notification',currentid,attributes['presetFile'],attributes['presetName'],attributes['presetType'],url,eventtype,c)
            if exc and roster:halt=True;uc.emu_stop()
            else:ret(1)
        elif pc==0x325a4:
            # Genuine original callee is tested separately; capture by-value call.
            buf=b''.join(struct.pack('<I',r(i)) for i in [1,2,3])+bytes(u.mem_read(sp,244))
            emit('notification','StoredPreset',buf.split(b'\0',1)[0].decode(),s(word(sp+244)),s(word(sp+248)),'notification',0x4a4d,0)
            if exc and roster:halt=True;uc.emu_stop()
            else:ret()
        elif pc==0x5e33c:emit('cascade',s(b),c if c<0x80000000 else c-0x100000000);ret()
        else:raise AssertionError((method,hex(pc),hex(a),hex(b)))
    u.hook_add(UC_HOOK_CODE,hook)
    def execute(index,arg0=THIS,arg1=0x860000,arg2=0x861000,arg3=1):
        nonlocal active,halt
        target=SYMBOLS[index-1];active=[(target['address'],target['address']+target['size'])]
        if index==2 and extension=='scene':active.append((SYMBOLS[3]['address'],SYMBOLS[3]['address']+SYMBOLS[3]['size']))
        u.reg_write(UC_ARM_REG_SP,0xf00000);u.reg_write(UC_ARM_REG_LR,STOP)
        for i,v in enumerate([arg0,arg1,arg2,arg3]):u.reg_write(regs[i],v)
        u.emu_start(target['address'],STOP+4,count=10000)
        assert halt or u.reg_read(UC_ARM_REG_PC)==STOP
        return u.reg_read(UC_ARM_REG_R0)
    if method==1:
        value=b'callback.channel\0'.ljust(256,b'\0');u.mem_write(0xf00000,value[12:]);w(0x863000,'channel');put(0xf00000+244,0x861000);put(0xf00000+248,0x863000);put(0xf00000+252,slot)
        vals=struct.unpack('<III',value[:12]);execute(1,THIS,*vals);result=False
    else:
        parent=2 if method in [2,3] else 4
        result=bool(execute(parent,THIS,0x860000,0x861000,0x862000 if parent==2 else int(notify!=0)))
        if method in [3,5]:
            w(0x864000,'changed.callback');execute(method,queued['handler'],0x864000)
        if method==6:execute(6,queued['task'])
    return dict(trace=trace,result=result,exception=halt,queued=queued)

def compile_replay():
    flags=['c++','-std=c++20','-UNDEBUG','-DCORE_USE_OPENSSL=1','-DPRESONUS_HAS_UPSTREAM_CORE=1','-Ulinux','-Iuc-library/include','-isystem',str(PROVIDER/'include/presonus-core-5'),'-ffunction-sections','-fdata-sections','-MD']
    commands=[];sources=['uc-library/src/Presonus/Mixer/MixerComponentBase.cpp','uc-library/tests/storage_remaining602_replay.cpp']
    for src,obj in zip(sources,['production','replay']):commands.append(run([*flags,'-MF',SCRATCH/(obj+'.d'),'-c',src,'-o',SCRATCH/(obj+'.o')]))
    closure=[];owned={*sources,'uc-library/include/presonus/mixer/MixerComponentBase.hpp'}
    for obj in ['production','replay']:
        for token in shlex.split((SCRATCH/(obj+'.d')).read_text().replace('\\\n',' '))[1:]:
            p=Path(token).resolve();h=sha(p)
            if p.is_relative_to(ROOT):
                rel=str(p.relative_to(ROOT))
                if rel not in owned:assert sha(CANONICAL/rel)==h,rel
            entry=dict(path=str(p),sha256=h);sdk=PROVIDER/'include/presonus-core-5'
            if p.is_relative_to(sdk):
                upstream=CANONICAL/'third_party/ccl-framework'/p.relative_to(sdk)
                if upstream.exists():assert sha(upstream)==h;entry['pinned_source']=str(upstream)
            closure.append(entry)
    build=CANONICAL/'temp/core-upstream/root-integration-01'
    archives=[build/'libpresonus_uc.a',PROVIDER/'lib/libcorelib.a',PROVIDER/'lib/libpresonus_core_allocator.a',PROVIDER/'lib/libpresonus_png.a',PROVIDER/'lib/libpresonus_zlib.a',build/'private-glibc29-provider/libpresonus_private_glibc29.a']
    bindings=[dict(path=str(p),sha256=sha(p)) for p in archives]
    commands.append(run(['c++',SCRATCH/'replay.o',SCRATCH/'production.o','-Wl,--gc-sections','-Wl,-Map='+str(SCRATCH/'replay.map'),*[f'-Wl,--wrap={s}' for s in WRAPS],'-Wl,--start-group',*archives,'-Wl,--end-group','-pthread','-ldl','-lssl','-lcrypto','-lm','/usr/lib/x86_64-linux-gnu/libcurl.so.4.8.0',str(CANONICAL/'temp/core-upstream/external-dev/usr/lib/x86_64-linux-gnu/libdns_sd.so'),'-Wl,-rpath,'+str(CANONICAL/'temp/core-upstream/external-dev/usr/lib/x86_64-linux-gnu'),'-o',SCRATCH/'replay']))
    (SCRATCH/'compile.json').write_text(json.dumps(dict(commands=commands,closure=closure,archives=bindings,executable_sha256=sha(SCRATCH/'replay')),indent=2)+'\n')

def symbols(executable):
    defined={line.split()[-1]:line.split()[:-1] for line in run(['nm','--defined-only',executable])['stdout'].splitlines() if len(line.split())>=3}
    for original in SYMBOLS:assert original['mangled'] in defined,original['mangled']
    rows=run(['readelf','--wide','--syms',executable])['stdout'].splitlines()
    for original in SYMBOLS:
        matches=[line.split() for line in rows if line.split() and line.split()[-1]==original['mangled']]
        assert len(matches)==1 and matches[0][3]=='FUNC' and int(matches[0][2])>0 and matches[0][6]!='UND'
    reloc=run(['objdump','-r',SCRATCH/'production.o'])['stdout']
    for expected in WRAPS[1:]:
        if 'deleteFile' not in expected:assert any(line.split()[-1]==expected+'-0x0000000000000004' for line in reloc.splitlines() if line.split()),expected
    print('Six exact original definitions and actual provider call relocations verified')
    return {i+1:int(defined[x['mangled']][0],16) for i,x in enumerate(SYMBOLS)}

def oracle(fixture):
    cases=[]
    for c in scenarios():cases.append(dict(**c,native=native(c)))
    fixture.write_text(json.dumps(dict(originals=metadata()[1],cases=cases),indent=2)+'\n');print(len(cases),'native scenarios')

def replay(fixture,executable):
    offsets=symbols(executable);cases=json.loads(fixture.read_text())['cases']
    for c in cases:
        argv=[executable,str(c['method']),*map(str,c['args']),format(offsets[c['method']],'x')]
        extra={'STORAGE_REPLAY_NAME':c.get('display_name','Display')}
        if c.get('throw_save'):extra['STORAGE_REPLAY_THROW_SAVE']='1'
        result=run(argv,extra);lines=result['stdout'].splitlines();trace=[json.loads(line) for line in lines if line.startswith('[')]
        expected=c['native']['trace']
        # Original app returns true even on provider serialization failure;
        # portable deliberately retains handler ownership and returns false.
        assert trace==expected,(c,trace,result['stdout'])
        state=list(map(int,next(line for line in lines if line.startswith('RESULT ')).split()[1:]))
        expected_result=c['native']['result'] and not (c['method']==2 and c['args'][-1])
        assert state[0]==int(expected_result) and state[1]==int(c['native']['exception']),(c,state)
        notification=any(row[0]=='notification' for row in trace)
        throws_network=c['args'][5] and c['args'][4] and notification
        expected_sends=(1 if throws_network else c['args'][4] if notification else 0)
        if any(row[0]=='cascade' for row in trace) and c['args'][2]==2:expected_sends+=1
        assert state[2:]==[expected_sends,int(notification and not throws_network)],(c,state)

    print(len(cases),'actual-provider scenarios matched native app traces within explicit failure adaptation')

def provider_check(executable):
    import tempfile
    receipts=[]
    for method,ext,notify in [(2,'channel',1),(2,'geq',1),(2,'reverb',1),(4,'scene',1),(4,'scene',0)]:
        folder=Path(tempfile.mkdtemp(prefix='queue-',dir=SCRATCH)).relative_to(ROOT)
        result=run([executable,str(method),'1',ext,str(notify),'1','1','0','0','0'],{'STORAGE_REPLAY_REAL':'1','STORAGE_REPLAY_FOLDER':str(folder)})
        rows=result['stdout'].splitlines();queue=next(row for row in rows if row.startswith('QUEUE ')).split(maxsplit=3)
        assert list(map(int,queue[1:3]))==[int(method==4),int(method!=4 or notify!=0)]
        saved=json.loads((ROOT/queue[3]).read_text())
        if ext=='channel':assert 'gain' not in saved and saved['eq']['gain']==3 and saved['eq']['secret']==7
        if ext=='geq':assert saved['gain']==3 and 'secret' not in saved
        if ext=='reverb':assert saved['gain']==3 and saved['secret']==7 and 'loaded_num' not in saved
        if ext=='scene':assert saved['gain']==3 and saved['secret']==7 and 'mixscene' not in saved
        trace=[json.loads(row) for row in rows if row.startswith('[')]
        notifications=[row for row in trace if row[0]=='notification']
        if method==4 and not notify:assert not notifications
        else:
            assert len(notifications)==1
            expected='presets/scene/2.  New  .scene' if method==4 else str(folder)+'/2.  New  .'+ext
            assert notifications[0][2]==expected
        receipts.append(dict(**result,saved=saved,output_sha256=sha(ROOT/queue[3])))
    for method,slot,ext in [(0,1,'channel'),(2,-1,'channel'),(2,5,'channel'),(4,5,'scene')]:
        guard=run([executable,str(method),str(slot),ext,'1','1','1','0','0','0'])
        rows=guard['stdout'].splitlines()
        assert rows[-1]=='RESULT 0 1 0 0',guard
        trace=[json.loads(row) for row in rows if row.startswith('[')]
        assert all(row[0]=='parse' for row in trace),guard
        receipts.append(dict(kind='portable_domain_guard',**guard))
    (SCRATCH/'provider-queue.json').write_text(json.dumps(receipts,indent=2)+'\n')
    print('Five actual pinned CCL queued saves: mapped output/original scene notification, real completion and exactly-once task/handler deallocation verified')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['compile','symbols','native','native-check','replay','provider-check']);p.add_argument('--fixture',type=Path,default=SCRATCH/'fixtures.json');p.add_argument('--executable',type=Path,default=SCRATCH/'replay');a=p.parse_args()
    if a.action=='compile':compile_replay()
    elif a.action=='symbols':symbols(a.executable)
    elif a.action=='native':oracle(a.fixture)
    elif a.action=='native-check':
        regenerated=SCRATCH/'native-recheck.json';oracle(regenerated);assert regenerated.read_bytes()==a.fixture.read_bytes()
    elif a.action=='provider-check':provider_check(a.executable.resolve())
    else:replay(a.fixture,a.executable.resolve())
