"""Finite exact-three local symbol route. No build/link/test execution or global waiver."""
import hashlib,json,io,re
from pathlib import Path
from elftools.elf.elffile import ELFFile
BASE='_ZZN8Presonus7Surface23FirmwareUpdateComponent8doUpdateEvEN11UpgradeTask'
EXACT=frozenset(BASE+v+'Ev' for v in ['D0','D1','D2'])
OWNER='uc-library/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp'
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ref(p,root):return dict(path=str(Path(p).relative_to(root)),sha256=digest(p))
def members(path,name):
 data=Path(path).read_bytes();assert data[:8]==b'!<arch>\n';offset=8;strings=b'';out=[]
 while offset<len(data):
  hdr=data[offset:offset+60];assert len(hdr)==60 and hdr[58:]==b'`\n';size=int(hdr[48:58]);start=offset+60;body=data[start:start+size];raw=hdr[:16].decode().strip();member=raw.rstrip('/')
  if raw=='//':strings=body
  elif raw.startswith('/') and raw[1:].isdigit():member=strings[int(raw[1:]):].split(b'/\n',1)[0].decode()
  if member==name:out.append(dict(header_offset=offset,payload_offset=start,size=size,sha256=hashlib.sha256(body).hexdigest(),body=body))
  offset=start+size+(size%2)
 assert offset==len(data);return out

def verify(repo,build,prefix,target,missing,groups,run,receipt_bundle):
 assert target in ('presonus_uc','presonus_cs18_components') and set(missing)==EXACT,(target,missing)
 prior=Path(receipt_bundle).resolve();assert prior.is_relative_to(repo);assert (prior/'COMPLETED.json').is_file();results=json.loads((prior/'ROLE-RESULTS.json').read_text());completed=json.loads((prior/'COMPLETED.json').read_text());assert completed['passed'] is True
 def bound(r):
  p=repo/r['path'];assert digest(p)==r['sha256'],p;return p
 receipts=[];installed=prefix/'lib'/('lib'+target+'.a');current_role=prefix/'lib/libpresonus_cs18_components.a';assert digest(current_role)==digest(build/current_role.name)
 compile_rows=json.loads((build/'compile_commands.json').read_text());owner_rows=[x for x in compile_rows if Path(x['file']).resolve()==repo/OWNER];assert len(owner_rows)==1
 flags=owner_rows[0].get('command',' '.join(owner_rows[0].get('arguments',[])));assert 'CMakeFiles/presonus_cs18_objects.dir' in flags and OWNER.removeprefix('uc-library/') in groups['cs18']
 source=repo/OWNER;obj=build/'CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp.o';assert (Path(owner_rows[0]['directory'])/owner_rows[0]['output']).resolve()==obj.resolve()
 obj_bytes=obj.read_bytes();ef=ELFFile(io.BytesIO(obj_bytes));table=ef.get_section_by_name('.symtab');assert table is not None;syms={s.name:s for s in table.iter_symbols() if s.name in EXACT};assert set(syms)==EXACT
 for n,s in syms.items():assert s['st_info']['bind']=='STB_LOCAL' and s['st_info']['type']=='STT_FUNC' and isinstance(s['st_shndx'],int) and s['st_size']>0,(n,s.entry)
 assert syms[BASE+'D1Ev']['st_value']==syms[BASE+'D2Ev']['st_value'] and syms[BASE+'D1Ev']['st_shndx']==syms[BASE+'D2Ev']['st_shndx']
 occurrences=members(installed,obj.name);matched=[x for x in occurrences if x['sha256']==digest(obj)];assert len(matched)==1
 for n in sorted(EXACT):
  entries=[r for r in results if r['role']=='client' and any(o['mangled']==n for o in r['originals'])];assert len(entries)==1;entry=entries[0];assert entry['status']=='role_pass';rp=bound(entry['receipt']);r=json.loads(rp.read_text());oldarchive=bound(r['archive']);assert digest(oldarchive)==digest(current_role), 'Actual role archive changed: rerun installed role proof'
  for x in r['actual_runtime_archive_objects']:
   bound(x['source']);bound(x['object']);xs=members(current_role,x['member']);assert sum(z['sha256']==x['object']['sha256'] for z in xs)==1
  owning=[x for x in r['actual_runtime_archive_objects'] if x['source']['path']==OWNER];assert len(owning)==1 and owning[0]['object']['sha256']==digest(obj) and owning[0]['source']['sha256']==digest(source)
  for k in ['map','exe','body_dso']:bound(r[k])
  for k in ['wrapper','map','receipt','body','exe']:bound(r['strict_local_runtime'][k])
  runtime=json.loads(bound(r['strict_local_runtime']['receipt']).read_text());assert runtime['passed'] is True and runtime['before_and_after_each_subprocess_verified'] is True
  for path,h in runtime['binary_hashes'].items():assert digest(path)==h
  assert digest(runtime['checker'])==runtime['checker_sha256']
  local=rp.parent/'LOCAL-ENTRY.json';ld=json.loads(local.read_text());assert ld['original']==n
  assert ld['complete_base_destructor_alias']['D1']==ld['complete_base_destructor_alias']['D2']
  assert {x['mangled'] for x in ld['slots']} >= {BASE+'D0Ev',BASE+'D1Ev'}
  mapping=bound(r['map']).read_text();assert str(oldarchive)+'('+obj.name+')' in mapping
  receipts.append(dict(original=n,role='client',actual_prior_role_receipt=entry['receipt'],actual_prior_local_entry=ref(local,repo),actual_runtime_receipt=r['strict_local_runtime']['receipt'],archive_binding='Current installed CS18 archive is byte-identical to actual previously linked/executed role archive; no current execution claimed.'))
 out=dict(passed=True,scope='Only exact three local UpgradeTask D0/D1/D2, unchanged actual installed-role proof reused; no global/local symbol whitelist.',archive=ref(installed,repo),actual_role_archive=ref(current_role,repo),owning_source=ref(source,repo),owning_object=ref(obj,repo),compile_commands=ref(build/'compile_commands.json',repo),compile_identity=owner_rows[0],local_symbols={n:dict(value=int(s['st_value']),size=int(s['st_size']),section=s['st_shndx'],binding=s['st_info']['bind']) for n,s in syms.items()},same_basename_occurrences=[{k:v for k,v in x.items() if k!='body'} for x in occurrences],matched_complete_member_count=len(matched),prior_executed_receipts=receipts,new_runtime_execution_claimed=False,new_ARM_ABI_credit=False)
 return out
