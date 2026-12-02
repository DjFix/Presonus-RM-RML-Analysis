import hashlib,json,subprocess,sys,struct,io
from pathlib import Path
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE,UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0 as R0,UC_ARM_REG_SP as SP,UC_ARM_REG_LR as LR,UC_ARM_REG_PC as PC
from elftools.elf.elffile import ELFFile
P=Path(sys.argv[sys.argv.index('--work-dir')+1]) if '--work-dir' in sys.argv else Path(__file__).parent
P.mkdir(parents=True,exist_ok=True)
B=Path('evidence/recovery/2026-12-03/compiled-next-queue03')
SDK=Path('temp/core-upstream/root-integration-01/upstream-core/sdk')
LIBS=[Path('temp/core-upstream/root-integration-01/libpresonus_uc.a')]+[SDK/'lib'/x for x in ('libcorelib.a','libpresonus_core_allocator.a','libpresonus_zlib.a')]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(a):
 print(json.dumps(list(map(str,a))),flush=True)
 return subprocess.check_output(list(map(str,a)),text=True)
def compile():
 before={str(p):sha(p) for p in LIBS}
 assert run(['git','-C','third_party/ccl-framework','rev-parse','HEAD']).strip()=='e8cbdea4a4a20e15111f5a690798a259c0374b31'
 a=['/usr/bin/c++','-std=c++20','-fno-rtti','-Wno-multichar','-fno-lto','-ffunction-sections','-fdata-sections','-Iuc-library/include','-Ithird_party/ccl-framework','-Ulinux',P/'Replay.cpp',*LIBS,'-Wl,--wrap=_ZdlPv','-Wl,--gc-sections','-Wl,-Map,'+str(P/'replay.map'),'-pthread','-ldl','-lm','-o',P/'replay']
 run(a)
 assert before=={str(p):sha(p) for p in LIBS}
 (P/'compile.json').write_text(json.dumps({'argv':list(map(str,a)),'archives':before},indent=2)+'\n')
def symbols():
 text=run(['nm','--defined-only',P/'replay']); rows=[]
 for cls,vs in [('ClientComponent',['D0','D1','D2']),('ServerComponent',['D0','D1'])]:
  for v in vs:
   name='_ZN8Presonus2UC15'+cls+v+'Ev'
   row=[r for r in text.splitlines() if r.split()[-1]==name]
   assert len(row)==1;rows+=row
 print('\n'.join(rows));(P/'symbols.json').write_text(json.dumps(rows,indent=2)+'\n')
def native():
 results=[]
 for group in ('uc_client_component','uc_server_component'):
  review=json.loads((B/'reviews'/group/'REVIEW.json').read_text())
  for record in review.get('records', [{'original': x} for x in review.get('originals', [])]):
   o=record['original']; code=Path(o['binary']).read_bytes();assert sha(o['binary'])==o['sha256']
   image=Path('rootfs/CS18_v13840/home/root/surface' if o['role']=='client' else 'rootfs/RML16AI_Rack_13731/home/root/mixer')
   raw=image.read_bytes();assert hashlib.sha256(raw).hexdigest()==o['elf']
   elf=ELFFile(io.BytesIO(raw));sec=elf.get_section_by_name(o['section'])
   off=sec['sh_offset']+o['address']-sec['sh_addr'];assert off==o['file_offset'] and raw[off:off+o['size']]==code
   calls=record.get('resolved_calls',[])
   if not calls:
    add=json.loads(next((B/'reviews'/group).glob('ADDENDUM*.json')).read_text())
    row=next(x for x in add['resolved_identities'] if x['elf']==o['elf'] and x['mangled']==o['mangled'])
    calls=row['external_direct_branch_identities']
   boundaries={c['target_address']:next(r['mangled'] for r in c['exact_symbol_rows'] if r['kind']=='STT_FUNC') for c in calls}
   u=Uc(UC_ARCH_ARM,UC_MODE_ARM);mapped=set()
   def put(a,data):
    for page in range(a&-4096,(a+len(data)+4095)&-4096,4096):
     if page not in mapped:u.mem_map(page,4096);mapped.add(page)
    u.mem_write(a,data)
   obj=0x1000000;stack=0x1100000;stop=0x1200000
   put(o['address'],code);put(obj,bytes([165])*4096);put(stack,bytes(4096));put(stop,bytes(4))
   for a in boundaries:put(a,bytes.fromhex('1eff2fe1'))
   trace=[];writes=[]
   def hook(uc,pc,size,_):
    if pc==stop:uc.emu_stop();return
    if pc in boundaries:
     assert uc.reg_read(R0)==obj
     trace.append({'address':pc,'symbol':boundaries[pc],'receiver':obj})
     if boundaries[pc].startswith('_ZdlPv'):
      assert len(trace)==2;uc.mem_unmap(obj,4096)
     return
    assert o['address']<=pc<o['address']+o['size'],hex(pc)
   def write(uc,access,a,size,value,_):
    if obj<=a<obj+4096:writes.append([a-obj,size,value])
   u.hook_add(UC_HOOK_CODE,hook);u.hook_add(UC_HOOK_MEM_WRITE,write)
   u.reg_write(R0,obj);u.reg_write(SP,stack+4080);u.reg_write(LR,stop)
   u.emu_start(o['address'],stop+4,count=100)
   assert u.reg_read(PC)==stop and len(writes)==2
   expected=['_ZN4Core8Portable9ComponentD2Ev']+(['_ZdlPv@@GLIBCXX_3.4'] if 'D0Ev' in o['mangled'] else [])
   assert [t['symbol'] for t in trace]==expected
   results.append({'original':o,'image':str(image),'writes':writes,'calls':trace,'boundary_scope':'Application instructions executed; Core and native allocator bodies excluded. Delete boundary releases guest memory; actual host D0 and virtual delete cleanup/deallocation independently observed by Replay.cpp.'})
 (P/'native.json').write_text(json.dumps(results,indent=2)+'\n');print('10 exact native entries passed')
if __name__=='__main__':
 if sys.argv[1]=='compile':compile()
 elif sys.argv[1]=='symbols':symbols()
 elif sys.argv[1]=='replay':
  print(run([sys.argv[2] if len(sys.argv)>2 else P/'replay']));native()
