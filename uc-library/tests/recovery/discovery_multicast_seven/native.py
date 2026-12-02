"""Offline ARM observations. Core ends at named source-provider boundaries."""
import hashlib, io, json, pathlib, struct
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
ROOT = next(p for p in pathlib.Path(__file__).resolve().parents if (p / 'uc-library/CMakeLists.txt').is_file())
PACKETS = ROOT / 'temp/recovery-work/sqlite-issued/packet-readfreeze-sol61'
TASK = 'sqlite26_discovery_multicast_7dfee83cbf'
def digest(b): return hashlib.sha256(b).hexdigest()
def run():
    context = json.loads((PACKETS/TASK/'CONTEXT.json').read_text())
    result=[]
    for record in context['originals']:
        row=record['original']; blob=(ROOT/row['elf_path']).read_bytes()
        assert digest(blob)==row['elf']
        elf=ELFFile(io.BytesIO(blob)); syms=elf.get_section_by_name('.symtab')
        symbol,=syms.get_symbol_by_name(row['mangled']); section=elf.get_section(row['section'])
        assert tuple(symbol[k] for k in ('st_value','st_size','st_shndx'))==(row['address'],row['size'],row['section'])
        offset=section['sh_offset']+row['address']-section['sh_addr']
        assert offset==row['file_offset'] and digest(blob[offset:offset+row['size']])==row['range_sha256']
        names={s['st_value']:s.name.split('@')[0] for s in syms.iter_symbols() if s['st_info']['type']=='STT_FUNC'}
        cases=[]
        for host in ('', '127.0.0.1', 'h'*150):
          for uid_present in (False,True):
            u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x2000000)
            for seg in elf.iter_segments():
              if seg['p_type']=='PT_LOAD': u.mem_write(seg['p_vaddr'],seg.data())
            u.mem_map(0x3000000,0x10000)
            obj,entry,event,text,reply,vt,stop,stack= [0x3000000+i*0x1000 for i in range(8)]
            def put(a,v):u.mem_write(a,struct.pack('<I',v&0xffffffff))
            def word(a):return struct.unpack('<I',u.mem_read(a,4))[0]
            def string(a):
              if not a:return None
              b=bytearray()
              while (c:=bytes(u.mem_read(a+len(b),1)))!=b'\0':b+=c
              return b.decode('ascii')
            put(obj+12,reply);put(reply,vt);put(vt+4,stop+4)
            data=bytearray(292);struct.pack_into('<4I',data,0,17473,292,0x12345678,0)
            struct.pack_into('<I',data,16,0x81234567)
            if uid_present:data[20:36]=bytes(range(1,17))
            for i in range(4):data[36+64*i:36+64*i+64]=(f'field{i}'.encode()+b'\0').ljust(64,b'\x53')
            u.mem_write(event,bytes(data));u.mem_write(text,host.encode()+b'\0');put(stack,event)
            for reg,val in [(UC_ARM_REG_R0,obj),(UC_ARM_REG_R1,text),(UC_ARM_REG_R2,2345),(UC_ARM_REG_R3,6789),(UC_ARM_REG_SP,stack),(UC_ARM_REG_LR,stop)]:u.reg_write(reg,val)
            calls=[];observed={};pcs=[]
            def hook(cpu,pc,size,_):
              if row['address']<=pc<row['address']+row['size']:pcs.append(pc);return
              args=[cpu.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)]
              name=names.get(pc,'')
              if pc==stop+4:
                assert args[:2]==[reply,entry]
                d=args[2];observed.update(host=string(entry+20),ports=[int.from_bytes(u.mem_read(entry+o,2),'little') for o in (148,150)],identifier=word(entry+152),version=word(entry+156),strings=[string(word(d+o)) for o in (4,8,12,16,28)],descriptor_host=string(word(d+24)),flags=word(d+20),descriptor_identifier=word(d+36))
                calls.append('onServerAdded')
              elif name.startswith('_Znwj'):cpu.reg_write(UC_ARM_REG_R0,entry);calls.append('allocate')
              elif name=='strlen':cpu.reg_write(UC_ARM_REG_R0,len(string(args[0])))
              elif name=='strncpy':u.mem_write(args[0],bytes(u.mem_read(args[1],args[2])));cpu.reg_write(UC_ARM_REG_R0,args[0])
              elif name=='memcmp':
                a,b=bytes(u.mem_read(args[0],args[2])),bytes(u.mem_read(args[1],args[2]));cpu.reg_write(UC_ARM_REG_R0,int(a!=b))
              elif name=='_ZNK4Core8UIDBytes9toCStringEPcii':
                a,b,c=struct.unpack('<IHH',bytes(u.mem_read(args[0],8)));d=bytes(u.mem_read(args[0]+8,8));s='{%08X-%04X-%04X-%02X%02X-%02X%02X%02X%02X%02X%02X}'%((a,b,c)+tuple(d));u.mem_write(args[1],s.encode()+b'\0');calls.append('CCL UID source boundary')
              elif name=='_ZN4Core13MutableVectorIPN8Presonus2UC17UDPDiscoveryEntryENS_6VectorIS4_EEE3addERKS4_':
                assert args[0]==obj+20 and word(args[1])==entry;calls.append('CCL vector append source boundary');cpu.reg_write(UC_ARM_REG_R0,1)
              else:raise AssertionError(('Forbidden external effect',hex(pc),name,args))
              cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
            u.hook_add(UC_HOOK_CODE,hook);u.emu_start(row['address'],stop,count=3000)
            assert u.reg_read(UC_ARM_REG_PC)==stop and u.reg_read(UC_ARM_REG_R0)==entry
            cases.append(dict(input_host=host,uid_present=uid_present,observed=observed,calls=calls,instructions=pcs))
        result.append(dict(original=row,cases=cases))
    return result
def run_lifecycles(task_id=None):
    results=[]
    for packet in sorted(PACKETS.glob('*/CONTEXT.json')):
      context=json.loads(packet.read_text())
      if task_id is not None and context['task']['id']!=task_id:continue
      if 'MulticastConnection::MulticastConnection()' not in context['task']['objective'] and 'MulticastConnection::~MulticastConnection()' not in context['task']['objective']:continue
      for record in context['originals']:
        row=record['original'];blob=(ROOT/row['elf_path']).read_bytes();assert digest(blob)==row['elf']
        elf=ELFFile(io.BytesIO(blob));table=elf.get_section_by_name('.symtab');symbol,=table.get_symbol_by_name(row['mangled'])
        section=elf.get_section(row['section']);offset=section['sh_offset']+row['address']-section['sh_addr']
        assert (symbol['st_value'],symbol['st_size'],symbol['st_shndx'])==(row['address'],row['size'],row['section'])
        assert offset==row['file_offset'] and digest(blob[offset:offset+row['size']])==row['range_sha256']
        names={s['st_value']:s.name.split('@')[0] for s in table.iter_symbols() if s['st_info']['type']=='STT_FUNC'}
        ctor='ConnectionC' in row['mangled'];deleting='ConnectionD0' in row['mangled'];cases=[]
        for populated in ([False] if ctor else [False,True]):
          u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x2000000)
          for segment in elf.iter_segments():
            if segment['p_type']=='PT_LOAD':u.mem_write(segment['p_vaddr'],segment.data())
          obj,backing,item,stack,stop=0x3000000,0x3001000,0x3002000,0x3003800,0x3004000
          u.mem_map(obj,0x5000)
          def put(a,v):u.mem_write(a,struct.pack('<I',v&0xffffffff))
          def word(a):return struct.unpack('<I',u.mem_read(a,4))[0]
          if not ctor:
            put(obj+0xe8,backing if populated else 0);put(obj+0xec,int(populated));put(backing,item)
          u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,stop)
          calls=[];instructions=[];freed=False
          def hook(cpu,pc,width,_):
            nonlocal freed
            if row['address']<=pc<row['address']+row['size']:instructions.append(pc);return
            name=names.get(pc,'');a=cpu.reg_read(UC_ARM_REG_R0);b=cpu.reg_read(UC_ARM_REG_R1)
            if name=='_ZN8Presonus2UC15BasicConnectionC2Ei':assert(a,b)==(obj,0);calls.append('BasicConnection 0')
            elif name.startswith('__cxa_guard_acquire'):cpu.reg_write(UC_ARM_REG_R0,1)
            elif name.startswith('__cxa_guard_release'):put(a,1)
            elif name=='_ZN8Presonus2UC14AdapterHandlerC1Ev':calls.append('actual Adapter singleton provider')
            elif name=='_ZN4Core6VectorIPN8Presonus2UC18IMulticastReceiverEE6resizeEi':assert(a,b)==(obj+0xe4,0);calls.append('CCL receiver vector resize0')
            elif name=='_ZN4Core6VectorIPN8Presonus2UC18IMulticastReceiverEED1Ev':
              assert a==obj+0xe4
              if populated:
                assert word(obj+0xe8)==backing and word(backing)==item
                u.mem_unmap(backing,0x1000)
              calls.append('CCL receiver vector release' if populated else 'CCL receiver vector empty')
            elif name=='_ZN8Presonus2UC10EventQueueD1Ev':assert a==obj+12;calls.append('actual queue provider teardown')
            elif name.startswith('_ZdlPv'):
              assert deleting and a==obj;u.mem_unmap(obj,0x1000);freed=True;calls.append('allocator deallocated target')
            else:raise AssertionError(('forbidden native effect',hex(pc),name))
            cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
          u.hook_add(UC_HOOK_CODE,hook);u.emu_start(row['address'],stop,count=1000)
          assert u.reg_read(UC_ARM_REG_PC)==stop and freed==deleting
          observation=dict(populated=populated,calls=calls,instructions=instructions,actual_target_allocation_unmapped=freed)
          if ctor:
            observation['initialized']=dict(group=list(u.mem_read(obj+0x40,4)),group_port=int.from_bytes(u.mem_read(obj+0x3c,2),'little'),broadcast=list(u.mem_read(obj+0x64,4)),broadcast_port=int.from_bytes(u.mem_read(obj+0x60,2),'little'),reset=int.from_bytes(u.mem_read(obj+0xf8,1),'little'),pending=int.from_bytes(u.mem_read(obj+0xf9,1),'little'),receiver_count=word(obj+0xec),unicast_count=word(obj+0x80),multicast_count=word(obj+0xb4))
          cases.append(observation)
        results.append(dict(task_id=context['task']['id'],original=row,cases=cases))
    return results
if __name__=='__main__':print(json.dumps(run(),indent=2))

def run_discovery_controls(task_id=None):
    """Selected app instructions, bounded actual-provider/callback boundaries."""
    results=[]
    cache={}
    for packet in sorted(PACKETS.glob('*/CONTEXT.json')):
      context=json.loads(packet.read_text());objective=context['task']['objective']
      if task_id is not None and context['task']['id']!=task_id:continue
      if not any(name in objective for name in ('registerServer(', 'onMulticastEvent(', 'processDiscovery()')):continue
      for record in context['originals']:
        row=record['original']
        if row['elf'] not in cache:
          blob=(ROOT/row['elf_path']).read_bytes();assert digest(blob)==row['elf']
          elf=ELFFile(io.BytesIO(blob));table=elf.get_section_by_name('.symtab');symbols=list(table.iter_symbols())
          names={s['st_value']:s.name.split('@')[0] for s in symbols if s['st_info']['type']=='STT_FUNC'}
          addresses={s.name:s['st_value'] for s in symbols}
          cache[row['elf']]=(blob,elf,table,names,addresses)
        blob,elf,table,names,addresses=cache[row['elf']]
        symbol,=table.get_symbol_by_name(row['mangled']);section=elf.get_section(row['section']);offset=section['sh_offset']+row['address']-section['sh_addr']
        assert (symbol['st_value'],symbol['st_size'],symbol['st_shndx'])==(row['address'],row['size'],row['section'])
        assert offset==row['file_offset'] and digest(blob[offset:offset+row['size']])==row['range_sha256']
        method='register' if 'registerServer(' in objective else 'multicast' if 'onMulticastEvent(' in objective else 'discovery'
        scenarios={'register':['local0','local1','local3'],'multicast':['ignored','new','duplicate','leave','query','queryRename','unknown'],'discovery':['early','local','localRename','hidden','fresh','query','queryFail','expired','sameExpired']}[method]
        cases=[]
        for scenario in scenarios:
          u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x2000000)
          for segment in elf.iter_segments():
            if segment['p_type']=='PT_LOAD':u.mem_write(segment['p_vaddr'],segment.data())
          u.mem_map(0x3000000,0x20000)
          obj,entry,descriptor,event,host,reply,vtable,entries,item,connection,connectionTable,stack,stop= [0x3000000+i*0x1000 for i in range(13)]
          def put(a,v):u.mem_write(a,struct.pack('<I',v&0xffffffff))
          def word(a):return struct.unpack('<I',u.mem_read(a,4))[0]
          def string(a):
            if not a:return ''
            data=bytearray()
            while bytes(u.mem_read(a+len(data),1))!=b'\0':data+=u.mem_read(a+len(data),1)
            return data.decode('ascii')
          adapter=addresses['_ZZN4Core8Portable15StaticSingletonIN8Presonus2UC14AdapterHandlerEE8instanceEvE11theInstance']
          guard=addresses['_ZGVZN4Core8Portable15StaticSingletonIN8Presonus2UC14AdapterHandlerEE8instanceEvE11theInstance']
          put(guard,1);u.mem_write(adapter+0x30,b'127.0.0.1\0')
          put(obj+8,connection);put(obj+12,reply);put(obj+20,entries);put(reply,vtable);put(connection,connectionTable)
          for slot in range(4):put(vtable+4*slot,stop+4+slot*4)
          put(connectionTable+4,stop+20);put(item,connectionTable);put(connectionTable+8,stop+24)
          u.mem_write(host,b'127.0.0.1\0')
          payload=bytearray(292);struct.pack_into('<4I',payload,0,17473,292,7,19);struct.pack_into('<I',payload,16,0x80010003);payload[20:36]=bytes(range(1,17))
          for i in range(4):payload[36+64*i:36+64*i+64]=(f'field{i}'.encode()+b'\0').ljust(64,b'\0')
          u.mem_write(event,bytes(payload));u.mem_write(entry+20,b'127.0.0.1\0');u.mem_write(entry+0x170,b'old\0')
          u.mem_write(entry+148,struct.pack('<HH',2222,3333));put(entry+152,7);put(entry+156,3);put(entry+16,0)
          put(entries,entry);put(obj+24,0 if scenario in ('new',) or method=='register' else 1)
          now=2499 if scenario=='early' else 10000
          if method=='register':
            put(descriptor,24);put(descriptor+20,3);put(descriptor+36,19)
            for off,text in [(4,b'kind\0'),(8,b'vendor\0'),(12,b'{04030201-0605-0807-090A-0B0C0D0E0F10}\0'),(16,b'model\0'),(28,b'display\0')]:
              loc=host+100+off*4;u.mem_write(loc,text);put(descriptor+off,loc)
            args=[obj,host,descriptor,int(scenario[-1])]
          elif method=='multicast':
            u.mem_write(obj+48,b'\1');put(stack,0 if scenario=='ignored' else 1);put(stack+4,item)
            if scenario in ('leave','query','queryRename','unknown'):put(event,{'leave':17484,'query':17489,'queryRename':17489,'unknown':20047}[scenario])
            if scenario in ('query','queryRename'):u.mem_write(entry,b'\1');put(entry+152,19)
            if scenario=='queryRename':u.mem_write(entry+0x170,b'renamed\0')
            args=[obj,host,2222,3333]
          else:
            local=scenario in ('local','localRename','hidden');u.mem_write(entry,bytes([int(local),int(local),int(scenario in ('local','localRename')),int(scenario=='hidden'),0]))
            put(entry+8,now-(7499 if scenario=='fresh' else 7500));put(entry+12,(now-(7499 if scenario=='fresh' else 7500))>>32)
            if scenario in ('expired','sameExpired'):put(entry+16,3 if scenario=='expired' else 1)
            if scenario!='sameExpired':u.mem_write(entry+20,b'192.0.2.1\0')
            if scenario=='localRename':u.mem_write(entry+0x170,b'renamed\0')
            args=[obj]
          for reg,value in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3),args):u.reg_write(reg,value)
          u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,stop)
          calls=[];instructions=[];capturedEvents=[]
          def hook(cpu,pc,width,_):
            name=names.get(pc,'');a,b,c,d=[cpu.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)]
            if row['address']<=pc<row['address']+row['size']:instructions.append(pc);return
            if pc==stop+24:cpu.reg_write(UC_ARM_REG_R0,event)
            elif pc in (stop+4,stop+8,stop+12,stop+16):calls.append(['registered','added','removed','changed'][(pc-stop-4)//4])
            elif pc==stop+20:capturedEvents.append(dict(type=word(b),routeA=word(b+8),routeB=word(b+12),display=string(b+228) if word(b)==17473 else ''));cpu.reg_write(UC_ARM_REG_R0,1)
            elif name.startswith('_Znwj'):assert a==432;cpu.reg_write(UC_ARM_REG_R0,entry)
            elif name=='strlen':cpu.reg_write(UC_ARM_REG_R0,len(string(a)))
            elif name=='strncpy':u.mem_write(a,bytes(u.mem_read(b,c)));cpu.reg_write(UC_ARM_REG_R0,a)
            elif name=='memcmp':cpu.reg_write(UC_ARM_REG_R0,int(bytes(u.mem_read(a,c))!=bytes(u.mem_read(b,c))))
            elif name=='strcmp':cpu.reg_write(UC_ARM_REG_R0,int(string(a)!=string(b)))
            elif name=='_ZN4Core8UIDBytes11fromCStringEPKci':u.mem_write(a,bytes(range(1,17)));cpu.reg_write(UC_ARM_REG_R0,1)
            elif name=='_ZN4Core15GetAbsoluteTimeEv':cpu.reg_write(UC_ARM_REG_R0,(now*1000000)&0xffffffff);cpu.reg_write(UC_ARM_REG_R1,(now*1000000)>>32)
            elif name=='__aeabi_ldivmod':
              numerator=(b<<32)|a;denominator=(d<<32)|c;quotient=numerator//denominator;cpu.reg_write(UC_ARM_REG_R0,quotient&0xffffffff);cpu.reg_write(UC_ARM_REG_R1,quotient>>32)
            elif name=='UCReportMessage':pass
            elif name=='_ZNK8Presonus2UC19UDPDiscoveryHandler4findEPKcti':
              matches=word(obj+24)>0 and not bytes(u.mem_read(entry,1))[0] and string(entry+20)==string(b) and int.from_bytes(u.mem_read(entry+148,2),'little')==c and word(entry+152)==d
              cpu.reg_write(UC_ARM_REG_R0,entry if matches else 0)
            elif name=='_ZN8Presonus2UC19UDPDiscoveryHandler12removeServerEPNS0_17UDPDiscoveryEntryE':put(obj+24,0);calls.append('removed');u.mem_write(entry,b'\xee')
            elif name=='_ZN8Presonus2UC17UDPDiscoveryEntry14updateHostNameEPKc':
              text=string(b).encode()[:63];changed=string(a+0x170)!=text.decode();u.mem_write(a+0x170,text+b'\0');cpu.reg_write(UC_ARM_REG_R0,int(changed))
            elif name=='_ZN8Presonus2UC19DiscoveryAttributesaSERKS1_':u.mem_write(a,bytes(u.mem_read(b,276)));cpu.reg_write(UC_ARM_REG_R0,a)
            elif name=='_ZN4Core7Sockets11CoreNetwork20getAddressFromStringERNS0_13SocketAddressEPKc':
              u.mem_write(a,struct.pack('<IIH',36,2,0)+b'\0\0'+bytes([127,0,0,1])+bytes(20));cpu.reg_write(UC_ARM_REG_R0,1)
            elif name=='_ZN8Presonus2UC19MulticastConnection6sendToERKN4Core7Sockets9IPAddressERKNS0_5EventE':
              capturedEvents.append(dict(type=word(c),routeA=word(c+8),routeB=word(c+12),destinationPort=int.from_bytes(u.mem_read(b+8,2),'little'),display=string(c+228) if word(c)==17473 else ''));cpu.reg_write(UC_ARM_REG_R0,int(scenario!='queryFail'))
            elif name=='_ZN4Core13MutableVectorIPN8Presonus2UC17UDPDiscoveryEntryENS_6VectorIS4_EEE3addERKS4_':
              if a==obj+20:put(entries,word(b));put(obj+24,word(obj+24)+1)
              else:put(a,entries+256);put(entries+256,word(b));put(a+4,word(a+4)+1)
              cpu.reg_write(UC_ARM_REG_R0,1)
            elif name=='_ZN4Core6VectorIPN8Presonus2UC17UDPDiscoveryEntryEE6resizeEi':pass
            elif name=='_ZN4Core6VectorIPN8Presonus2UC17UDPDiscoveryEntryEED1Ev':pass
            elif name=='_ZN8Presonus2UC19UDPDiscoveryHandler9addServerEPKcttRKNS0_19DiscoveryAliveEventE':
              # This selected method has its own exact twelve-case native/host proof.
              # Run the real original body; allow its instructions until return.
              addon_start=pc;addon_size=next(s['st_size'] for s in table.get_symbol_by_name(name));allowed.append((addon_start,addon_start+addon_size));return
            elif any(lo<=pc<hi for lo,hi in allowed):return
            elif name=='_ZNK4Core8UIDBytes9toCStringEPcii':u.mem_write(b,b'{04030201-0605-0807-090A-0B0C0D0E0F10}\0')
            else:raise AssertionError(('forbidden native effect',method,scenario,hex(pc),name,[hex(x) for x in (a,b,c,d)]))
            cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
          allowed=[]
          u.hook_add(UC_HOOK_CODE,hook);u.emu_start(row['address'],stop,count=10000)
          assert u.reg_read(UC_ARM_REG_PC)==stop,(method,scenario,hex(u.reg_read(UC_ARM_REG_PC)))
          observed=dict(count=word(obj+24),callbacks=calls,events=capturedEvents,flags=list(u.mem_read(entry,5)),identifier=word(entry+152),version=word(entry+156),last_seen=struct.unpack('<q',bytes(u.mem_read(entry+8,8)))[0],missed=word(entry+16),display=string(entry+0x170),counter=word(obj+40))
          cases.append(dict(scenario=scenario,observed=observed,instructions=instructions))
        results.append(dict(task_id=context['task']['id'],original=row,cases=cases))
    return results

def run_process_controls():
    packet=PACKETS/'sqlite26_discovery_multicast_c5a6701b86/CONTEXT.json';context=json.loads(packet.read_text());results=[]
    for record in context['originals']:
      row=record['original'];blob=(ROOT/row['elf_path']).read_bytes();assert digest(blob)==row['elf']
      elf=ELFFile(io.BytesIO(blob));table=elf.get_section_by_name('.symtab');symbols=list(table.iter_symbols());names={s['st_value']:s.name.split('@')[0] for s in symbols if s['st_info']['type']=='STT_FUNC'}
      addresses={s.name:s['st_value'] for s in symbols};symbol,=table.get_symbol_by_name(row['mangled']);section=elf.get_section(row['section']);offset=section['sh_offset']+row['address']-section['sh_addr']
      assert (symbol['st_value'],symbol['st_size'],symbol['st_shndx'])==(row['address'],row['size'],row['section'])
      assert offset==row['file_offset'] and digest(blob[offset:offset+row['size']])==row['range_sha256']
      cases=[]
      for scenario in ('empty','marker','send','sendFail','read','retry','errors','changed','outgoingOnly'):
        u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,0x2000000)
        for segment in elf.iter_segments():
          if segment['p_type']=='PT_LOAD':u.mem_write(segment['p_vaddr'],segment.data())
        obj,item1,item2,event1,event2,backing,vt,itemvt,stack,stop=[0x3000000+i*0x1000 for i in range(10)]
        u.mem_map(obj,0xa000)
        def put(a,v):u.mem_write(a,struct.pack('<I',v&0xffffffff))
        def word(a):return struct.unpack('<I',u.mem_read(a,4))[0]
        adapter=addresses['_ZZN4Core8Portable15StaticSingletonIN8Presonus2UC14AdapterHandlerEE8instanceEvE11theInstance'];put(obj+0x30,adapter)
        u.mem_write(adapter+0x130,bytes([int(scenario=='changed')]))
        put(obj,vt);put(vt+4,stop+4);put(itemvt+4,stop+8);put(itemvt+8,stop+12)
        for item,event in ((item1,event1),(item2,event2)):put(item,itemvt);put(event,20047);put(event+4,16)
        enabled=scenario!='empty';u.mem_write(obj+0xac,bytes([int(enabled)]));u.mem_write(obj+0xe0,bytes([int(enabled)]));u.mem_write(obj+0xf8,bytes([int(scenario=='marker')]));u.mem_write(obj+0xf9,bytes([int(scenario=='retry')]))
        put(obj+0x80,1);put(obj+0x7c,backing);put(backing,0x3100000)
        put(obj+0xb4,1);put(obj+0xb0,backing+4);put(backing+4,0x3101000)
        put(obj+0x38,2);u.mem_write(obj+0x40,bytes([239,32,4,2]));u.mem_map(0x3100000,0x2000)
        queue=[item1,item2] if scenario=='sendFail' else [item1] if scenario=='send' else []
        initialQueue=len(queue);deleted=[];reads=0;attempts=0;joins=0;closes=0;binds=0;remainingRead=int(scenario in ('read','outgoingOnly'));events=[];instructions=[]
        outgoingOnly=scenario in ('marker','send','sendFail','outgoingOnly')
        u.reg_write(UC_ARM_REG_R0,obj);u.reg_write(UC_ARM_REG_R1,int(outgoingOnly));u.reg_write(UC_ARM_REG_SP,stack);u.reg_write(UC_ARM_REG_LR,stop)
        def hook(cpu,pc,width,_):
          nonlocal reads,attempts,joins,closes,binds,remainingRead
          if row['address']<=pc<row['address']+row['size']:instructions.append(pc);return
          a,b,c,d=[cpu.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)];name=names.get(pc,'')
          if pc==stop+4:
            assert a==obj and word(b)==20047
            queue.append(item1)
            cpu.reg_write(UC_ARM_REG_R0,1)
          elif pc==stop+8:
            assert a in (item1,item2) and a not in deleted
            deleted.append(a);u.mem_unmap(a,0x1000)
          elif pc==stop+12:cpu.reg_write(UC_ARM_REG_R0,event1 if a==item1 else event2)
          elif name=='_ZN8Presonus2UC10EventQueue13retrieveEventEv':assert a==obj+12;cpu.reg_write(UC_ARM_REG_R0,queue.pop(0) if queue else 0)
          elif name=='_ZN8Presonus2UC19MulticastConnection6sendToERKN4Core7Sockets9IPAddressERKNS0_5EventE':
            attempts+=1;events.append(word(c));cpu.reg_write(UC_ARM_REG_R0,int(scenario!='sendFail'))
          elif name=='_ZNK4Core7Sockets10CoreSocket10isReadableEi':cpu.reg_write(UC_ARM_REG_R0,int(remainingRead>0))
          elif name=='_ZN8Presonus2UC19MulticastConnection9readEventEPN4Core7Sockets10CoreSocketE':reads+=1;remainingRead-=1;cpu.reg_write(UC_ARM_REG_R0,1)
          elif name=='_ZN8Presonus2UC12SocketBundle10isAnyErrorEi':cpu.reg_write(UC_ARM_REG_R0,int(scenario=='errors'))
          elif name in ('_ZN8Presonus2UC19MulticastConnection18makeUnicastSocketsEb','_ZN8Presonus2UC19MulticastConnection20makeMulticastSocketsEb'):
            multicast='20makeMulticast' in name
            if b:binds+=1;joins+=int(multicast)
            else:closes+=1
          elif name=='_ZN4Core15GetAbsoluteTimeEv':cpu.reg_write(UC_ARM_REG_R0,(10000*1000000)&0xffffffff);cpu.reg_write(UC_ARM_REG_R1,(10000*1000000)>>32)
          elif name=='__aeabi_ldivmod':
            value=((b<<32)|a)//((d<<32)|c);cpu.reg_write(UC_ARM_REG_R0,value&0xffffffff);cpu.reg_write(UC_ARM_REG_R1,value>>32)
          elif name=='_ZN4Core7Sockets10CoreSocket9setOptionEii':assert b==102;joins+=1;cpu.reg_write(UC_ARM_REG_R0,1)
          elif name=='_ZN8Presonus2UC19MulticastConnection24setMulticastGroupPendingEb':u.mem_write(obj+0xf9,bytes([b]));put(obj+0x100,0);put(obj+0x104,0)
          elif name=='UCReportMessage':pass
          else:raise AssertionError(('forbidden process effect',scenario,hex(pc),name))
          cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
        u.hook_add(UC_HOOK_CODE,hook);u.emu_start(row['address'],stop,count=2000)
        assert u.reg_read(UC_ARM_REG_PC)==stop
        observed=dict(reset=int.from_bytes(u.mem_read(obj+0xf8,1),'little'),remaining=len(queue),deleted=len(deleted),read_calls=reads,send_attempts=attempts,joins=joins,closes=closes,binds=binds,pending=int.from_bytes(u.mem_read(obj+0xf9,1),'little'))
        cases.append(dict(scenario=scenario,observed=observed,events=events,instructions=instructions))
      results.append(dict(task_id=context['task']['id'],original=row,cases=cases))
    return results
