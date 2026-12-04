"""Finite exact5 RM Mixer local destructor route; no execution inside audits.
Original LOCAL2 retain local binding. Original GLOBAL3 use explicit portable-local
visibility adaptation, never original export/ABI equivalence. Root must integrate
this as a separate exact route without changing UpgradeTask3 proof provenance.
"""
import hashlib,json,pathlib
PRESET='_ZZN8Presonus5Mixer18MixerComponentBase10savePresetERKN4Core8Portable8FileNameEPKcNS2_11ConstStringEEN24StorageCompletionHandlerD1Ev'
SCENE='_ZZN8Presonus5Mixer18MixerComponentBase9saveSceneERKN4Core8Portable8FileNameEPKcbEN'
NATIVE_LOCAL=frozenset([PRESET,SCENE+'17CompletionHandlerD1Ev'])
NATIVE_GLOBAL=frozenset(SCENE+'13SaveSceneTask'+v+'Ev' for v in ['D0','D1','D2'])
EXACT=NATIVE_LOCAL|NATIVE_GLOBAL
ELF='9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07'
OWNER='uc-library/src/Presonus/Mixer/MixerComponentBase.cpp'
def digest(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def verify(repo,build,prefix,target,missing,groups,run,receipt_bundle):
 from local_symbol_evidence.upgrade_task_binding import members
 R=pathlib.Path(repo).resolve();B=pathlib.Path(build).resolve();P=pathlib.Path(prefix).resolve()
 assert target in ('presonus_uc','presonus_rm_components') and set(missing)==EXACT,(target,missing)
 assert OWNER.removeprefix('uc-library/') in groups['rm']
 O=pathlib.Path(receipt_bundle).resolve();assert O.is_relative_to(R);result=json.loads((O/'RESULT.json').read_text())
 assert result['passed'] is True and result['scope']=='actual-installed-role-proof'
 assert set(result['exact_names'])==EXACT and set(result['nativeLOCAL2'])==NATIVE_LOCAL and set(result['nativeGLOBAL3_source_portLOCAL'])==NATIVE_GLOBAL
 assert result['original_export_equivalence'] is False and result['readiness_admitted'] is False
 assert digest(result['compiler']['path'])==result['compiler']['sha256']
 assert result['ARM_ABI_or_hardware_claim'] is False and result['historical_native_observation_count']==20
 for path,h in result['bindings'].items():
  p=pathlib.Path(path);p=p if p.is_absolute() else R/p;assert digest(p)==h,p
 def bound(r):
  p=R/r['path'];assert p.resolve().is_relative_to(R) and digest(p)==r['sha256'],p;return p
 bound(result['producer']);command_file=bound(result['commands']);commands=json.loads(command_file.read_text());assert len(commands)==20 and all(c['returncode']==0 for c in commands)
 for command in commands:bound(command['log'])
 for historical in result['historical_native']:bound(historical)
 originals={x['mangled']:x for x in result['originals']};assert set(originals)==EXACT
 for n,t in originals.items():assert t['original_elf_sha256']==ELF and t['original_binding']==('STB_LOCAL' if n in NATIVE_LOCAL else 'STB_GLOBAL')
 for t in originals.values():
  n=t['native_range'];p=R/n['path'];assert digest(p)==n['sha256'];body=p.read_bytes()[n['file_offset']:n['file_offset']+n['size']];assert hashlib.sha256(body).hexdigest()==n['range_sha256']
 assert result['native_D1_D2_ranges_distinct'] is True and result['portable_D1_D2_alias_recorded'] is True
 roles={x['target']:x for x in result['roles']};assert set(roles)=={'presonus_uc','presonus_rm_components'}
 obj=bound(result['production_object']);rows=json.loads((B/'compile_commands.json').read_text());own=[x for x in rows if pathlib.Path(x['file']).resolve()==R/OWNER];assert len(own)==1 and own[0]==result['production_owner_compile'];assert (pathlib.Path(own[0]['directory'])/own[0]['output']).resolve()==obj.resolve()
 for role,receipt in roles.items():
  archive=bound(receipt['archive']);assert archive==P/'lib'/('lib'+role+'.a') and digest(archive)==digest(B/archive.name)
  assert receipt['installed_role_execution'] is True
  member=receipt['actual_owning_member'];assert bound(member['object'])==obj and bound(member['source'])==R/OWNER
  found=members(archive,obj.name);assert sum(x['sha256']==digest(obj) for x in found)==1
  executions=receipt['executions'];ordinary=[x for x in executions if x['probe']=='Replay'];queue=[x for x in executions if x['probe']=='QueueReplay'];assert {x['original'] for x in ordinary}==EXACT and len(ordinary)==5 and len(queue)==1
  for e in ordinary:
   assert e['observation']['target_executed'] is True and e['observation']['delete_during_variant']==int(e['original'].endswith('D0Ev'))
   assert e['typed_receiver']==('Core::Portable::BackgroundTask*' if e['original'] in NATIVE_GLOBAL else 'Core::Portable::FileIOCompletionHandler*')
  assert queue[0]['original']==SCENE+'13SaveSceneTaskD0Ev' and queue[0]['observation']['production_queue'] is True and queue[0]['observation']['task_actual_frees']==1
  products={x['probe']:x for x in receipt['products']};assert set(products)=={'Replay','QueueReplay'}
  for product in products.values():
   for k in ['source','object','executable','map']:bound(product[k])
   assert str(archive)+'('+obj.name+')' in bound(product['map']).read_text()
   assert set(product['exact_entries'])==EXACT and all(x['binding']=='STB_LOCAL' for x in product['exact_entries'].values())
   for path,h in product['dependencies'].items():assert digest(path)==h,path
 for s in result['production_symbols'].values():assert s['binding']=='STB_LOCAL'
 return {'passed':True,'exact_names':sorted(EXACT),'original_local_compatible':sorted(NATIVE_LOCAL),'explicit_original_global_to_portable_local_source_adaptation':sorted(NATIVE_GLOBAL),'target':target,'scope':'Finite exact5 existing C++ local-class destructor names; production-owned entry and actual installed UC/RM execution; no export/ABI/global-policy equivalence.','receipt':{'path':str((O/'RESULT.json').relative_to(R)),'sha256':digest(O/'RESULT.json')},'new_execution_claimed':False,'original_export_equivalence':False}
