"""Finite pre-audit UpgradeTask role route: reuse identical role code or fresh exact3 replay.
No full CTest/build/registry mutation. Execute only after canonical install and barrier release.
"""
import argparse,hashlib,importlib.util,json,os,shutil,subprocess,time
from pathlib import Path
from .upgrade_task_binding import EXACT,members,verify
from .adapter import effective_explicit_rtti

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['repository','build','prefix','integration-evidence','prior-bundle','policy','out']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--force-fresh-role',action='store_true',help='Produce new role receipts after reviewed tooling changes; never rewrite prior receipt bindings');p.add_argument('--barrier-released',action='store_true',required=True);a=p.parse_args();R=a.repository.resolve();B=a.build.resolve();P=a.prefix.resolve();E=a.integration_evidence.resolve();O=a.out.resolve();prior=a.prior_bundle.resolve();h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();ref=lambda p:dict(path=str(Path(p).relative_to(R)),sha256=h(p));put=lambda p,d:Path(p).write_text(json.dumps(d,indent=2)+'\n')
 assert all(x.is_relative_to(R) for x in [B,P,E,O,prior]);assert not O.exists();policy=json.loads(a.policy.read_text());assert policy['exact_names']==sorted(EXACT)
 for path,sha in policy['bindings'].items():assert h(R/path)==sha,path
 commands=json.loads((E/'commands.json').read_text());labels={x['label']:x for x in commands}
 integration=json.loads((E/'validation.json').read_text())
 if integration.get('test_result_mode')=='bounded_failed_test_resume':
  from linux15_guard_resume import verified_build_receipt
  build_receipt=verified_build_receipt(R,E,commands)
 else:
  build_receipt=labels['build']
 assert build_receipt['returncode']==0 and all(labels[x]['returncode']==0 for x in ['inventory','tests','seal','install'])
 assert build_receipt['argv'][build_receipt['argv'].index('--build')+1]==str(B)
 assert labels['install']['argv'][labels['install']['argv'].index('--prefix')+1]==str(P)
 integration=json.loads((E/'validation.json').read_text());assert integration['ctest_passed'] is True and (E/'validation.json').read_bytes()==(R/'uc-library/validation/integration.json').read_bytes();assert h(R/integration['test_log'])==integration['test_log_sha256']
 frozen={str((R/'uc-library'/name).resolve()):sha for name,sha in integration['files'].items()};frozen.update({str(R/path):sha for path,sha in policy['bindings'].items()});frozen[str(P/'lib/libpresonus_cs18_components.a')]=h(P/'lib/libpresonus_cs18_components.a');assert frozen[str(P/'lib/libpresonus_cs18_components.a')]==h(B/'libpresonus_cs18_components.a');frozen[str(B/'compile_commands.json')]=h(B/'compile_commands.json')
 frozen[str(P/'lib/libpresonus_uc.a')]=h(P/'lib/libpresonus_uc.a')
 assert all(h(path)==sha for path,sha in frozen.items()),'Inputs already differ before finite role route'
 compile_rows=json.loads((B/'compile_commands.json').read_text());contracts=[]
 for contract in policy.get('required_compile_contracts',[]):
  rows=[r for r in compile_rows if Path(r['file']).resolve()==(R/contract['source']).resolve()];assert len(rows)==1
  row=rows[0];flags=row.get('command',' '.join(row.get('arguments',[]))).split();assert all(f in flags for f in contract['required_flags']) and not any(f in flags for f in contract['forbidden_flags']),contract
  
  if contract.get('effective_rtti')=='enabled':assert effective_explicit_rtti(flags) is True,('Effective explicit RTTI must be enabled',contract['source'])
  output=(Path(row['directory'])/row['output']).resolve();assert output.is_file();frozen[str(output)]=h(output);contracts.append(dict(contract=contract,compile_identity=row,object=ref(output)))
 groups={k:set(v) for k,v in policy['groups'].items()};results=json.loads((prior/'ROLE-RESULTS.json').read_text());old=[r for r in results if r['role']=='client' and any(v['mangled'] in EXACT for v in r['originals'])];assert {v['mangled'] for r in old for v in r['originals']}==EXACT
 oldarchives={json.loads((R/r['receipt']['path']).read_text())['archive']['sha256'] for r in old};assert len(oldarchives)==1
 O.mkdir(parents=True);(O/'tmp').mkdir();os.environ.update({k:str(O/'tmp') for k in ['TMP','TEMP','TMPDIR']});reuse_inputs_match=all((R/path).is_file() and h(R/path)==sha for path,sha in policy['reuse_bindings'].items());route='reuse-identical-installed-role-archive' if oldarchives=={h(P/'lib/libpresonus_cs18_components.a')} and reuse_inputs_match and not a.force_fresh_role else 'fresh-exact3-installed-role'
 if route.startswith('reuse'):
  # Full verifier also requires unchanged source/objects, exact member and actual runtime artifacts.
  for target in ['presonus_uc','presonus_cs18_components']:verify(R,B,P,target,EXACT,groups,None,prior)
  shutil.copy2(prior/'ROLE-RESULTS.json',O/'ROLE-RESULTS.json');shutil.copy2(prior/'COMPLETED.json',O/'COMPLETED.json')
 else:
  # Operational dependency closure is maintained; historical evidence is read only.
  from . import updater_role_provider as m
  T=Path(__file__).parent/'updater_runtime'
  required_toolchain={str(p.relative_to(R)) for p in [Path(m.__file__),*[T/n for n in ['canonical_replay.py','local_symbol_environment.py','prepare_local_symbol_map.py','LocalSymbolRuntime104.hpp']]]}
  assert set(policy['maintained_toolchain_bindings'])==required_toolchain
  for path,sha in policy['maintained_toolchain_bindings'].items():assert h(R/path)==sha,path
  for binding in [policy['current_provider_matrix'],policy['current_member_supplement']]:assert policy['bindings'].get(binding['path'])==binding['sha256'],'Explicit current JSON refs must be reviewed policy inputs'
  m.load_reviewed_provider_inputs(R,policy['current_provider_matrix'],policy['current_member_supplement'],h)
  plan=json.loads((R/policy['registration_plan']).read_text());inventory={x['name']:x['command'] for x in json.loads((E/'inventory.log').read_text())['tests']};results=[];logs=[]
  def run(argv,cwd,log):
   start=time.monotonic();r=subprocess.run(list(map(str,argv)),cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT);log.write_bytes(r.stdout);logs.append(dict(argv=list(map(str,argv)),cwd=str(cwd),log=ref(log),returncode=r.returncode,seconds=time.monotonic()-start));put(O/'COMMANDS.json',logs);assert r.returncode==0,log
  def archive_members(path,name,sha):assert h(path)==sha;return tuple(x['sha256'] for x in members(path,name))
  regs=[r for r in plan['registrations'] if any(x['mangled'] in EXACT for x in r.get('exact_originals',[]))];assert len(regs)==3 and len({r['task'] for r in regs})==3
  for reg in regs:
   exact=[x for x in reg['exact_originals'] if x['mangled'] in EXACT];assert len(exact)==1 and exact[0]['role']=='client';reg=dict(reg,exact_originals=exact);folder=O/'roles'/reg['task']/'client';folder.mkdir(parents=True);command=list(inventory[reg['test']]);command[1]=str(T/'canonical_replay.py');command[2:2]=['--runtime-root',str(folder/'runtime')];command[command.index('--out')+1]=str(folder/'observations.json')
   m.bind_updater_role(R,B,P,folder,reg,'client',command,archive_members,h,run,put,ref,policy['current_provider_matrix'],policy['current_member_supplement']);results.append(dict(task=reg['task'],role='client',originals=exact,status='role_pass',receipt=ref(folder/'ROLE-BINDING.json')));put(O/'ROLE-RESULTS.json',results)
  assert {x['mangled'] for r in results for x in r['originals']}==EXACT
  put(O/'COMPLETED.json',dict(passed=True,original_count=3,results=ref(O/'ROLE-RESULTS.json'),integration_seal=ref(E/'validation.json'),producer=ref(Path(__file__)),scope='Fresh exact UpgradeTask3 installed-role only; no full CTest/native rerun or readiness admission.'))
  for target in ['presonus_uc','presonus_cs18_components']:verify(R,B,P,target,EXACT,groups,None,O)
 assert all(h(path)==sha for path,sha in frozen.items()),'Input drift during finite role route'
 bindings={str(Path(path).relative_to(R)) if Path(path).is_relative_to(R) else str(Path(path)):sha for path,sha in frozen.items()}
 for producer_file in Path(__file__).parent.glob('*.py'):bindings[str(producer_file.relative_to(R))]=h(producer_file)
 bindings[str((O/'ROLE-RESULTS.json').relative_to(R))]=h(O/'ROLE-RESULTS.json');bindings[str((O/'COMPLETED.json').relative_to(R))]=h(O/'COMPLETED.json')
 put(O/'ADAPTER-RECEIPT.json',dict(passed=True,route=route,exact_names=sorted(EXACT),bindings=bindings,compile_contracts=contracts,producer=ref(Path(__file__)),policy=ref(a.policy.resolve()),prior_bundle=str(prior.relative_to(R)),new_role_execution_claimed=route.startswith('fresh'),new_native_execution_claimed=False,new_ARM_ABI_credit=False));print(str(O/'ADAPTER-RECEIPT.json'))
if __name__=='__main__':main()
