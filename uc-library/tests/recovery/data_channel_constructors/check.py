import hashlib,json,pathlib,subprocess,sys,os,argparse
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_MEM_WRITE,UC_HOOK_CODE
from unicorn.arm_const import *
parser=argparse.ArgumentParser()
parser.add_argument('mode',choices=['native','compile','symbols','replay'])
parser.add_argument('--packet',required=True,type=pathlib.Path)
parser.add_argument('--fixture',required=True,type=pathlib.Path)
parser.add_argument('--runtime',required=True,type=pathlib.Path)
parser.add_argument('--source',required=True,type=pathlib.Path)
parser.add_argument('--executable',type=pathlib.Path)
a=parser.parse_args();packet=a.packet;p=a.runtime
assert str(p).startswith('temp/test-work/')
p.mkdir(parents=True,exist_ok=True)
for key in ['TMPDIR','TMP','TEMP']:os.environ[key]=str(p.resolve())
build=pathlib.Path('temp/core-upstream/root-integration-01')
sdk=build/'upstream-core/sdk'
def digest(x):return hashlib.sha256(pathlib.Path(x).read_bytes()).hexdigest()
def native():
 result=[]
 elf=pathlib.Path('rootfs/RML16AI_Rack_13731/home/root/mixer')
 for t in json.loads((packet/'TASK.json').read_text())['targets']:
  assert digest(elf)==t['elf']
  body=elf.read_bytes()[t['file_offset']:t['file_offset']+t['size']]
  assert hashlib.sha256(body).hexdigest()==t['sha256']
  for q1,q2 in [(0x210000,0x220000),(0x220000,0x210000),(0x210000,0x210000)]:
   for fill in [0xa5,0x5a]:
    u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0x100000,0x200000)
    u.mem_write(t['address'],body);u.mem_write(0x200000,bytes([fill])*64)
    u.reg_write(UC_ARM_REG_R0,0x200010);u.reg_write(UC_ARM_REG_R1,q1);u.reg_write(UC_ARM_REG_R2,q2);u.reg_write(UC_ARM_REG_SP,0x2ff000);u.reg_write(UC_ARM_REG_LR,0x110000)
    writes=[];pcs=[]
    u.hook_add(UC_HOOK_MEM_WRITE,lambda u,a,addr,size,value,data:writes.append([addr,size,value]))
    u.hook_add(UC_HOOK_CODE,lambda u,addr,size,data:pcs.append(addr))
    u.emu_start(t['address'],0x110000,count=32)
    expected=bytearray([fill]*64)
    for off,val in [(16,0x3685c8),(20,q1),(24,q2)]:expected[off:off+4]=val.to_bytes(4,'little')
    assert bytes(u.mem_read(0x200000,64))==expected
    assert pcs==list(range(t['address'],t['address']+32,4))
    object_writes=[w for w in writes if 0x200000<=w[0]<0x200040]
    assert object_writes==[[0x200018,4,q2],[0x200010,4,0x3685c8],[0x200014,4,q1]]
    assert all(0x2feff0<=w[0]<0x2ff000 or w in object_writes for w in writes)
    result.append(dict(mangled=t['mangled'],address=t['address'],incoming=q1,outgoing=q2,fill=fill,writes=writes,pcs=pcs))
 return result
providers=[sdk/'lib'/x for x in ['libcorelib.a','libpresonus_core_allocator.a','libpresonus_png.a','libpresonus_zlib.a']]+[build/'private-glibc29-provider/libpresonus_private_glibc29.a']
archive=build/'libpresonus_rm_components.a'
exe=a.executable or p/'replay'
compile_argv=['/usr/bin/c++','-std=gnu++20','-O2','-pthread','-Ulinux','-Iuc-library/include','-isystem',str(sdk/'include/presonus-core-5'),'-MD','-MF',str(p/'compile.d'),str(a.source),str(archive),*map(str,providers),'-ldl','-lm','-o',str(exe)]
mode=a.mode
if mode=='native':assert native()==json.loads(a.fixture.read_text())
elif mode=='compile':
 barrier=json.loads(pathlib.Path('evidence/recovery/2026-12-03/ftm-server-integration08/BUILD-COMPLETE.json').read_text());assert digest(archive)==barrier['archives'][str(archive)]
 before={str(x):digest(x) for x in [archive,*providers]};subprocess.run(compile_argv,check=True);assert before=={x:digest(x) for x in before};deps=(p/'compile.d').read_text().replace('\\\n',' ').split(':',1)[1].split()
 closure=[]
 for name in deps:
  x=pathlib.Path(name); item={'path':name,'sha256':digest(x)}
  if '/include/presonus-core-5/' in name:
   rel=name.split('/include/presonus-core-5/',1)[1];up=pathlib.Path('third_party/ccl-framework')/rel
   assert up.is_file() and digest(up)==digest(x),(name,str(up))
   item['pinned_repository_source']=str(up);item['pinned_commit']='e8cbdea4a4a20e15111f5a690798a259c0374b31'
  closure.append(item)
 (p/'compile.json').write_text(json.dumps({'argv':compile_argv,'bindings_before_after':before,'dependency_closure':closure},indent=2))
elif mode=='symbols':
 out=subprocess.check_output(['nm','--defined-only',str(exe)],text=True)
 for t in json.loads((packet/'TASK.json').read_text())['targets']:assert any(l.split()[-1]==t['mangled'] for l in out.splitlines())
 lines=[l for l in out.splitlines() if any(t['mangled']==l.split()[-1] for t in json.loads((packet/'TASK.json').read_text())['targets'])]
 assert len(lines)==2 and len({l.split()[0] for l in lines})==1
 dis=subprocess.check_output(['objdump','-drC',str(exe)],text=True)
 (p/'disassembly.txt').write_text(dis)
 (p/'symbols.json').write_text(json.dumps({'exact_symbols':lines,'disassembly':str(p/'disassembly.txt'),'note':'Inspect main/lambda complete and inherited-derived constructor calls to the shared address.'},indent=2))
 print('\n'.join(lines))
elif mode=='replay':
 assert native()==json.loads(a.fixture.read_text());subprocess.run([str(exe)],check=True);print('12 separate native constructor cases; 2 portable complete/derived queue direction/lifetime cases passed')
