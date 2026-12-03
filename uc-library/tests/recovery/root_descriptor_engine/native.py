"""Execute exact original application ARM instructions. Never execute Core firmware bodies.
Core CString/Enum/Vector boundaries use pinned source-provider replay, with explicit
ARM32 storage marshalling; this is a bounded source-port comparison, not ABI proof.
"""
import ctypes,hashlib,json,re,struct,subprocess
from io import BytesIO
from pathlib import Path
from functools import lru_cache
import unicorn as u
from unicorn.arm_const import *
from elftools.elf.elffile import ELFFile
PACKETS=Path(__file__).resolve().parent/'contexts'
ROOT=next(p for p in Path(__file__).resolve().parents if (p/'uc-library/CMakeLists.txt').is_file())
CLASSES=['uc:Param','uc:Range','uc:Data','uc:String','uc:StringList','uc:ParamList','uc:Template','uc:Component','uc:Definitions','uc:Parameters','uc:Templates','xi:include','xi:fallback','uc:foreach','uc:foreachparam','missing']
TYPES=dict(zip(CLASSES,['ParamElement','ParamRangeElement','DataElement','StringElement','StringListElement','ParamListElement','TemplateElement','ComponentElement','Element','Element','Element','IncludeElement','FallbackElement','ForEachStatement','ForEachParamStatement','Element']))
LIBC=ctypes.CDLL(None)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def hx(s):return s.encode().hex() or '-'
def contexts():return [json.loads(p.read_text()) for p in sorted(PACKETS.glob('*/CONTEXT.json'))]
@lru_cache(None)
def provider(exe,kind,text):return subprocess.check_output([exe,'provider',kind,hx(text)],text=True).strip()
@lru_cache(None)
def load(role):
 path=ROOT/('rootfs/CS18_v13840/home/root/surface' if role=='client' else 'rootfs/RML16AI_Rack_13731/home/root/mixer');image=path.read_bytes();elf=ELFFile(BytesIO(image));syms={s.name:s for s in elf.get_section_by_name('.symtab').iter_symbols() if s['st_value']};return path,image,elf,syms
class Machine:
 def __init__(self,role,exe):
  self.exe=str(exe);self.path,self.image,self.elf,self.syms=load(role);self.m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM);pages=set()
  for seg in self.elf.iter_segments():
   if seg['p_type']!='PT_LOAD':continue
   for p in range(seg['p_vaddr']&~4095,(seg['p_vaddr']+seg['p_memsz']+4095)&~4095,4096):
    if p not in pages:self.m.mem_map(p,4096);pages.add(p)
   self.m.mem_write(seg['p_vaddr'],seg.data())
  for a,n in [(0x20000000,0x400000),(0x21000000,4096),(0x22000000,4096),(0x23000000,4096),(0x24000000,0x10000)]:self.m.mem_map(a,n)
  self.heap_cursor=0x26000000;self.heap={};self.cursor=0x20000000;self.ATTR=0x21000000;self.LOOK=0x22000000;self.STORE=self.LOOK+4;self.STOP=0x23000000;self.STACK=0x2400fff0;self.put(self.ATTR,struct.pack('<I',self.ATTR+256));self.put(self.ATTR+256,struct.pack('<II',self.LOOK,self.STORE));self.attrs={};self.trace=[];self.events=[];self.writes=[];self.deleted=[];self.visits={};self.record=False
  self.boundaries={s['st_value']:n for n,s in self.syms.items() if n.startswith('_ZN4Core')}
  plt=self.elf.get_section_by_name('.plt');rel=self.elf.get_section_by_name('.rel.plt');dyn=self.elf.get_section(rel['sh_link'])
  for i,r in enumerate(rel.iter_relocations()):self.boundaries[plt['sh_addr']+20+i*12]=dyn.get_symbol(r['r_info_sym']).name
  self.app={s['st_value']:n for n,s in self.syms.items() if n.startswith('_ZN') and 'Presonus2UC' in n and s['st_info']['type']=='STT_FUNC'}
  self.m.hook_add(u.UC_HOOK_CODE,self.hook);self.m.hook_add(u.UC_HOOK_MEM_WRITE,self.write_hook)
  self.factory=self.alloc(4096);self.run('_ZN8Presonus2UC14ElementFactoryC1Ev',self.factory)
 def alloc(self,n):
  p=self.cursor;self.cursor+=(max(n,1)+7)&~7;assert self.cursor<0x20400000;return p
 def object_alloc(self,n):
  p=self.heap_cursor;size=(max(n,1)+4095)&~4095;self.heap_cursor+=size;self.m.mem_map(p,size);self.heap[p]=size;return p
 def put(self,p,b):self.m.mem_write(p,b)
 def read(self,p,n):return bytes(self.m.mem_read(p,n))
 def word(self,p):return struct.unpack('<I',self.read(p,4))[0]
 def wordput(self,p,v):self.put(p,struct.pack('<I',v&0xffffffff))
 def string(self,p):
  if not p:return ''
  b=bytearray()
  while True:
   c=self.read(p+len(b),1)
   if c==b'\0':return b.decode()
   b.extend(c);assert len(b)<10000
 def text(self,s):p=self.alloc(len(s.encode())+1);self.put(p,s.encode()+b'\0');return p
 def copytext(self,p,s):self.put(p,s.encode()+b'\0')
 def ret(self,value=None):
  if value is not None:self.m.reg_write(UC_ARM_REG_R0,value&0xffffffff)
  self.m.reg_write(UC_ARM_REG_PC,self.m.reg_read(UC_ARM_REG_LR))
 def write_hook(self,m,access,address,width,value,arg):
  if self.record and (0x20000000<=address<0x20400000 or 0x26000000<=address<self.heap_cursor):self.writes.append([address,width,value])
 def resize(self,a,b,width=4):
  signed=ctypes.c_int32(b).value
  actual=provider(self.exe,'vector',str(signed));ok,cap=map(int,actual.split());old=self.word(a+4);count=self.word(a+8)
  if signed==0:self.put(a+4,b'\0'*12)
  elif ok:
   p=self.alloc(cap*width);self.put(p,self.read(old,min(count,cap)*width) if old else b'');self.wordput(a+4,p);self.wordput(a+12,cap)
  self.ret(ok)
 def hook(self,m,pc,size,arg):
  a,b,c,d=[m.reg_read(r) for r in [UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3]]
  if self.record:self.visits[pc]=self.visits.get(pc,0)+1
  if pc==self.LOOK:
   key=self.string(b);self.trace.append('lookup:'+key);self.ret(self.text(self.attrs[key]) if key in self.attrs else 0);return
  if pc==self.STORE:
   key=self.string(b);self.trace.append('store:'+key);self.attrs[key]=self.string(c);self.ret();return
  n=self.boundaries.get(pc)
  if not n:return
  if self.record:self.events.append([n,a,b,c,d])
  if n.startswith('_ZN4Core'):
   if 'MemoryStreamC1Ej' in n:
    assert provider(self.exe,'memory',str(b))==f'{b} 0 0';self.ret(a);return
   match=re.search(r'CStringBufferILi(\d+)EE',n)
   if match and any(s in n for s in ['C1E','C2E','aSEPKc']):
    raw=provider(self.exe,match[1],self.string(b));self.copytext(a,'' if raw=='-' else bytes.fromhex(raw).decode());self.ret(a);return
   if 'CStringBuffer' in n and ('D1E' in n or 'D2E' in n):self.ret();return
   if 'appendFormat' in n:
    fmt=self.string(b)
    if fmt=='%d':text=str(ctypes.c_int32(c).value)
    elif fmt=='%lf':text='%f'%struct.unpack('<d',struct.pack('<II',c,d))[0]
    else:raise AssertionError(('format',fmt))
    cap=int(re.search(r'CStringBufferILi(\d+)',n)[1]);raw=provider(self.exe,str(cap),self.string(a)+text);self.copytext(a,'' if raw=='-' else bytes.fromhex(raw).decode());self.ret(a);return
   if 'EnumInfo13parseMultiple' in n:
    self.ret(int(provider(self.exe,'enumparse',self.string(self.word(a)))));return
   if 'EnumInfo13printMultiple' in n:
    raw=provider(self.exe,'enumprint',str(ctypes.c_int32(b).value));self.copytext(a,'' if raw=='-' else bytes.fromhex(raw).decode());self.ret();return
   if 'MutableVector' in n and 'MetaElement' in n and '3add' in n:
    # The native MutableVector view starts after the polymorphic Vector vptr.
    data,count,cap=struct.unpack('<III',self.read(a,12))
    if count>=cap:
     raw=provider(self.exe,'vector',str(count+1));ok,newcap=map(int,raw.split());assert ok;p=self.alloc(newcap*8)
     if data:self.put(p,self.read(data,count*8))
     data=p;cap=newcap;self.wordput(a,data);self.wordput(a+8,cap)
    self.put(data+count*8,self.read(b,8));self.wordput(a+4,count+1);self.ret(1);return
   if 'Vector' in n and '6resizeEi' in n:self.resize(a,b,8 if 'MetaElement' in n else 4);return
   if 'Vector' in n and ('D1E' in n or 'D2E' in n):self.put(a+4,b'\0'*12);self.ret();return
   raise AssertionError(('unhandled Core',n,hex(pc)))
  if n.startswith('_Znwj'):self.ret(self.object_alloc(a));return
  if n.startswith('_ZdlPv'):
   assert a in self.heap,('invalid delete',hex(a));self.m.mem_unmap(a,self.heap.pop(a));self.deleted.append(a);self.ret();return
  if n.startswith('__cxa_guard_acquire'):self.ret(0 if self.word(a)&1 else 1);return
  if n.startswith('__cxa_guard_release'):self.wordput(a,1);self.ret();return
  if n.startswith('__aeabi_atexit'):self.ret(0);return
  if n.startswith('strlen'):self.ret(len(self.string(a).encode()));return
  if n.startswith('strcmp'):
   x,y=self.string(a).encode(),self.string(b).encode();self.ret((x>y)-(x<y));return
  if n.startswith('strchr'):
   s=self.string(a);idx=s.find(chr(b&255));self.ret(a+idx if idx>=0 else 0);return
  if n.startswith('strncpy'):
   raw=self.string(b).encode();self.put(a,raw[:c].ljust(c,b'\0'));self.ret(a);return
  if n.startswith('memcpy') or n.startswith('memmove'):self.put(a,self.read(b,c));self.ret(a);return
  if n.startswith('sscanf'):
   fmt=self.string(b);text=self.string(a).encode()
   if fmt=='%lf':out=ctypes.c_double(struct.unpack('<d',self.read(c,8))[0])
   elif fmt=='%lld':out=ctypes.c_longlong(struct.unpack('<q',self.read(c,8))[0])
   elif fmt=='%llx':out=ctypes.c_ulonglong(struct.unpack('<Q',self.read(c,8))[0])
   else:raise AssertionError(fmt)
   count=LIBC.sscanf(text,fmt.encode(),ctypes.byref(out));self.put(c,ctypes.string_at(ctypes.byref(out),8));self.ret(count);return
  if n.startswith('floor'):
   import math
   value=struct.unpack('<d',struct.pack('<II',a,b))[0];v=struct.pack('<d',float(math.floor(value)));lo,hi=struct.unpack('<II',v);m.reg_write(UC_ARM_REG_R0,lo);m.reg_write(UC_ARM_REG_R1,hi);self.ret();return
  raise AssertionError(('unhandled external',n,hex(pc)))
 def run(self,sym,*args):
  address=self.syms[sym]['st_value'] if isinstance(sym,str) else sym
  for r,v in zip([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3],args):self.m.reg_write(r,v)
  self.m.reg_write(UC_ARM_REG_SP,self.STACK);self.m.reg_write(UC_ARM_REG_LR,self.STOP);self.m.emu_start(address,self.STOP,count=200000);assert self.m.reg_read(UC_ARM_REG_PC)==self.STOP,(sym,hex(self.m.reg_read(UC_ARM_REG_PC)));return self.m.reg_read(UC_ARM_REG_R0)
 def method(self,cls,method,const=False):return ('_ZNK' if const else '_ZN')+'8Presonus2UC'+str(len(cls))+cls+str(len(method))+method
 def meta(self,c):return self.run('_ZNK8Presonus2UC14ElementFactory14getMetaElementEPKc',self.factory,self.text(c))
 def make(self,c,attrs=None):
  p=self.run('_ZN8Presonus2UC14ElementFactory13createElementEPKc',self.factory,self.text(c));self.load(p,TYPES[c],attrs or {});return p
 def load(self,p,cls,attrs):self.attrs=dict(attrs);self.run(self.method(cls,'load')+'ERKNS0_17ElementAttributesE',p,self.ATTR)
 def save(self,p,cls):self.run(self.method(cls,'save',True)+'ERNS0_17ElementAttributesE',p,self.ATTR)
 def child(self,p,c):self.run('_ZN8Presonus2UC7Element8addChildEPS1_',p,c)
 def get(self,p,key):return self.run(self.method('RootElement',key)+'Ev',p)
 def name(self,p):return self.string(p+4)
 def names(self,p):return ''.join(self.name(self.word(self.word(p+80)+i*4))+',' for i in range(self.word(p+84)))
 def vector_names(self,p):return ''.join(self.name(self.word(self.word(p+4)+i*4))+',' for i in range(self.word(p+8)))
 def vector(self):p=self.alloc(32);self.wordput(p+16,5);return p
 def dynamic(self,p):
  v=self.word(p)
  for c,t in TYPES.items():
   n='_ZTVN8Presonus2UC'+str(len(t))+t+'E'
   if n in self.syms and self.syms[n]['st_value']+8==v:return 'Element' if t=='Element' else c
  raise AssertionError(('vtable',hex(v)))
 def root(self):p=self.object_alloc(1024);self.run('_ZN8Presonus2UC11RootElementC1Ev',p);return p
 def world(self):
  r=self.root();params=self.get(r,'getParameters');templates=self.get(r,'getTemplates');defs=self.get(r,'getDefinitions')
  base=self.make('uc:ParamList',{'id':'base','starttag':'10'});self.child(base,self.make('uc:Param',{'id':'p0'}));self.child(params,base)
  mix=self.make('uc:ParamList',{'id':'mix'});self.child(mix,self.make('uc:Param',{'id':'pm'}));self.child(params,mix)
  derived=self.make('uc:ParamList',{'id':'derived','inherit':'base','mixin':'mix','starttag':'30'});param=self.make('uc:Param',{'id':'p1','range':'gain','min':'-2','curve':'log'});self.child(derived,param);self.child(params,derived)
  self.child(templates,self.make('uc:Template',{'id':'t0','paramlist':'base'}));self.child(templates,self.make('uc:Template',{'id':'t1','inherit':'t0','paramlist':'derived'}));comp=self.make('uc:Component',{'id':'component','template':'t1'});inline=self.make('uc:ParamList');self.child(inline,self.make('uc:Param',{'id':'inline'}));self.child(comp,inline);self.child(r,comp)
  self.child(defs,self.make('uc:Range',{'id':'gain','min':'-10','max':'10','mid':'2','def':'3','steps':'4','units':'dB','curve':'linear'}));self.child(defs,self.make('uc:Data',{'id':'data'}));self.child(defs,self.make('uc:StringList',{'id':'strings'}));inc=self.make('xi:include',{'id':'include'});fallback=self.make('xi:fallback');self.child(fallback,self.make('xi:include',{'id':'fallback'}));self.child(inc,fallback);self.child(r,inc)
  return r,comp,param,derived,inc,fallback
 def begin(self):self.record=True;self.events=[];self.writes=[];self.deleted=[];self.visits={};self.trace=[]
 def dump(self):return ''.join(x+',' for x in self.trace)+'|'+''.join(k+'='+hx(v)+',' for k,v in sorted(self.attrs.items()))
ATTRS=[{}, {'id':'item','name':'Gain','short':'G','type':'int','flags':'bipolar storable user2','range':'gain','classname':'class','tag':'-7','min':'-2.7','max':'10.8','mid':'4.9','def':'1.9','steps':'4','units':'dB','curve':'linear','inherit':'base','mixin':'mix','starttag':'35','namespace':'test','localization':'en','href':'input.xml','component':'channel','text':'value'}, {'id':'x'*80,'name':'n'*90,'short':'s'*80,'type':'unknown','flags':'readonly unknown private','tag':'bad','range':'r'*60,'classname':'c'*90,'min':'bad','max':'#ff','starttag':'bad','href':'h'*300,'component':'c'*80}]
OP={'getRoot':'getRoot','getTemplates':'getTemplates','getParameters':'getParameters','getDefinitions':'getDefinitions','findTemplateElement':'findTemplate','findParamListElement':'findList','findParamRange':'findRange','findDataElement':'findData','findStringListElement':'findStrings','collectTemplates':'templates','getInheritedParamLists':'lists','getParamListName':'paramName','collectParameters':'params','collectRanges':'ranges','collectStrings':'strings','getIncludes':'includes','getFallbackInclude':'fallback','getFirstIncludeElement':'firstInclude','getTag':'tag','setTag':'tag','getParamList':'parentList','getParamCount':'count','getTopLevelListName':'top','getRange':'range','merge':'merge'}
def cls_name(name):
 match=re.search(r'Presonus2UC(\d+)(.*)',name);return match[2][:int(match[1])]
def cases_for(o):
 n=o['mangled'];cls=cls_name(n);c='Root' if cls=='RootElement' else next((k for k,v in TYPES.items() if v==cls),'')
 if 'createElementI' in n:
  match=re.search(r'createElementINS0_(\d+)(.*)',n);t='Element' if 'createElementIS1_' in n else match[2][:int(match[1])];return [['creator',next(k for k,v in TYPES.items() if v==t)]]
 if cls=='ElementFactory':return [['factorydtor']] if 'D1E' in n else [['registry']]
 if cls=='MetaElement':return [['unknown']]
 if 'findClassElement' in n:return [['findclass']]
 if 'takeElements' in n:return [['take']]
 if 'C1E' in n or 'C2E' in n:return [['ctor',c]]
 if 'D0E' in n or 'D1E' in n:return [['dtor',c,'D0' if 'D0E' in n else 'D1',str(count)] for count in (0,1,3)]
 if '4load' in n or '4save' in n:
  values=list(ATTRS)
  if cls=='ParamElement':values += [dict(id='type',type=t,min='-2.7',max='10.8',mid='4.9',**{'def':'1.9'}) for t in ('toggle','int','list','float','string','alias','color')]
  if cls in ('ParamElement','ForEachParamStatement'):values += [dict(id='flag',flags=f) for f in ('bipolar','storable','private','linkable','mutable','readonly','user1','user2')]
  return [['attrs',c,*[item for k,v in a.items() for item in (k,hx(v))]] for a in values]
 method=next(k for k in OP if str(len(k))+k in n);op=OP[method]
 if method=='collectParameters' and 'ERKNS0_16ComponentElementE' in n:op='componentParams'
 extra={'templates':['missing','cycle'],'lists':['missing'],'params':['missing'],'componentParams':['empty'],'ranges':['empty'],'strings':['empty'],'includes':['empty'],'paramName':['direct','missing'],'fallback':['empty','wrong'],'firstInclude':['empty','wrong'],'tag':['detached'],'parentList':['detached'],'top':['detached'],'range':['local','missing','min','max','mid','def','steps','units','curve']}
 return [['world',op],*[['world',op,v] for v in extra.get(op,[])]]
def execute(machine,o,argv):
 m=machine;n=o['mangled'];mode=argv[0];cls=cls_name(n)
 if mode in ('attrs','ctor'):
  c=argv[1];p=m.object_alloc(2048)
  if mode=='ctor':
   m.begin();m.run(o['address'],p,*(() if c=='Root' else (m.meta(c),)));m.attrs={}
  else:
   p=m.root() if c=='Root' else m.make(c);m.begin();m.attrs={argv[i]:'' if argv[i+1]=='-' else bytes.fromhex(argv[i+1]).decode() for i in range(2,len(argv),2)};m.load(p,cls,m.attrs)
  m.save(p,cls);out=m.dump()
  if cls=='ParamElement':out+='|tag='+str(ctypes.c_int32(m.run(m.method('ParamElement','getTag',True)+'Ev',p)).value)
  return out
 if mode=='registry':
  f=m.alloc(4096);m.begin()
  if 'C1E' in n or 'C2E' in n:m.run(o['address'],f)
  elif 'instance' in n:f=m.run(o['address'])
  else:m.run('_ZN8Presonus2UC14ElementFactoryC1Ev',f)
  output=''
  for c in CLASSES:
   p=m.run('_ZN8Presonus2UC14ElementFactory13createElementEPKc',f,m.text(c));meta=m.word(p+72);output+=c+':'+m.string(m.word(meta))+':'+m.dynamic(p)+','
  return output
 if mode=='factorydtor':m.begin();m.run(o['address'],m.factory);return '1'
 if mode=='creator':
  meta=m.meta(argv[1]);m.begin();p=m.run(o['address'],meta);return m.dynamic(p)+':'+m.string(m.word(m.word(p+72)))
 if mode=='unknown':
  m.begin();meta=m.run(o['address']);p=m.run(m.word(meta+4),meta);other=m.run(o['address']);return hx(m.string(m.word(meta)))+':'+m.dynamic(p)+':'+str(int(meta==other))
 if mode=='dtor':
  p=m.root() if argv[1]=='Root' else m.make(argv[1]);
  for i in range(int(argv[3])):m.child(p,m.make('uc:String',{'text':'child'}))
  m.begin();m.run(o['address'],p);return str(len(m.deleted))
 if mode=='findclass':
  p=m.make('missing');m.begin();a=m.run(o['address'],p,m.text('uc:Param'),0);b=m.run(o['address'],p,m.text('uc:Param'),1);c=m.run(o['address'],p,m.text('uc:Param'),1);d=m.run(o['address'],p,m.text('missing'),1);return f'{int(a==0)} {int(b==c)} {m.dynamic(b)} {m.dynamic(d)} {m.word(p+84)}'
 if mode=='take':
  a=m.make('missing');b=m.make('missing');m.child(a,m.make('uc:Param',{'id':'a'}));m.child(b,m.make('uc:Param',{'id':'b'}));m.child(b,m.make('uc:Param',{'id':'c'}));m.begin();m.run(o['address'],a,b);return m.names(a)+'|'+str(m.word(b+84))+'|'+str(int(m.word(m.word(m.word(a+80)+4)+68)==a))
 r,comp,param,derived,inc,fallback=m.world();m.begin();op=argv[1];variant=argv[2] if len(argv)>2 else ''
 if op=='range' and variant:
  attrs={'id':'p1','range':'gain'}
  if variant=='local':attrs={'id':'p1','min':'-3','max':'17','mid':'8','def':'9','steps':'7','units':'LU','curve':'EXP'};param=m.make('uc:Param',attrs)
  else:
   if variant=='missing':attrs['range']='missing'
   else:attrs[variant]={'min':'-3','max':'17','mid':'8','def':'9','steps':'7','units':'LU','curve':'EXP'}[variant]
   m.load(param,'ParamElement',attrs)
 if variant=='detached':
  if op in ('tag','parentList'):param=m.make('uc:Param',{'id':'detached'})
  elif op=='top':derived=m.make('uc:ParamList',{'id':'detached','inherit':'missing'})
 if op=='paramName' and variant:m.load(comp,'ComponentElement',{'id':'component','template':'missing' if variant=='missing' else 't1','paramlist':'base' if variant=='direct' else ''})
 if op in ('fallback','firstInclude') and variant:
  inc=m.make('xi:include');fallback=m.make('xi:fallback')
  if variant=='wrong':
   container=inc if op=='fallback' else fallback;m.child(container,m.make('uc:Param'));m.child(container,m.make('xi:include'))
 if op=='templates' and variant=='cycle':
  template=m.run(m.method('RootElement','findTemplateElement',True)+'EPKc',r,m.text('t0'));m.load(template,'TemplateElement',{'id':'t0','inherit':'t1','paramlist':'base'})
 if variant=='empty' and op in ('ranges','strings','includes'):r=m.root()
 if variant=='empty' and op=='componentParams':comp=m.make('uc:Component')
 def call(method,*args):
  const=method not in ('getTemplates','getDefinitions','getParameters','collectParameters','collectRanges','collectStrings','merge')
  pre=m.method('RootElement',method,const);suffix='Ev' if method in ('getTemplates','getDefinitions','getParameters','getRoot') else 'EPKc';return m.run(pre+suffix,r,*args)
 if op=='getRoot':return str(int(call('getRoot')==r))
 if op in ('getTemplates','getDefinitions','getParameters'):
  p=call(op);return m.string(m.word(m.word(p+72)))+':'+m.names(p)
 if op in ('findTemplate','findList','findRange','findData','findStrings'):
  method={'findTemplate':'findTemplateElement','findList':'findParamListElement','findRange':'findParamRange','findData':'findDataElement','findStrings':'findStringListElement'}[op];key={'findTemplate':'t1','findList':'derived','findRange':'gain','findData':'data','findStrings':'strings'}[op];p=call(method,m.text(key));out=m.name(p)+':'
  if op in ('findRange','findData','findStrings'):out+=str(int(call(method,m.text('data' if op=='findRange' else 'gain'))==0))+':'
  return out+str(int(call(method,m.text('missing'))==0))
 if op in ('templates','lists','params','componentParams','ranges','strings','includes'):
  v=m.vector()
  if op=='templates':m.run(m.method('RootElement','collectTemplates',True)+'ERN4Core6VectorIPNS0_15TemplateElementEEEPKc',r,v,m.text('missing' if variant=='missing' else 't1'))
  elif op=='lists':m.run(m.method('RootElement','getInheritedParamLists',True)+'ERN4Core6VectorIPNS0_16ParamListElementEEEPKc',r,v,m.text('missing' if variant=='missing' else 'derived'))
  elif op=='params':m.run(m.method('RootElement','collectParameters')+'ERNS0_22ParamElementCollectionEPKc',r,v,m.text('missing' if variant=='missing' else 'derived'))
  elif op=='componentParams':m.run(m.method('RootElement','collectParameters')+'ERNS0_22ParamElementCollectionERKNS0_16ComponentElementE',r,v,comp)
  elif op=='ranges':m.run(m.method('RootElement','collectRanges')+'ERNS0_20ParamRangeCollectionE',r,v)
  elif op=='strings':m.run(m.method('RootElement','collectStrings')+'ERNS0_20StringListCollectionE',r,v)
  elif op=='includes':m.run(m.method('RootElement','getIncludes',True)+'ERN4Core6VectorIPNS0_14IncludeElementEEE',r,v)
  return m.vector_names(v)
 if op=='paramName':return m.string(m.run(m.method('RootElement','getParamListName',True)+'ERKNS0_16ComponentElementE',r,comp)) or '-'
 if op in ('fallback','firstInclude'):
  p=m.run(o['address'],inc if op=='fallback' else fallback);return m.name(p) if p else '-'
 if op=='tag':
  pre=m.method('ParamElement','getTag',True)+'Ev';a=ctypes.c_int32(m.run(pre,param)).value;m.run(m.method('ParamElement','setTag')+'Ei',param,(-7)&0xffffffff);b=ctypes.c_int32(m.run(pre,param)).value;return f'{a}:{b}'
 if op=='parentList':
  p=m.run(o['address'],param);return m.name(p) if p else '-'
 if op=='count':return str(m.run(o['address'],derived))
 if op=='top':p=m.alloc(64);m.run(o['address'],p,derived);return m.string(p)
 if op=='range':
  p=m.alloc(164);m.run(o['address'],param,p);values=struct.unpack('<ddddi',m.read(p,36));return ':'.join(format(v,'g') for v in values)+':'+m.string(p+36)+':'+m.string(p+100)
 if op=='merge':
  s=m.root();m.child(m.get(s,'getDefinitions'),m.make('uc:Data',{'id':'new'}));m.run(o['address'],r,s);return m.names(m.get(r,'getDefinitions'))+'|'+str(m.word(m.get(s,'getDefinitions')+84))
 raise AssertionError(argv)
def capture(exe,task=None):
 records=[];images={}
 for context in contexts():
  if task and context['task']['id']!=task:continue
  for row in context['originals']:
   o=row['original'];path=ROOT/o['elf_path']
   if path not in images:images[path]=path.read_bytes()
   raw=images[path];assert hashlib.sha256(raw).hexdigest()==o['elf'];_,_,elf,symbols=load(o['role']);s=symbols[o['mangled']];sec=elf.get_section(s['st_shndx']);off=sec['sh_offset']+s['st_value']-sec['sh_addr'];body=raw[off:off+s['st_size']];assert (off,s['st_value'],s['st_size'],s['st_shndx'])==(o['file_offset'],o['address'],o['size'],o['section']);assert body.hex()==o['range_hex'] and hashlib.sha256(body).hexdigest()==o['range_sha256']
   cases=[]
   for argv in cases_for(o):
    m=Machine(o['role'],exe);output=execute(m,o,argv);assert m.visits.get(o['address'],0)>0,('target not executed',o['mangled']);cases.append(dict(argv=argv,output=output,target_entries=m.visits[o['address']],native_receiver_and_arena_writes=m.writes,provider_calls=m.events,native_deallocated=m.deleted))
   records.append(dict(task_id=context['task']['id'],original=o,range_verified=True,cases=cases));print(o['role'],o['mangled'],[c['output'][:100] for c in cases],flush=True)
 return dict(oracle='Exact original ARM app instructions; pinned host CCL providers at explicit marshalled boundaries; libc parsing/memory/math boundaries; no Core binary execution or hardware.',targets=records)
# Derived classes without selected overrides inherit the actual original base body.
_original_method=Machine.method
def inherited_method(self,cls,method,const=False):
 prefix=_original_method(self,cls,method,const)
 if method in ('load','save'):
  suffix='ERNS0_17ElementAttributesE' if method=='save' else 'ERKNS0_17ElementAttributesE'
  if prefix+suffix not in self.syms:
   parent={'StringListElement':'Element','FallbackElement':'Element'}[cls]
   return _original_method(self,parent,method,const)
 return prefix
Machine.method=inherited_method
