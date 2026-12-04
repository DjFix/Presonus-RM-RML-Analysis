"""Assemble exact new24 fragments after reviewed terminal Linux gates; never admit.
Uses actual canonical compile bindings and compact source-map schema.
"""
import argparse,datetime,hashlib,io,json,re,shlex,subprocess,sys
from pathlib import Path
R=next(p for p in Path(__file__).resolve().parents if (p/'uc-library/tools/recovery/canonical_compile_bindings.py').is_file());L=R/'uc-library';B=R/'temp/core-upstream/root-integration-01';O=Path(__file__).resolve().parent
sys.dont_write_bytecode=True;sys.path.insert(0,str(L/'tools/recovery'));import canonical_compile_bindings as canonical
from elftools.elf.elffile import ELFFile
from source_map_fragments import compact_document
if not __debug__: raise RuntimeError("Assembler guards require Python assertions enabled")
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def symbols(path):
 return {x.split()[-1]:x.split()[0] for x in subprocess.check_output(['nm','--defined-only',str(path)],text=True).splitlines() if len(x.split())>=3}
def actual_entry_domain(entry):
 assert entry.get('actual_intersection_reviewed') is True,'Actual native/host intersection requires explicit review'
 domain=entry.get('actual_intersection_domain');assert isinstance(domain,str) and domain.strip(),'Nonempty actual intersection domain required'
 return domain

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--integration-evidence',required=True,type=Path);p.add_argument('--installed-prefix',required=True,type=Path);p.add_argument('--entry-review',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--plan',type=Path,default=R/'evidence/recovery/2026-12-04/next24-proof-plan/PLAN24.json');a=p.parse_args()
 plan=read(a.plan);assert plan['state']=='PLAN_ONLY_NOT_EXECUTED_NOT_ADMITTED'
 assert plan['identity_count']==24 and plan['partition']=={'ready_bounded_portable':21,'declaration_pending':1,'ready_bounded_provider_source_port':2}
 assert sha(R/plan['application']['path'])==plan['application']['sha256']
 application=read(R/plan['application']['path']);assert [r['original'] for r in plan['records']]==application['originals']
 review=read(a.entry_review);assert review['plan_sha256']==sha(a.plan) and review['reviewed'] is True
 a.expected_suites=review['expected_suites'];assert type(a.expected_suites) is int and a.expected_suites>0
 entries={(x['original_elf_sha256'],x['mangled']):x for x in review['records']}
 assert len(entries)==len(review['records'])==24 and set(entries)=={(r['original']['elf_sha256'],r['original']['mangled']) for r in plan['records']}
 rows=[]
 for r in plan['records']:
  o=r['original'];er=entries[(o['elf_sha256'],o['mangled'])];family=plan['families'][r['family_ref']];href=family['handoff_ref']
  assert sha(R/href['path'])==href['sha256'];h=read(R/href['path'])
  assert any(x['elf_sha256']==o['elf_sha256'] and x['mangled']==o['mangled'] for x in h['originals'])
  assert er['intended_admission']==o['intended_admission']
  required_class='pending' if o['intended_admission']=='declaration_pending' else 'ready'
  assert er['classification']==required_class,'Exact partition must not be silently promoted/demoted'
  if required_class=='pending': assert er.get('declaration_uncertainties'),'Unresolved ordinary return must remain explicit'
  if o['intended_admission']=='ready_bounded_provider_source_port':assert er['source_port_reviewed'] is True and er['native_equivalence_claimed'] is False
  assert er['local_acceptance'],'Actual Root local acceptance references required'
  assert er['native_expected'] and er['native_expected_provenance']
  rows.append(dict(original=o,transition='new',forced_pending_behavior_gap=False,classification_candidate=required_class,native_expected=er['native_expected'],native_expected_provenance=er['native_expected_provenance'],canonical_tests=[dict(name=family['test'])],handoff_domain=h['validation_domain'],limitations=h['limitations'],handoff=href['path'],handoff_sha256=href['sha256'],local_acceptance=er['local_acceptance']))
 scope={'required_final_input_reviews':[plan['application']['path'],str(a.plan.relative_to(R)) if a.plan.is_absolute() else str(a.plan),'uc-library/cmake/ProductionSourceGroups.cmake','uc-library/CMakeLists.txt','uc-library/tests/recovery/next19_independent/BINDINGS.json','uc-library/tests/recovery/next22_mainlcd/BINDINGS.json','uc-library/tests/recovery/next24_color/BINDINGS.json']}
 assert {item['path'] for item in review['final_input_reviews']}>=set(scope['required_final_input_reviews'])
 for item in review['final_input_reviews']:assert sha(R/item['path'])==item['sha256']
 E=a.integration_evidence.resolve();I=a.installed_prefix.resolve();out=a.output.resolve();assert E.is_relative_to(R/'evidence/recovery') and I.is_relative_to(R/'temp') and out.is_relative_to(L/'validation') and not out.exists()
 # No canonical object/archive access before actual verified completion + union gates.
 assert review['integration_completion']['path']==str((E/'COMPLETED.json').relative_to(R)) and review['integration_completion']['sha256']==sha(E/'COMPLETED.json')
 done=read(E/'COMPLETED.json');assert done['passed'] is True and done['platform']=='linux' and done['test_suites']==a.expected_suites
 from reviewed_phase_chain import completion_commands, inherited_phase_provenance
 phase_inputs={}
 def phase_bind(path,expected=None):
  path=Path(path);path=path if path.is_absolute() else R/path;path=path.resolve();digest=sha(path);assert expected is None or digest==expected;phase_inputs[str(path)]=digest;return path
 commands=completion_commands(R,E,done,phase_bind);assert all(x['returncode']==0 for x in commands);assert sha(R/done['producer']['path'])==done['producer']['sha256']
 labels={x['label']:x for x in done['commands']};assert len(labels)==len(done['commands'])
 union_mode=done.get('test_result_mode')=='bounded_failed_test_resume';required={'inventory','archive-bindings','tests','seal','install','role-audit','installed-audit'}
 assert required<=set(labels)
 if a.expected_suites==2107:
  assert {'local-symbol-role','local-symbol-mixer-role','local-symbol-provider-manifest'}<=set(labels),'Exact2107 requires UpgradeTask3 plus finite local5 installed-role tail'
  assert '--force-fresh-role' in labels['local-symbol-role']['argv']
 integration=read(L/'validation/integration.json');assert integration==read(L/'validation/integration-linux.json');assert integration['ctest_passed'] is True and integration['test_suites']==a.expected_suites
 def repo_path(value):
  p=Path(value);p=p if p.is_absolute() else R/p;p=p.resolve();assert p.is_relative_to(R);return p
 runs={};selection={};union_provenance=None
 if union_mode:
  assert a.expected_suites==2107
  if done.get('mode')!='reviewed_phase_chain_successor':assert done['producer']['path']=='uc-library/tools/recovery/linux15_guard_resume.py'
  import linux15_guard_resume as resume
  checked=resume.verify_union(R,done['test_union']);union_doc=resume.load(R,done['test_union']);union_review=resume.load(R,union_doc['review'])
  assert resume.expected_run_suites(union_review)==2107 and integration['test_result_mode']=='bounded_failed_test_resume'
  assert integration['test_union']==done['test_union'] and integration['files']==checked['files'] and checked['test_suites']==2107
  assert union_review['current_inventory']['path']==str((E/'inventory.log').relative_to(R)) or resume.inventory(resume.load(R,union_review['current_inventory']))==resume.inventory(read(E/'inventory.log'))
  original_phases={p['label']:p for p in resume.load(R,union_review['original_commands'])};retry_phases=resume.load(R,union_review['retry_commands'])
  assert len(retry_phases)==1 and original_phases['tests']['returncode']!=0 and retry_phases[0]['returncode']==0
  original_detail=union_review['original_last_test_log'];retry_detail=retry_phases[0]['last_test_log']
  runs={
   'original':dict(phase=original_phases['tests'],log=repo_path(union_review['original_tests']['path']),log_sha256=union_review['original_tests']['sha256'],detail=repo_path(original_detail['path']),detail_sha256=original_detail['sha256']),
   'retry':dict(phase=retry_phases[0],log=repo_path(union_review['retry_tests']['path']),log_sha256=union_review['retry_tests']['sha256'],detail=repo_path(retry_detail['path']),detail_sha256=retry_detail['sha256'])}
  if 'partial_retry' in union_review:
   partial=union_review['partial_retry'];first_commands=resume.load(R,partial['commands']);first_tests=[row for row in first_commands if row['label']=='tests'];assert len(first_tests)==1 and first_tests[0]['returncode']!=0
   runs['partial_retry']=dict(phase=first_tests[0],log=repo_path(partial['tests']['path']),log_sha256=partial['tests']['sha256'],detail=repo_path(partial['last_test_log']['path']),detail_sha256=partial['last_test_log']['sha256'])
  selection={row['name']:row for row in checked['selection']};assert len(selection)==2107 and all(row['run'] in runs for row in selection.values())
  union_provenance=dict(mode='verified_original_failed_full2107_plus_bounded_retry',completion=review['integration_completion'],test_union=done['test_union'],approved_review=union_doc['approved_review'],executed_review=union_doc['review'],scope='Every2107 name is selected once from its actual passed original/first32/final2 block; original and first-retry failures remain raw. Fresh installed-role tail required.')
 else:
  assert done['producer']['path']=='uc-library/tools/recovery/validate_linux_integration.py' and {'configure','capture','build'}<=set(labels)
  assert repo_path(integration['test_log'])==E/'tests.log' and sha(E/'tests.log')==integration['test_log_sha256']
  runs={'full':dict(phase=labels['tests'],log=E/'tests.log',log_sha256=integration['test_log_sha256'],detail=E/'LastTest-preserved.log')}
  selection={}
  union_provenance=dict(mode='actual_successful_full_ctest',completion=review['integration_completion'],test_log=dict(path=str((E/'tests.log').relative_to(R)),sha256=sha(E/'tests.log')),scope='Actual fresh full invocation and detailed per-test command/pass blocks. No previous failed run converted to success.')
 inherited=inherited_phase_provenance(R,E,done,labels,phase_bind)
 if inherited:union_provenance['phase_provenance']=inherited
 install=labels['install']['argv'];assert Path(install[install.index('--prefix')+1]).resolve()==I
 for name,h in read(E/'source-snapshot.json').items():assert sha(L/name)==h
 for name,h in integration['files'].items():assert sha(L/name)==h
 fmt=read(L/'validation/formatting.json');assert fmt['format_check_passed'] is True
 for name,h in fmt['files'].items():assert sha(L/name)==h
 role_ref=json.loads((E/'role-audit.log').read_text().splitlines()[-1]);assert role_ref['passed'] is True;role_path=L/role_ref['proof'];assert sha(role_path)==role_ref['sha256'];role=read(role_path);assert role['production_cpp_compiled_once'] is True and role['relocated_role_consumers_passed'] is True;assert role['integration_sha256']==sha(L/'validation/integration.json') and role['compile_commands_sha256']==sha(B/'compile_commands.json')
 installed=read(E/'installed-audit.json');assert all(installed[k] is True for k in ['header_set_matches','compiled_mangles_matched','provider_sdk_matches'])
 archive=read(E/'archive-bindings.json');assert archive['passed'] and not archive['errors']
 for x in archive['files']:assert sha(x['path'])==x['actual_sha256']
 tests={t['name']:t for t in read(E/'inventory.log')['tests']};assert len(tests)==a.expected_suites
 if union_mode:
  assert set(selection)==set(tests)
  run_results={key:resume.results(row['log'].read_text(),set(tests) if key=='original' else (set(resume.load(R,union_review['partial_retry']['approved_review'])['rerun_names']) if key=='partial_retry' else set(checked['rerun_names']))) for key,row in runs.items()}
  passed={name for name,row in selection.items() if run_results[row['run']][name]['passed']};assert passed==set(tests)
 else:
  passed=set(re.findall(r'Test\s+#\d+:\s+(\S+)\s+\.{2,}\s+Passed',(E/'tests.log').read_text()));assert set(tests)<=passed
 cache={};elfcache={};all_inputs=dict(phase_inputs);functions=[];bindings=[];ranges=[]
 def bind(path,expected=None):
  path=Path(path).resolve();h=sha(path);assert expected is None or h==expected;all_inputs[str(path)]=h;return h
 def window(phase):
  start=datetime.datetime.fromisoformat(phase['start_utc']).timestamp()
  end=datetime.datetime.fromisoformat(phase['end_utc']).timestamp() if phase.get('end_utc') else start+phase['wall_seconds']
  assert end>=start;return start,end
 def captured(name):
  assert name in tests and name in passed
  run=selection[name]['run'] if union_mode else 'full';last_path=runs[run]['detail'];bind(last_path,runs[run].get('detail_sha256'));last=last_path.read_text();blocks=[x for x in re.split(r'(?m)(?=^\d+/\d+ Testing: )',last) if re.match(r'^\d+/\d+ Testing: '+re.escape(name)+r'\n',x)];assert len(blocks)==1 and 'Test Passed.' in blocks[0] and 'Test Failed.' not in blocks[0];argv=shlex.split(next(x[len('Command: '):] for x in blocks[0].splitlines() if x.startswith('Command: ')));assert argv==tests[name]['command'];return argv,dict(run=run,passed_block=blocks[0],source_log=str(last_path.relative_to(R))),window(runs[run]['phase'])
 for row in rows:
  o=row['original'];key=(o['elf_sha256'],o['mangled']);er=entries[key];domain=actual_entry_domain(er);assert er['exact_entry_reviewed'] is True and er['declaration_reviewed'] is True and er['classification'] in ['ready','pending'];assert er['route']['kind'] in ['direct_transfer','direct_alias_transfer','typed_vtable_slot','checked_canonical_replay']
  assert row['transition']=='new'

  if er['classification']=='ready' and row['classification_candidate']=='pending':assert er.get('independent_declaration_evidence'),'Unencoded original return requires independent declaration evidence'
  body=er['production_body'];assert set(body)>={'source','object'};obj=repo_path(body['object']);source=body['source'];assert repo_path(source).is_relative_to(L/'src') and obj.is_relative_to(B);assert o['mangled'] in symbols(obj);assert str(Path(source).relative_to('uc-library')) in fmt['files']
  # Verify expected original bytes from preexisting sealed/native anchors.
  n=row['native_expected'];prov=row['native_expected_provenance']
  if 'targets' in prov:bind(R/prov['targets'],prov['targets_sha256']);bind(R/prov['packet_manifest'],prov['packet_manifest_sha256'])
  else:bind(R/prov['path'],prov['sha256'])
  if o['elf_sha256'] not in elfcache:
   raw=(R/n['path']).read_bytes();assert hashlib.sha256(raw).hexdigest()==o['elf_sha256'];elfcache[o['elf_sha256']]=(raw,ELFFile(io.BytesIO(raw)));bind(R/n['path'],o['elf_sha256'])
  raw,elf=elfcache[o['elf_sha256']];matches=[s for s in elf.get_section_by_name('.symtab').get_symbol_by_name(o['mangled']) if s['st_value']==o['address'] and s['st_size']==o['size']];assert len(matches)==1;sec=elf.get_section(matches[0]['st_shndx']);offset=sec['sh_offset']+o['address']-sec['sh_addr'];assert sec.name==o['section'] and offset==n['file_offset'] and hashlib.sha256(raw[offset:offset+o['size']]).hexdigest()==n['range_sha256'];ranges.append(dict(original=o,expected=n,provenance=prov,actual_range_verified=True))
  allowed={t['name'] for t in row['canonical_tests']};assert er['canonical_test'] in allowed;argv,block,(start,end)=captured(er['canonical_test']);exe=Path(er['executable']);exe=exe if exe.is_absolute() else R/exe;assert str(exe) in argv;assert o['mangled'] in symbols(exe)
  assert er.get('typed_receiver_and_argument_provenance') and er.get('actual_lifecycle_or_behavior_domain') and er['evidence'],'Every selected route needs bounded typed receiver/argument/behavior evidence'
  for ref in er['evidence']:
   q=R/ref['path'];bind(q,ref['sha256'])
   if ref.get('actual_per_run_receipt'):assert start<=q.stat().st_mtime<=end,'Canonical receipt not from final whole-test phase'
  runtime=[ref for ref in er['evidence'] if ref.get('actual_per_run_receipt')]
  assert runtime,'Fresh actual replay receipt required for every identity'
  for ref in runtime:
   receipt=read(R/ref['path'])
   if o['intended_admission']=='ready_bounded_provider_source_port':
    flags_receipts=receipt['actual_assertion_flags'];assert len(flags_receipts)==2
    assert any(Path(item['executable']).resolve()==exe.resolve() and item['sha256']==sha(exe) for item in flags_receipts)
    for item in flags_receipts:
     assert item['effective_assertion_flags'] and item['effective_assertion_flags'][-1]=='-UNDEBUG'
     assert item['compile_entry'] in read(B/'compile_commands.json')
   else:
    assert receipt.get('executable_sha256')==sha(exe),'Receipt executable mismatch'
    assert receipt.get('assertions',{}).get('active') is True,'Actual assertion-enabled receipt required'
   assert all(cmd.get('returncode')==0 for cmd in receipt.get('commands',[]))
  for ref in er['replay_compile_entries']:
   bind(R/ref['path'],ref['sha256']);entry=read(R/ref['path']);flags=canonical.arguments(entry)
   effective=[flag for flag in flags if flag.startswith(('-DNDEBUG','-UNDEBUG'))]
   assert effective and effective[-1]=='-UNDEBUG','Replay assertions disabled'
   table=read(B/'compile_commands.json');assert entry in table,'Actual canonical replay compile entry required'
  assert er['replay_compile_entries'],'Every asserting replay driver must bind its actual compile entry'
  route=er['route']
  if route['kind'] in ['direct_transfer','direct_alias_transfer']:
   caller=R/route['caller_object'];bind(caller,route['caller_object_sha256']);text=subprocess.check_output(['objdump','-dr',str(caller)],text=True);target=route.get('alias_symbol',o['mangled']);lines=text.splitlines();assert any(i and re.search(r'R_\S+\s+'+re.escape(target)+r'(?:[+-]0x[0-9a-f]+)?\s*$',line) and re.search(r'\b(call|jmp)\b',lines[i-1]) for i,line in enumerate(lines))
   if target!=o['mangled']:table=symbols(exe);assert table[target]==table[o['mangled']]
  else:assert er.get('typed_receiver_and_argument_provenance') and er.get('actual_lifecycle_or_behavior_domain') and er.get('evidence'),'Typed/checked route requires actual receiver/argument and bounded behavior review, not emitted symbol presence'
  ck=(source,str(exe))
  if ck not in cache:cache[ck]=canonical.bind(R,obj,source,exe_path=exe)
  binding=cache[ck]
  for item in binding['objects']:
   entry=item['compile_entry'];directory=Path(entry['directory']);object_path=R/item['object']['path'];dep=R/item['depfile']['path'];bind(dep,item['depfile']['sha256']);bind(object_path,item['object']['sha256'])
   for dependency in canonical.make_dependencies(dep,directory,object_path,target_directory=B):bind(dependency)
  for item in binding['link']['archives']:bind(R/item['path'] if not Path(item['path']).is_absolute() else item['path'],item['sha256'])
  bindings.append(dict(original=o,canonical_binding=binding,actual_ctest=dict(name=er['canonical_test'],argv=argv,passed_block=block),entry_review=er))
  # Installed original-role archive must contain this same production object.
  role_name='libpresonus_cs18_components.a' if o['role']=='client' else 'libpresonus_rm_components.a';archives=list(I.rglob(role_name));assert len(archives)==1 and canonical.archive_contains(archives[0],sha(obj),obj.name);assert o['mangled'] in symbols(archives[0]);bind(archives[0])
  sources={p.removeprefix('uc-library/'):h for p,h in binding['files'].items() if p.startswith('uc-library/')};repository={p:h for p,h in binding['files'].items() if p.startswith('third_party/ccl-framework/core/')};assert repository,'Actual pinned Core closure required';sources['cmake/ProductionSourceGroups.cmake']=sha(L/'cmake/ProductionSourceGroups.cmake')
  functions.append(dict(admission_scope=o['intended_admission'],original_elf_sha256=o['elf_sha256'],mangled=o['mangled'],original_address=o['address'],original_size=o['size'],cpp_compiled=True,mangling_namespace_checked=True,portable_ready=er['classification']=='ready',original_function_verified=False,hardware_verified=False,domain=domain,validation_domain=domain,historical_handoff_domain=row['handoff_domain'],limitations=row['limitations'],declaration_uncertainties=er.get('declaration_uncertainties',[]),sources=sources,repository_sources=repository,canonical_tests=sorted(allowed),transition=row['transition'],local_handoff=row['handoff'],local_handoff_sha256=row['handoff_sha256']))
 for r in rows:
  bind(R/r['handoff'],r['handoff_sha256'])
  for acceptance in r['local_acceptance']:receipt=read(R/acceptance['path']);assert receipt['local_acceptance_passed'] and receipt['handoff_sha256']==r['handoff_sha256'];bind(R/acceptance['path'],acceptance['sha256'])
 if union_mode and 'partial_retry' in union_review:
  for key in ('approved_review','commands','tests','last_test_log','preflight','launcher','launcher_argv','operator'):ref=union_review['partial_retry'][key];bind(R/ref['path'],ref['sha256'])
  for ref in union_review['partial_retry']['gambit_guard_evidence'].values():bind(R/ref['path'],ref['sha256'])
 if union_mode:
  for ref in (done['test_union'],union_doc['approved_review'],union_doc['review'],union_review['original_commands'],union_review['retry_commands'],union_review['original_inventory'],union_review['current_inventory'],union_review['original_artifacts'],union_review['original_archive_bindings'],union_review['original_runtime_policy'],union_review['original_launch_argv'],union_review['runtime_shared_inputs']):bind(R/ref['path'],ref['sha256'])
 for p in [Path(__file__),a.plan,a.entry_review,E/'COMPLETED.json',L/'validation/integration.json',L/'validation/formatting.json']:bind(p)
 for item in review['final_input_reviews']:bind(R/item['path'],item['sha256'])
 for run in runs.values():
  bind(run['log'],run['log_sha256']);bind(run['detail'],run.get('detail_sha256'))
 for p,h in all_inputs.items():assert sha(p)==h,'Changed during assembly'
 out.mkdir();proof_path=out/'proof.json'
 for f in functions:f['validation']=str(proof_path.relative_to(L))
 proof=dict(version=1,cpp_compiled=True,cpp_differential_passed=True,compiled_mangled_names_matched=True,mangling_namespace_checked=True,functions=functions,canonical_bindings=bindings,original_range_bindings=ranges,evidence_bindings=all_inputs,canonical_integration_sha256=sha(L/'validation/integration.json'),new_native_execution_claimed=False,hardware_verified=False,original_arm_abi_verified=False,test_result_provenance=union_provenance,scope=('Verified original failed full2107 plus bounded retry union' if union_mode else 'Actual reviewed full Linux integration')+' plus immutable original observations;24 exact admission candidates:21portable+2provider source-port+1pending; no native execution or ARM ABI credit',intended_partition=plan['partition'])
 shared={}
 for entry in proof['canonical_bindings']:
  payload=entry.pop('canonical_binding');key=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest();shared.setdefault(key,payload);entry['canonical_binding_ref']=key
 proof['canonical_binding_payloads']=shared
 serialized=json.dumps(compact_document(proof),indent=2)+'\n';proof_path.write_text(serialized);h=sha(proof_path)
 (out/'serialization-summary.json').write_text(json.dumps(dict(bytes=len(serialized.encode()),original_identity_rows=len(functions),shared_compile_closures=len(shared),note='Repeated compile/source maps deduplicated by exact canonical JSON SHA; all original bindings retained by reference.'),indent=2)+'\n')
 for f in functions:f['validation_sha256']=h
 groups={'new-ready':lambda f:f['portable_ready'],'new-pending':lambda f:not f['portable_ready']}
 for name,predicate in groups.items():(out/(name+'.fragment.json')).write_text(json.dumps(compact_document(dict(functions=[f for f in functions if predicate(f)])),indent=2)+'\n')
 assert len(functions)==24 and sum(f['portable_ready'] for f in functions)==23 and all(f['transition']=='new' for f in functions)
 print(json.dumps(dict(prepared=True,new_registry_candidates=24,intended_partition=plan['partition'],admission=False,output=str(out))))
if __name__=='__main__':main()
