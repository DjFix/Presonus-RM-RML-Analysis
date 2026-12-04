"""Create immutable UNAPPROVED exact22 Root review scaffold; no assembly or SQL.
Reads actual canonical compile records and ELF table/ranges, not target programs.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import shlex
import sys
sys.dont_write_bytecode=True
from elftools.elf.elffile import ELFFile
ROOT=Path(__file__).resolve().parents[2]
BUILD=ROOT/'temp/core-upstream/root-integration-01'


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--plan',type=Path,required=True);p.add_argument('--inventory',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 sha=lambda q:hashlib.sha256(q.read_bytes()).hexdigest()
 ref=lambda q:dict(path=str(q.resolve().relative_to(ROOT)),sha256=sha(q))
 load=lambda q:json.loads(q.read_text())
 out=a.out.resolve();assert out.is_relative_to(ROOT/'evidence/recovery') and not out.exists();out.mkdir();(out/'compile-records').mkdir()
 plan=load(a.plan);inventory={t['name']:t for t in load(a.inventory)['tests']};assert len(inventory)==2114
 table=BUILD/'compile_commands.json';rows=load(table);bindings={};records=[];elfs={}
 role_manifests={role:load(ROOT/'uc-library/recovered-all'/role/'manifest.json')for role in ('client','server')}
 native_checks=ROOT/'evidence/recovery/2026-12-04/final15-integration01/EXACT22-ELF-ROLE-CHECKS.json';checks={(x['original']['elf_sha256'],x['original']['mangled']):x for x in load(native_checks)['identities']}
 root_reviews=[ROOT/'evidence/recovery/2026-12-04/final15-proof-plan01'/name for name in ('ROOT-PROVIDER-REVIEW01.json','ROOT-STORAGE-REVIEW01.json')]
 root_documents=[load(q)for q in root_reviews]
 def compile_ref(row):
  raw=json.dumps(row,indent=2)+'\n';key=hashlib.sha256(raw.encode()).hexdigest();q=out/'compile-records'/(key+'.json')
  if not q.exists():
   with q.open('x')as f:f.write(raw)
  return ref(q)
 def object_path(row):return(Path(row['directory'])/row['output']).resolve()
 for item in plan['entries']:
  original=item['original'];name=original['mangled'];family=plan['shared_handoffs'][item['handoff_key']];handoff=load(ROOT/family['handoff']['path']);assert any(x==original for x in handoff['originals'])
  source=item['production_body']['path'];production,=[row for row in rows if Path(row['file']).resolve()==ROOT/source and any(x in object_path(row).parts for x in ('presonus_common_objects.dir','presonus_cs18_objects.dir','presonus_rm_objects.dir'))]
  tests=item['canonical_tests'];commands={test:inventory[test]['command']for test in tests};first=commands[tests[0]];flag='--executable'if'--executable'in first else'--exe';exe=Path(first[first.index(flag)+1]).resolve();assert exe.is_relative_to(BUILD)
  drivers=[row for row in rows if exe.name+'.dir'in object_path(row).parts];assert len(drivers)==1
  if item['family']=='network10':
   drivers += [row for row in rows if'network_lifecycle10_observation.dir'in object_path(row).parts]
  manifest=role_manifests[original['role']];assert manifest['sha256']==original['elf_sha256'];path=ROOT/manifest['path']
  if original['elf_sha256']not in elfs:
   raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==original['elf_sha256'];elfs[original['elf_sha256']]=(raw,ELFFile(io.BytesIO(raw)))
  raw,elf=elfs[original['elf_sha256']];symbol,=[s for s in elf.get_section_by_name('.symtab').get_symbol_by_name(name)if s['st_value']==original['address']and s['st_size']==original['size']and s['st_shndx']==original['section']];section=elf.get_section(symbol['st_shndx']);offset=section['sh_offset']+original['address']-section['sh_addr'];body_sha=hashlib.sha256(raw[offset:offset+original['size']]).hexdigest();assert body_sha==checks[original['elf_sha256'],name]['range_sha256']
  domain=handoff['validation_domain'];mismatches=[]
  if name.find('FXBook')>=0 and 'FXBook:'in domain:
   domain=domain.split('FXBook:',1)[1].strip();mismatches=[dict(index=i,note=n,scope='Historical exact handoff repeats Field-only note; not an FXBook declaration/behavior finding.')for i,n in enumerate(handoff['limitations'])if'Field virtual'in n]
  elif'FieldElement'in name and domain.startswith('Field:'):
   domain=domain.split('FXBook:',1)[0].removeprefix('Field:').strip();mismatches=[dict(index=i,note=n,scope='Historical exact handoff includes FXBook/Page ownership note; Root determines relevance to Field callback.')for i,n in enumerate(handoff['limitations'])if'Page D0'in n or'Duplicate raw pointers'in n]
  findings=[]
  for q,doc in zip(root_reviews,root_documents):
   for finding in doc['findings']:
    applies=name in finding.get('identities',[])or finding.get('original',{}).get('mangled')==name
    if applies:findings.append(dict(evidence=ref(q),finding=finding))
  facts=dict(exact_handoff=family['handoff'],handoff_key=item['handoff_key'],raw_domain_field='validation_domain',entry_supported_domain_excerpt=domain,raw_limitations_field='limitations',cross_target_notes=mismatches,root_findings=findings,scope_warning='Raw combined handoff notes remain immutable provenance; they are not automatically per-entry findings. Root must supply exact intersection/limitations. Generic storage adaptation paragraphs from earlier plan are not copied.')
  record=dict(original_elf_sha256=original['elf_sha256'],mangled=name,cohort=item['cohort'],handoff_key=item['handoff_key'],handoff_ref=family['handoff'],classification=None,pending_reasons=[],declaration_uncertainties=[],native_behavior_differences=[],exact_entry_reviewed=False,declaration_reviewed=False,source_port_reviewed=False,behavior_reviewed=False,route_reviewed=False,handoff_note_scope_reviewed=False,actual_intersection_reviewed=False,actual_intersection_domain='',native_equivalence_claimed=False,limitations=[],handoff_note_scope_review='',typed_receiver_and_argument_provenance='',actual_lifecycle_or_behavior_domain='',production_body=dict(source=source,object=str(object_path(production).relative_to(ROOT))),production_compile_entry=compile_ref(production),canonical_tests=tests,executable=str(exe.relative_to(ROOT)),replay_compile_entries=[compile_ref(row)for row in drivers],receipt_kind='actual_full_ctest_blocks'if item['family']=='storage7'else'actual_per_run_json',evidence=[dict(**ref(native_checks),actual_per_run_receipt=False)],native_expected=dict(path=manifest['path'],file_offset=offset,range_sha256=body_sha),native_expected_provenance=ref(native_checks),route=dict(kind='checked_canonical_replay'),scaffold_facts=facts)
  if name in('_ZN8Presonus2UC20NetworkClientManagerC1Ev','_ZN8Presonus2UC20NetworkClientManagerC2Ev'):
   record['provider_initialization_review']='';facts['return_declaration_applicable']=False;facts['provider_initialization']='Only tagged local MessageQueue listener provider; original default initialization/startup/discovery not validated. Root requires behavior_mismatch; constructor has no return type.'
  if item['family']=='network10':facts['execution_scope']=dict(canonical_production_executed=False,instrumented_observation_executed=True,route='Actual observation object entry instrumentation, provider/WIFI/lifecycle boundaries in replay; Root to review typed same receiver/argument provenance.')
  if any(f['finding'].get('required_review','').startswith('Explicit behavior_mismatch')for f in findings):record['behavior_mismatch_review']=''
  records.append(record)
 scaffold=dict(version=1,reviewed=False,state='UNAPPROVED_REVIEW_SCAFFOLD_NOT_ASSEMBLY_INPUT',plan_sha256=sha(a.plan),expected_suites=2114,integration_completion=None,detailed_test_log=None,network_binding=ref(BUILD/'network-lifecycle10-production-binding.json'),final_input_reviews=[ref(a.plan),ref(ROOT/'uc-library/CMakeLists.txt'),ref(ROOT/'uc-library/cmake/ProductionSourceGroups.cmake')],records=records,inventory=ref(a.inventory),compile_commands=ref(table),producer=ref(Path(__file__)),instructions=['Root fills exact flags/classifications/domains; false/null fields cannot pass assembler.','Attach genuine full2114 completion/detailed pass blocks and fresh actual per-run receipts after terminal integration.','Each record handoff_key/ref independently bound; review cross-target notes instead of treating broad notes as exact findings.','Network original15/provider7 split retained. Production compile/archive objects are not executed substitutes for instrumented observations.'])
 with(out/'ENTRY-REVIEW22-SCAFFOLD.json').open('x')as f:f.write(json.dumps(scaffold,indent=2)+'\n')
 print(json.dumps(dict(records=len(records),reviewed=False,scaffold=str(out/'ENTRY-REVIEW22-SCAFFOLD.json'),sha256=sha(out/'ENTRY-REVIEW22-SCAFFOLD.json'))))
if __name__=='__main__':main()
