import argparse, pathlib, json, hashlib, subprocess, re
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC
p=argparse.ArgumentParser()
for key in ('repository','exe','fixtures','dependencies','out'): p.add_argument('--'+key,required=True)
a=p.parse_args();ROOT=pathlib.Path(a.repository).resolve();O=pathlib.Path(a.out).resolve()
assert O.is_relative_to(ROOT/'temp'), 'Outputs must use project temp'
O.mkdir(parents=True,exist_ok=True)
def sha(f): return hashlib.sha256(pathlib.Path(f).read_bytes()).hexdigest()
fixture=json.loads(pathlib.Path(a.fixtures).read_text())
for item in json.loads(pathlib.Path(a.dependencies).read_text()):
 assert sha(ROOT/item['path'])==item['sha256']
 if 'pinned_source' in item: assert sha(ROOT/item['pinned_source'])==item['pinned_sha256']
T={'targets': [x['original'] for x in fixture['executions'][::2]]}
fixtures=[]
for t in T['targets']:
 for populated in (False,True):
  u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0x10000,0x400000);obj=0x200000;stack=0x300000;stop=0x3f0000
  body=(ROOT/t['binary']).read_bytes();assert sha(ROOT/t['binary'])==t['sha256'];u.mem_write(t['address'],body)
  cleanup=0x39410 if t['role']=='client' else 0xb4590
  delete=0xad5c if t['role']=='client' else 0xac10
  # Imported delete target lies below mapped text region.
  u.mem_map(0xa000,0x1000)
  events=[];writes=[]
  def hook(uc,addr,size,data):
   if addr==stop:uc.emu_stop();return
   if addr==cleanup:
    assert uc.reg_read(UC_ARM_REG_R0)==obj+0x110
    events.append(['vector_cleanup',obj+0x110,populated]);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
   elif addr==delete:
    assert uc.reg_read(UC_ARM_REG_R0)==obj;events.append(['object_delete',obj]);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
  u.hook_add(UC_HOOK_CODE,hook)
  u.hook_add(UC_HOOK_MEM_WRITE,lambda uc,a,addr,size,value,data:writes.append([addr,size,value]))
  u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,stop)
  u.emu_start(t['address'],stop,count=100)
  assert u.reg_read(UC_ARM_REG_PC)==stop
  expected=['vector_cleanup']+(['object_delete'] if 'D0' in t['mangled'] else [])
  assert [e[0] for e in events]==expected
  vptr=0x192f28 if t['role']=='client' else 0x365a28
  assert [obj,4,vptr] in writes
  fixtures.append({'original':t,'populated_boundary_model':populated,'events':events,'writes':writes,'pc':u.reg_read(UC_ARM_REG_PC)})

assert fixtures==fixture['executions'], 'Native observation differs from accepted receipt'
symbols=subprocess.check_output(['nm','--defined-only',a.exe],text=True)
entries={f[2]:(int(f[0],16),f[1]) for line in symbols.splitlines() if len(f:=line.split())==3}
for name in ('_ZN8Presonus2UC11LocalServerD0Ev','_ZN8Presonus2UC11LocalServerD1Ev'):
 assert name in entries and entries[name][1] in ('T','W','t')
host=subprocess.check_output([a.exe],text=True);lines=host.strip().splitlines();assert len(lines)==8
for line,(deleting,owning,populated) in zip(lines,[(d,o,n) for d in (0,1) for o in (0,1) for n in (0,1)]):
 m=re.fullmatch(r'(\d) (\d) (\d) storage=(\d+) state=(\d+) object=(\d+) entry=(0x[0-9a-f]+)',line);assert m,line
 d,o,n,storage,state,obj=[int(v) for v in m.groups()[:6]]
 assert (d,o,n)==(deleting,owning,populated)
 assert bool(storage)==bool(n) and bool(state)==bool(o) and bool(obj)==bool(d)
 if n and d: assert storage<obj
 if o and d: assert state<obj
 assert int(m[7],16)==entries['_ZN8Presonus2UC11LocalServerD%dEv'% (0 if d else 1)][0]
(O/'receipt.json').write_text(json.dumps({'native_cases':len(fixtures),'host_cases':8,'host_trace':host,'fixtures_sha256':sha(a.fixtures),'dependencies_sha256':sha(a.dependencies),'executable_sha256':sha(a.exe),'producer_sha256':sha(__file__)},indent=2)+'\n')
print('PASS: 8 exact-range native executions, 8 exact-entry host cases')
