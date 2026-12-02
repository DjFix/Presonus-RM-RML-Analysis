import json,pathlib,hashlib,struct,subprocess,sys,argparse,uuid
from elftools.elf.elffile import ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE,UC_HOOK_MEM_WRITE,__version__
from unicorn.arm_const import *
ROOT=pathlib.Path.cwd(); BASE=pathlib.Path(__file__).parent; PACKET=pathlib.Path('evidence/recovery/2026-12-03/compiled-next-queue03/packets/key_input_provider')
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def native():
 out=[]
 for t in json.loads((PACKET/'TASK.json').read_text())['targets']:
  role=t['role']; elf=pathlib.Path('rootfs/CS18_v13840/home/root/surface' if role=='client' else 'rootfs/RML16AI_Rack_13731/home/root/mixer');assert sha(elf)==t['elf']
  with elf.open('rb') as f:
   e=ELFFile(f);rows=[s for s in e.get_section_by_name('.symtab').iter_symbols() if s.name==t['mangled']];assert len(rows)==1;s=rows[0];sec=e.get_section(s['st_shndx']);assert sec.name==t['section'] and s['st_value']==t['address'] and s['st_size']==t['size'];offset=sec['sh_offset']+t['address']-sec['sh_addr'];assert offset==t['file_offset'];f.seek(offset);code=f.read(t['size']);assert hashlib.sha256(code).hexdigest()==t['sha256']
  glob=0x250ed0 if role=='client' else 0x49512c; deleter=0xad5c if role=='client' else 0xac10
  for current in [0,1,2]:
   u=Uc(UC_ARCH_ARM,UC_MODE_ARM);obj=0x800000;other=obj+0x100;stack=0x900000;stop=0xa00000
   for a in sorted(set([t['address']&~4095,glob&~4095,deleter&~4095,obj,stack,stop])):u.mem_map(a,4096)
   u.mem_write(t['address'],code)
   def w(a,v):u.mem_write(a,struct.pack('<I',v))
   def r(a):return struct.unpack('<I',u.mem_read(a,4))[0]
   w(glob,[0,obj,other][current]);w(obj,0xdeadbeef);w(obj+4,0xcafebabe)
   calls=[];writes=[]
   def hook(uc,a,z,data):
    if a==deleter:
     assert uc.reg_read(UC_ARM_REG_R0)==obj;calls.append({'symbol':'_ZdlPv@@GLIBCXX_3.4','pointer':obj,'global_at_call':r(glob)});uc.mem_unmap(obj,4096);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    else:assert t['address']<=a<t['address']+t['size'],hex(a)
   def write(uc,access,a,z,v,data):
    assert stack<=a<stack+4096 or a in [obj,glob],hex(a)
    if a in [obj,glob]:writes.append([a,z,v])
   u.hook_add(UC_HOOK_CODE,hook);u.hook_add(UC_HOOK_MEM_WRITE,write);u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_SP,stack+0x800);u.reg_write(UC_ARM_REG_LR,stop);u.emu_start(t['address'],stop,count=100);assert u.reg_read(UC_ARM_REG_PC)==stop
   assert r(glob)==(other if current==2 else 0);assert len(calls)==int('D0Ev' in t['mangled'])
   if not calls:assert r(obj+4)==0xcafebabe
   out.append({'identity':t,'current':current,'writes':writes,'allocator_boundary':calls,'scope':'Original app instructions; delete boundary unmaps modeled arena, never original allocator body or host free'})
 return {'unicorn':__version__,'cases':out}
def run(argv):
 p=subprocess.run(argv,text=True,capture_output=True);assert p.returncode==0,(argv,p.stdout,p.stderr);return {'argv':argv,'stdout':p.stdout,'stderr':p.stderr,'returncode':p.returncode}
parser=argparse.ArgumentParser()
parser.add_argument('mode',choices=['compile','symbols','replay'])
parser.add_argument('--out',required=True)
parser.add_argument('--fixture',required=True)
parser.add_argument('--exe')
args=parser.parse_args()
OUT=pathlib.Path(args.out)
assert OUT.resolve().is_relative_to((ROOT/'temp/test-work').resolve()), 'Output must be inside project temp/test-work'
OUT=OUT/uuid.uuid4().hex
OUT.mkdir(parents=True,exist_ok=False)
print('Output:',OUT)
fixture=pathlib.Path(args.fixture)
assert fixture.is_file(), 'Fixture is required and read-only'
fixture_before=sha(fixture)
archive=pathlib.Path('temp/core-upstream/root-integration-01/libpresonus_uc.a')
exe=pathlib.Path(args.exe) if args.exe else BASE/'lifecycle'
src=BASE/'lifecycle.cpp'
if args.mode=='compile':
 assert BASE.resolve().is_relative_to((ROOT/'evidence/recovery').resolve()), 'Local compile output restricted to owned evidence'
 before=sha(archive)
 obj=BASE/'lifecycle.o'
 logs=[run(['/usr/bin/c++','-std=c++17','-O0','-Iuc-library/include','-Ithird_party/ccl-framework','-c',str(src),'-o',str(obj)]),run(['/usr/bin/c++',str(obj),str(archive),'-Wl,--wrap=_ZdlPv','-Wl,--wrap=_ZdlPvm','-Wl,-Map='+str(BASE/'link.map'),'-o',str(exe)])]
 assert sha(archive)==before
 (OUT/'compile.json').write_text(json.dumps({'commands':logs,'archive_sha256_before_after':before},indent=2)+'\n')
elif args.mode=='symbols':
 targets={t['mangled'] for t in json.loads((PACKET/'TASK.json').read_text())['targets']}
 log=run(['/usr/bin/nm','--defined-only',str(exe)])
 names={line.split()[-1] for line in log['stdout'].splitlines() if line.split()}
 assert targets<=names
 provenance={'linked':log,'limits':'Exact full names establish emission only, not archived body provenance. Header-generated destructors in test TU are source-provider instantiations; no archive-body equivalence claimed.'}
 obj=BASE/'lifecycle.o'
 if obj.exists():
  emitted=run(['/usr/bin/nm','--defined-only',str(obj)])
  objnames={line.split()[-1] for line in emitted['stdout'].splitlines() if line.split()}
  provenance['test_translation_unit']=emitted
  provenance['target_origins']={n:{'test_TU_emits':n in objnames,'linked_present':n in names} for n in sorted(targets)}
 provenance['archive']=run(['/usr/bin/nm','-A','--defined-only',str(archive)])
 provenance['archive_target_rows']=[l for l in provenance['archive']['stdout'].splitlines() if l.split() and l.split()[-1] in targets]
 del provenance['archive']
 (OUT/'symbols.json').write_text(json.dumps(provenance,indent=2)+'\n')
elif args.mode=='replay':
 n=native();assert json.loads(fixture.read_text())==n
 host=run([str(exe)]);assert len(host['stdout'].splitlines())==9
 (OUT/'proof.json').write_text(json.dumps({'native':n,'host':host,'host_executable_sha256':sha(exe),'archive_sha256':sha(archive),'fixture_sha256':fixture_before,'limits':['Host direct ABI entry invocation on Probe base subobject; source-only default constructor, no original constructor credit','Native delete boundary unmaps modeled arena; host linker wrappers forward to real unsized/sized operator delete and record only after return','Host destructor definitions may originate from test TU header instantiation; exact linked name is not archive body provenance','No ARM layout, native allocator internals, hardware or readiness claims']},indent=2)+'\n');print('PASS 12 native cases / 9 host cases')
assert sha(fixture)==fixture_before
