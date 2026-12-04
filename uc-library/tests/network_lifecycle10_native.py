"""Independent ARM application lifecycle observations; Core remains provider-bound."""
import argparse, hashlib, io, json, pathlib, struct
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

ROOT=pathlib.Path(__file__).resolve().parents[2]
PACKETS=pathlib.Path('temp/recovery-work/sqlite-issued/network-lifecycle10-20261204')
SHA='304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0'
def digest(b): return hashlib.sha256(b).hexdigest()
def native(out):
 raw=(ROOT/'rootfs/CS18_v13840/home/root/surface').read_bytes(); assert digest(raw)==SHA
 elf=ELFFile(io.BytesIO(raw)); syms={s.name:s for s in elf.get_section_by_name('.symtab').iter_symbols()}
 ranges=[]; cases=[]; fixture=[]
 contexts=[json.loads((ROOT/f).read_text()) for f in sorted(PACKETS.glob('*/CONTEXT.json'))]
 # pathlib glob is relative to the invocation root, checked by CLI.
 def verify(o):
  s=syms[o['mangled']];sec=elf.get_section(s['st_shndx']);offset=sec['sh_offset']+s['st_value']-sec['sh_addr']
  assert (s['st_value'],s['st_size'],s['st_shndx'])==(o['address'],o['size'],o['section'])
  assert offset==o['file_offset'];assert digest(raw[offset:offset+o['size']])==o['range_sha256'];ranges.append(dict(o,verified_offset=offset))
 for c in contexts:
  for x in c['originals']:verify(x['original'])
 assert len(ranges)==10
 def machine():
  u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x800000)
  for seg in elf.iter_segments():
   if seg['p_type']=='PT_LOAD':u.mem_write(seg['p_vaddr'],seg.data())
  u.mem_map(0x1000000,0x20000)
  return u
 def execute(u,s,setup,allowed,boundary,receiver=0x1000000):
  w=lambda a,v:u.mem_write(a,struct.pack('<I',v & 0xffffffff));r=lambda a:struct.unpack('<I',u.mem_read(a,4))[0]
  events=[];writes=[];pcs=[];setup(w,r)
  def hook(uc,addr,size,user):
   pcs.append(addr)
   if addr==0x101f000:uc.emu_stop();return
   if s['st_value']<=addr<s['st_value']+s['st_size']:return
   assert addr in allowed,hex(addr)
   events.append({'entry':addr,'r0':uc.reg_read(UC_ARM_REG_R0),'r1':uc.reg_read(UC_ARM_REG_R1)})
   boundary(addr,w,r,events)
   uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
  h1=u.hook_add(UC_HOOK_CODE,hook)
  h2=u.hook_add(UC_HOOK_MEM_WRITE,lambda uc,a,addr,size,value,user:writes.append([addr,size,value]) if not 0x1010000<=addr<0x101f000 else None)
  u.reg_write(UC_ARM_REG_R0,receiver);u.reg_write(UC_ARM_REG_R1,0x1009000);u.reg_write(UC_ARM_REG_R2,0)
  u.reg_write(UC_ARM_REG_SP,0x101e000);u.reg_write(UC_ARM_REG_LR,0x101f000)
  u.emu_start(s['st_value'],0x101f004,count=10000);assert pcs[-1]==0x101f000
  u.hook_del(h1);u.hook_del(h2)
  return events,writes,pcs
 for o in ranges:
  name=o['mangled'];s=syms[name]
  if 'access' in name:
   slot=8 if 'Acquired' in name else 12
   for n in (0,1,3):
    u=machine()
    def setup(w,r):
     w(0x100003c,0x1002000);w(0x1000040,n)
     for i in range(n):w(0x1002000+4*i,0x1003000+0x100*i);w(0x1003000+0x100*i,0x1004000+0x100*i);w(0x1004000+0x100*i+slot,0x1008000)
    ev,wr,pc=execute(u,s,setup,{0x1008000},lambda a,w,r,e:None)
    assert [(e['r0'],e['r1']) for e in ev]==[(0x1003000+0x100*i,0x1009000) for i in range(n)]
    fixture.append(f'D {slot} {n}');cases.append(dict(mangled=name,count=n,events=ev,writes=wr,pcs=pc))
  elif 'NetworkClientManagerC' in name:
   u=machine();ev,wr,pc=execute(u,s,lambda w,r:None,{0x52588,0x62c24,0x62abc},lambda a,w,r,e:None)
   assert [e['entry'] for e in ev]==[0x52588,0x62c24,0x62abc]
   assert [e['r0'] for e in ev]==[0x1000000,0x1000038,0x100004c]
   assert struct.unpack('<I',u.mem_read(0x1000040,4))[0]==0 and struct.unpack('<I',u.mem_read(0x1000054,4))[0]==0
   cases.append(dict(mangled=name,events=ev,writes=wr,pcs=pc))
  elif 'NetworkClientManagerD' in name:
   u=machine();allowed={0x62bbc,0x62d24,0x524fc,0xad5c}
   ev,wr,pc=execute(u,s,lambda w,r:None,allowed,lambda a,w,r,e:None)
   expected=[0x62bbc,0x62d24,0x524fc]+([0xad5c] if 'D0' in name else [])
   assert [e['entry'] for e in ev]==expected;cases.append(dict(mangled=name,events=ev,writes=wr,pcs=pc))
  else:
   for pos,count in [(-1,0),(-1,2),(0,1),(0,3),(1,3),(2,3)]:
    u=machine();this=0x1000000;manager=0x1001000;buffer=0x1002000;wifi=0x1007000
    before=[this+0xb0 if i==pos else 0x1003000+0x100*i for i in range(count)]
    def setup(w,r):
     w(this+0xbc,manager);w(manager+0x3c,buffer);w(manager+0x40,count)
     for i,v in enumerate(before):w(buffer+4*i,v)
     # Native singleton pointer literal differs by variant but points to same global.
     from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
     ins=list(Cs(CS_ARCH_ARM,CS_MODE_ARM).disasm(raw[o['file_offset']:o['file_offset']+o['size']],o['address']))
     loads=[i for i in ins if i.mnemonic=='ldr' and i.op_str.startswith('r4, [pc,')]
     i=loads[0];delta=int(i.op_str.split('#')[1].split(']')[0],0);glob=r(i.address+8+delta);w(glob,wifi)
    def bound(a,w,r,e):
     if a==0xc6714:assert e[-1]['r0']==wifi and e[-1]['r1']==this+0xb4
    ev,wr,pc=execute(u,s,setup,{0xc6714,0x11fe8,0x62bbc,0x11b5e0,0xad5c},bound)
    r=lambda a:struct.unpack('<I',u.mem_read(a,4))[0]
    after=before.copy()
    if pos>=0:after.pop(pos)
    assert r(manager+0x40)==len(after);assert [r(buffer+4*i) for i in range(len(after))]==after
    assert [e['entry'] for e in ev]==[0xc6714,0x11fe8,0x62bbc,0x62bbc,0x11b5e0]+([0xad5c] if 'D0' in name else [])
    cases.append(dict(mangled=name,position=pos,count=count,before=before,after=after,events=ev,writes=wr,pcs=pc));fixture.append(f'R {pos} {count}')
 # Contextual construction executes real application inline dedup/register code.
 for variant in ('C1','C2'):
  name=f'_ZN8Presonus7Surface21NetworkSetupComponent{variant}EPKci';s=syms[name];sec=elf.get_section(s['st_shndx']);off=sec['sh_offset']+s['st_value']-sec['sh_addr']
  for existing in (False,True):
   u=machine();base=s['st_value'];this=0x1000000;manager=None
   def setup(w,r):
    nonlocal manager
    # Same instruction-relative literal positions in both C variants.
    guard=r(base+0x44c);manager=r(base+0x450);w(guard,1)
    network_guard=r(base+0x460);w(network_guard,1)
    wifi_global=r(base+0x490);w(wifi_global,0x1007000)
    w(manager+0x3c,0x1002000);w(manager+0x40,int(existing));w(manager+0x44,8)
    if existing:w(0x1002000,this+0xb0)
   def bound(a,w,r,e):
    if a in (0x75dc0,0x11f24c):u.reg_write(UC_ARM_REG_R0,0)
    if a==0xc6984:assert e[-1]['r1']==this+0xb4
   allowed={0x6826c,0x62abc,0x11f54,0x120c50,0xa0a60,0x75dc0,0x11f24c,0x9ff50,0xc6984,0x12228}
   ev,wr,pc=execute(u,s,setup,allowed,bound)
   r=lambda a:struct.unpack('<I',u.mem_read(a,4))[0]
   assert r(manager+0x40)==1 and r(0x1002000)==this+0xb0
   assert [e['entry'] for e in ev][-2:]==[0xc6984,0x12228]
   assert ev[-1]['r1']==0xbf800000
   assert next(e for e in ev if e['entry']==0x11f54)['r1']==0x41700000
   cases.append(dict(contextual_only=True,mangled=name,existing=existing,address=s['st_value'],size=s['st_size'],file_offset=off,range_sha256=digest(raw[off:off+s['st_size']]),events=ev,writes=wr,pcs=pc))
   if not existing:
    # Normal path: destruct the exact receiver registered by this constructor,
    # without fabricating a subscription. Other edge cases above are separate.
    delivered=[]
    observer=r(manager+0x3c);assert r(observer)==this+0xb0
    for method,slot in [('accessAcquired',8),('accessReleased',12)]:
     target=r(r(this+0xb0)+slot)
     ms=syms[f'_ZN8Presonus2UC20NetworkClientManager14{method}ERNS0_11NetworkItemE']
     mev,mwr,mpc=execute(u,ms,lambda w,r:None,{target},lambda a,w,r,e:None,receiver=manager)
     assert len(mev)==1 and mev[0]['r0']==this+0xb0 and mev[0]['r1']==0x1009000
     delivered.append(dict(method=method,slot=slot,events=mev,pcs=mpc))
    ds=syms['_ZN8Presonus7Surface21NetworkSetupComponentD1Ev']
    dev,dwr,dpc=execute(u,ds,lambda w,r:None,{0xc6714,0x11fe8,0x62bbc,0x11b5e0},lambda a,w,r,e:None)
    assert r(manager+0x40)==0
    for method in ('accessAcquired','accessReleased'):
     ms=syms[f'_ZN8Presonus2UC20NetworkClientManager14{method}ERNS0_11NetworkItemE']
     aev,awr,apc=execute(u,ms,lambda w,r:None,set(),lambda a,w,r,e:None,receiver=manager);assert not aev
    cases.append(dict(normal_registration_to_detach=True,constructor=name,receiver=this,manager=manager,observer=this+0xb0,wifi_delegate=this+0xb4,registration=ev,dispatch_before=delivered,destructor_events=dev,destructor_pcs=dpc,destructor_writes=dwr,remaining=0,dispatch_after=0))

 out.mkdir(parents=True,exist_ok=True)
 boundary_names={str(e['entry']):[name for name,sym in syms.items() if sym['st_value']==e['entry']] for case in cases for e in case.get('events',[])}
 (out/'native.json').write_text(json.dumps(dict(elf_sha256=SHA,ranges=ranges,cases=cases,boundary_names=boundary_names,limitations=['Core, Page, network/WiFi and timer calls are explicit named boundaries, not executed recovered Core bodies.','Machine allocations and singleton state are explicit bounded emulator assumptions; native deletes are calls, host deletes are observed separately.','Contextual original component construction is not an implemented/admitted identity.']),indent=2)+'\n')
 (out/'fixture.txt').write_text('\n'.join(fixture)+'\n');print('native ARM cases',len(cases))
# Worker-local acceptance phases. Canonical CTest invokes the compiled replay
# directly, using a sealed fixture; it does not rebuild or discover archives.
def compile_check(out, provider_dir, bindings=None):
 import os, shlex, subprocess
 out.mkdir(parents=True,exist_ok=True);(out/'tmp').mkdir(exist_ok=True)
 env={**os.environ,'TMPDIR':str((out/'tmp').resolve()),'TMP':str((out/'tmp').resolve()),'TEMP':str((out/'tmp').resolve())}
 owned=set();contexts=[]
 for p in sorted(PACKETS.glob('*/CONTEXT.json')):
  d=json.loads(p.read_text());contexts.append(d);owned.update(d['write_files'])
 canonical=pathlib.Path('/home/rs/projects/opencs/ai-line-analysis')
 commands=[];closure={};mismatches=[]
 def run(cmd,log):
  p=subprocess.run(cmd,capture_output=True,text=True,env=env)
  (out/log).write_text(p.stdout+p.stderr)
  commands.append(dict(argv=cmd,cwd=str(ROOT),returncode=p.returncode))
  return p
 for src,name in [('uc-library/tests/network_lifecycle10_replay.cpp','replay'),('uc-library/src/Presonus/UC/NetworkClientManager.cpp','manager'),('uc-library/src/Presonus/Surface/NetworkSetupComponent.cpp','component')]:
  cmd=['c++','-std=c++17','-Wno-multichar','-fno-rtti','-UNDEBUG','-Iuc-library/include','-Ithird_party/ccl-framework','-MD','-MF',str(out/(name+'.d')),'-c',src,'-o',str(out/(name+'.o'))]
  if name!='replay':cmd+=['-finstrument-functions']
  p=run(cmd,name+'-compile.log');assert p.returncode==0,p.stderr
  for value in shlex.split((out/(name+'.d')).read_text().replace('\\\n',' '))[1:]:
   path=pathlib.Path(value);assert path.is_file(),value;h=digest(path.read_bytes());closure[str(path.resolve())]=h
   if value not in owned and (value.startswith('uc-library/') or value.startswith('third_party/')) and h!=digest((canonical/value).read_bytes()):mismatches.append(value)
 (out/'DEPENDENCY-CLOSURE.json').write_text(json.dumps(closure,indent=2)+'\n')
 (out/'MISMATCH.json').write_text(json.dumps(sorted(set(mismatches)),indent=2)+'\n');assert not mismatches,mismatches
 # Negative compile uses separate scratch outputs; cannot invalidate the good object.
 cmd=commands[0]['argv'].copy();cmd[cmd.index('-o')+1]=str(out/'ndebug.o');cmd[cmd.index('-MF')+1]=str(out/'ndebug.d');cmd+=['-DNDEBUG']
 p=run(cmd,'NDEBUG-REJECT.log');assert p.returncode!=0 and 'requires assertions' in p.stderr
 providers=[provider_dir/'libpresonus_uc.a']+[provider_dir/'upstream-core/sdk/lib'/n for n in ('libcorelib.a','libpresonus_core_allocator.a','libpresonus_png.a','libpresonus_zlib.a')]
 providers += [pathlib.Path('/usr/lib/x86_64-linux-gnu/libssl.so'),pathlib.Path('/usr/lib/x86_64-linux-gnu/libcrypto.so'),canonical/'temp/core-upstream/external-dev/usr/lib/x86_64-linux-gnu/libdns_sd.so',provider_dir/'private-glibc29-provider/libpresonus_private_glibc29.a',pathlib.Path('/usr/lib/x86_64-linux-gnu/libcurl.so.4.8.0')]
 for p in providers:assert p.is_file(),str(p)
 if bindings:
  prior=json.loads(bindings.read_text())['inputs']
  for p in providers:assert prior[str(p)]==digest(p.read_bytes()),'changed provider '+str(p)
 wraps=['_ZdlPv','_ZdlPvm','_ZdaPv','_ZN4Core8Portable9ComponentD2Ev','_ZN8Presonus2UC15NetworkListenerD2Ev','_ZN8Presonus11WIFIManager11addDelegateEPNS_19WIFIManagerDelegateE','_ZN8Presonus11WIFIManager14removeDelegateEPNS_19WIFIManagerDelegateE']
 objects=[out/(n+'.o') for n in ('replay','manager','component')]
 cmd=['c++']+list(map(str,objects))+['-Wl,-Map='+str(out/'replay.map')]+['-Wl,--wrap='+s for s in wraps]+['-Wl,--start-group']+list(map(str,providers))+['-ldl','-lm','-Wl,--end-group','-o',str(out/'replay')]
 inputs={str(p):digest(p.read_bytes()) for p in objects+providers}
 p=run(cmd,'link.log');assert p.returncode==0,p.stderr
 assert all(digest(pathlib.Path(k).read_bytes())==v for k,v in inputs.items())
 receipt=dict(commands=commands,inputs=inputs,executable_sha256=digest((out/'replay').read_bytes()),map_sha256=digest((out/'replay.map').read_bytes()),closure_count=len(closure),mismatches=[],negative_ndebug_rejected=True)
 (out/'COMPILE-LINK.json').write_text(json.dumps(receipt,indent=2)+'\n');print('compile/link pass; closure',len(closure))

def symbols_check(out):
 import subprocess
 def run(cmd,name):
  p=subprocess.run(cmd,capture_output=True,text=True);(out/name).write_text(p.stdout+p.stderr);assert p.returncode==0;return p.stdout
 text=run(['nm','-g','--defined-only',str(out/'manager.o'),str(out/'component.o')],'defined-symbols.log')
 defined={line.split()[-1]:line.split()[0] for line in text.splitlines() if len(line.split())==3}
 originals=[x['original'] for p in sorted(PACKETS.glob('*/CONTEXT.json')) for x in json.loads(p.read_text())['originals']]
 for o in originals:assert o['mangled'] in defined,o['mangled']
 reloc=run(['objdump','-dr',str(out/'replay.o')],'replay-relocations.log')
 for o in originals:
  if 'ManagerC2' not in o['mangled']:assert o['mangled'] in reloc,o['mangled']
 assert defined['_ZN8Presonus2UC20NetworkClientManagerC1Ev']==defined['_ZN8Presonus2UC20NetworkClientManagerC2Ev']
 assert defined['_ZN8Presonus2UC20NetworkClientManagerD1Ev']==defined['_ZN8Presonus2UC20NetworkClientManagerD2Ev']
 assert defined['_ZN8Presonus7Surface21NetworkSetupComponentD1Ev']==defined['_ZN8Presonus7Surface21NetworkSetupComponentD2Ev']
 # Inspect actual registration/dispatch call edges as well as definitions.
 body=run(['objdump','-dr',str(out/'component.o'),str(out/'manager.o')],'production-relocations.log')
 for name in ['subscribe','unsubscribe','addDelegate','removeDelegate','beginAction','onNetworkItemAcquired','onNetworkItemReleased','__cyg_profile_func_enter']:
  assert name in body,name
 receipt=dict(exact_originals=[dict(mangled=o['mangled'],object_address=defined[o['mangled']]) for o in originals],source_alias_attribution='Host C1/C2 and D1/D2 aliases are explicit compiled facts; native original ranges were independently checked and are distinct.',entry_relocations_checked=True)
 (out/'SYMBOLS.json').write_text(json.dumps(receipt,indent=2)+'\n');print('exact defined symbols and executed entries',len(originals))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--phase',choices=['native','compile','symbols'],default='native');p.add_argument('--bindings');p.add_argument('--provider-dir',default='/home/rs/projects/opencs/ai-line-analysis/temp/core-upstream/root-integration-01');a=p.parse_args()
 out=pathlib.Path(a.out)
 if a.phase=='native':native(out)
 elif a.phase=='compile':compile_check(out,pathlib.Path(a.provider_dir),pathlib.Path(a.bindings) if a.bindings else None)
 else:symbols_check(out)
