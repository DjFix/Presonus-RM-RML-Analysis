"""Assigned original ARM callback oracle. Core/app imports are explicit trace stubs.
No device operations. Object layouts below describe guest fixtures only.
"""
import argparse, hashlib, json, struct
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
SHA='9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
NAME='_ZN8Presonus23StormMuteGroupComponent12paramChangedEPN4Core8Portable9ParameterEi'
from functools import lru_cache
@lru_cache(maxsize=1)
def load(elf):
 raw=elf.read_bytes();assert hashlib.sha256(raw).hexdigest()==SHA
 with elf.open('rb') as f:
  e=ELFFile(f)
  sym=next(s for s in e.get_section_by_name('.symtab').iter_symbols() if s.name==NAME)
  sec=e.get_section(sym['st_shndx']);off=sec['sh_offset']+sym['st_value']-sec['sh_addr']
  assert (sym['st_value'],sym['st_size'],off)==(487372,1008,454604)
  assert hashlib.sha256(raw[off:off+1008]).hexdigest()=='9010eb843c29d942bbd747291ce84b90508737e3a5400660c36e6ad5b4f77adb'
  segs=[(x['p_vaddr'],x.data()) for x in e.iter_segments() if x['p_type']=='PT_LOAD']
 return raw,(487372,1008,off),segs
def native(elf,own,msg,tag,value,elapsed=False,executing=False,delegate=False,text=False):
 raw,ranges,segs=load(elf)
 u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x900000)
 for address,data in segs:u.mem_write(address,data)
 obj=0x800000;p=obj+0x1000;vt=obj+0x2000;info=obj+0x3000;arr=obj+0x4000;timers=obj+0x5000;stop=obj+0xf000
 def w(a,v):u.mem_write(a,struct.pack('<I',v&0xffffffff))
 w(p,vt);w(p+0x100,vt);w(p+12,info);w(info+4,tag);w(obj+0x90,8);w(obj+0x8c,arr);w(obj+0xa4,9)
 for i in range(8):w(arr+4*i,timers+i*32)
 calls={0x11c1d4:'controller',0x11c2e4:'remove',0x76edc:'foreign',0xf6c18:'base',0x8c870:'begin',0x8c6c0:'executing',0x8c7f8:'end',0x8c758:'elapsed',0x8c640:'reset',0x753fc:'default',0x157940:'gt',0x1578e0:'eq',0x757b4:'recall',0x758d8:'setall',0x775f0:'empty',0x75560:'refresh',0x4c1bc:'add',0x75d1c:'allchange',0x119c4c:'lookup',stop+4:'value',stop+8:'set',stop+12:'string',stop+16:'from',stop+20:'allDirty',stop+24:'groupDirty'}
 for slot,target in [(0x44,stop+4),(0x58,stop+8),(0x70,stop+12),(0x74,stop+16)]:w(vt+slot,target)
 if delegate:
  w(obj+0xe0,info+0x100);w(info+0x100,info+0x200);w(info+0x200,stop+20);w(info+0x204,stop+24)
 events=[]
 def hook(uc,pc,size,data):
  if pc==stop:u.emu_stop();return
  if 487372<=pc<488380:return
  name=calls.get(pc);assert name,hex(pc)
  a,b,c=[u.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
  result=0
  if name=='controller':result=obj+4 if own else 0
  elif name=='value':result=struct.unpack('<I',struct.pack('<f',value))[0]
  elif name in ('gt','eq'):
   x,y=[struct.unpack('<f',struct.pack('<I',z))[0] for z in (a,b)];result=int(x>y if name=='gt' else x==y)
  elif name in ('executing','elapsed'):result=int(executing if name=='executing' else elapsed);events.append([name])
  elif name=='begin':events.append([name,'action' if a==obj+0xe8 else 'release' if a==obj+0x108 else (a-timers)//32])
  elif name=='recall':events.append([name,b,c])
  elif name in ('setall','allchange'):events.append([name,b])
  elif name=='lookup':events.append([name,b]);result=p+0x100
  elif name=='set':events.append([name,b,c])
  elif name=='string':u.mem_write(b,b'x\0' if text else b'\0');events.append([name])
  elif name=='default':events.append([name,c]);u.mem_write(a,b'Mute Group\0')
  elif name=='from':events.append([name,c])
  elif name=='allDirty':events.append([name,c])
  elif name=='groupDirty':events.append([name,c,u.reg_read(UC_ARM_REG_R3)])
  elif name not in ('controller','value','gt','eq'):events.append([name])
  u.reg_write(UC_ARM_REG_R0,result);u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
 u.hook_add(UC_HOOK_CODE,hook);u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_R1,p);u.reg_write(UC_ARM_REG_R2,msg);u.reg_write(UC_ARM_REG_SP,obj+0xe000);u.reg_write(UC_ARM_REG_LR,stop)
 u.emu_start(487372,stop,count=500);assert u.reg_read(UC_ARM_REG_PC)==stop
 return events
def check(mode, executable=None, fixtures=None):
 import os,subprocess,sys
 root=Path(__file__).resolve().parents[2]
 work=root/'temp/recovery-work/remaining17_storm02'
 work.mkdir(parents=True,exist_ok=True)
 env={**os.environ,**{k:str(work) for k in ('TMPDIR','TMP','TEMP')}}
 def run(argv):
  print(json.dumps(argv),flush=True)
  r=subprocess.run(argv,cwd=root,env=env,capture_output=True,text=True)
  print(r.stdout+r.stderr,end='');r.check_returncode();return r.stdout
 paths=['uc-library/include/presonus/StormMuteGroupComponent.hpp','uc-library/src/Presonus/StormMuteGroupComponent.cpp','uc-library/tests/remaining17_storm02_replay.cpp']
 if mode=='format':run(['uc-library/.venv/bin/clang-format','--style=file','--fallback-style=LLVM','--dry-run','--Werror',*paths])
 elif mode=='compile':
  for source,name in [(paths[1],'storm'),(paths[2],'replay')]:
   run(['/usr/bin/c++','-std=c++20','-fno-rtti','-Wno-multichar','-Ulinux','-Iuc-library/include','-Ithird_party/ccl-framework','-MD','-MF',str(work/(name+'.d')),'-c',source,'-o',str(work/(name+'.o'))])
  inputs=json.loads((work/'link-inputs.json').read_text())
  for item in inputs:assert hashlib.sha256(Path(item['path']).read_bytes()).hexdigest()==item['sha256']
  run(json.loads((work/'link-argv.json').read_text()))
 elif mode=='symbols':
  names={line.split()[-1] for line in run(['/usr/bin/nm','--defined-only',str(work/'replay')]).splitlines() if line.split()}
  assert NAME in names
  reloc=run(['/usr/bin/objdump','-dr',str(work/'replay.o')]);assert NAME in reloc
 elif mode=='replay':
  output=run([executable or str(work/'replay')])
  fixture=json.loads(Path(fixtures or work/'native04.json').read_text())
  for tag in (2,9):
   case=next(c for c in fixture['cases'] if c['args']==[True,2,tag,1.,True,True,True,True])
   expected=[]
   for event in case['events']:
    if event[0] in ('groupDirty','recall'):expected.append(event[0]+':'+str(event[1]))
    elif event[0]=='base':expected.append('base')
   assert 'BOUNDARY '+str(tag)+' '+' '.join(expected) in output
  print('Native/provider dirty->recall->base differential order passed at tags2/9')
 elif mode=='native':
  elf=Path('/home/rs/projects/opencs/ai-line-analysis/rootfs/RML16AI_Rack_13731/home/root/mixer')
  prior=json.loads(Path(fixtures or work/'native04.json').read_text())
  for case in prior['cases']:assert native(elf,*case['args'])==case['events']
  print(len(prior['cases']),'native oracle replays match sealed observations')
if __name__=='__main__':
 import sys
 if len(sys.argv)>=3 and sys.argv[1]=='--check':
  ap=argparse.ArgumentParser();ap.add_argument('--check',required=True);ap.add_argument('--executable');ap.add_argument('--fixtures');opts=ap.parse_args();check(opts.check,opts.executable,opts.fixtures);raise SystemExit
 ap=argparse.ArgumentParser();ap.add_argument('--elf',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
 cases=[]
 for own in (False,True):
  for msg in range(6):
   for tag in (-1,0,1,2,9,10,17,18,0x7fffffff):
    for value in (-1.,0.,1.):
     for mode in (False,True):
      args=[own,msg,tag,value,mode,mode,mode,mode];cases.append({'args':args,'events':native(a.elf,*args)})
 a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps({'elf_sha256':SHA,'mangled':NAME,'cases':cases},indent=2)+'\n');print(len(cases),'original ARM callback executions')
