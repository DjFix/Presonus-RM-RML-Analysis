"""Finite read-only all7 direct-system audit; stage exact changed6 successor.
No test/native/build/link/SQLite or canonical input writes.
"""
import argparse,copy,hashlib,importlib.util,json,os,pathlib,re,shlex,subprocess,sys
sys.dont_write_bytecode=True
R=pathlib.Path(__file__).resolve().parents[2];B=R/'temp/core-upstream/root-integration-01'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--inventory',type=pathlib.Path,required=True);a=p.parse_args();O=a.out.resolve();assert O.is_relative_to(R/'evidence/recovery')and not O.exists();O.mkdir()
 sha=lambda q:hashlib.sha256(pathlib.Path(q).read_bytes()).hexdigest();ref=lambda q:dict(path=str(pathlib.Path(q).resolve().relative_to(R)),sha256=sha(q));read=lambda q:json.loads(pathlib.Path(q).read_text());cache={}
 def digest(q):
  q=pathlib.Path(q).resolve()
  if q not in cache:cache[q]=sha(q)
  return cache[q]
 def put(name,data):
  with(O/name).open('x')as f:f.write(json.dumps(data,indent=2)+'\n')
 commands=[]
 def run(argv):
  q=subprocess.run(list(map(str,argv)),capture_output=True,text=True,cwd=R);commands.append(dict(argv=list(map(str,argv)),returncode=q.returncode,stdout=q.stdout,stderr=q.stderr));assert q.returncode==0,(argv,q.stderr);return q.stdout
 priors=[R/'evidence/recovery/2026-12-04/next24-system-provider-successors/DIRECT-SYSTEM-SUCCESSOR.json',R/'evidence/recovery/2026-12-04/next24-gambit-provider-successor/DIRECT-SYSTEM-SUCCESSOR.json'];docs=[read(q)for q in priors];assert docs[0]['predecessor']==docs[1]['predecessor']and docs[0]['current_system_libraries']==docs[1]['current_system_libraries']and docs[0]['helper']==docs[1]['helper']
 original_path=R/docs[0]['predecessor']['path'];assert digest(original_path)==docs[0]['predecessor']['sha256'];original=read(original_path)
 for doc in docs:
  for field in('archived_predecessor','package_review','helper'):
   assert digest(R/doc[field]['path'])==doc[field]['sha256'],field
  for path,h in doc['current_system_libraries'].items():assert digest(path)==h,path
 helperfile=R/'uc-library/tools/recovery/canonical_compile_bindings.py';spec=importlib.util.spec_from_file_location('system_canonical_bindings',helperfile);helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
 baseline_manifest=R/'evidence/recovery/2026-12-04/next24-system-provider-successors/RUNTIME-SHARED-INPUTS.json';runtime_baseline=read(baseline_manifest);policy=R/runtime_baseline['baseline_policy']['path'];assert digest(policy)==runtime_baseline['baseline_policy']['sha256'];policydata=read(policy);policybindings=policydata['bindings']
 old_members={x['role']:x['current_members']for x in read(R/'evidence/recovery/2026-12-04/next24-avb-binding/candidate02/ARCHIVE-MEMBER-DELTA.json')}
 prior_integration=R/'uc-library/validation/integration.json';prior_files=read(prior_integration)['files'];inventory={t['name']:t for t in read(a.inventory)['tests']};rows=read(B/'compile_commands.json');audits=[];consumers={};bindings={};closures={};allguards=[]
 for docpath,doc in zip(priors,docs):
  for name,old in doc['consumers'].items():
   exe=R/old['exe']['path'];link=R/old['link']['path'];current_sha=digest(exe);changed=current_sha!=old['exe']['sha256'];assert digest(link)==old['link']['sha256'],('Actual link tokens changed; separate review',name)
   dynamic=run(['/usr/bin/readelf','-d',exe]);needed=re.findall(r'NEEDED.*\[(.*?)\]',dynamic);assert needed==old['needed'],name
   ldd=run(['/usr/bin/ldd',exe]);resolved=[]
   for line in ldd.splitlines():
    m=re.match(r'\s*(\S+) => (\S+) \(',line)
    if m:resolved.append(dict(soname=m[1],path=str(pathlib.Path(m[2]).resolve(strict=True)),sha256=digest(m[2])))
   assert resolved==old['resolved'],('Loader/package drift',name);assert not any(x['soname'].startswith(('libssl.','libcrypto.'))for x in resolved)
   for x in resolved:assert policybindings[x['path']]==x['sha256'],('Original launch02 policy mismatch',name,x)
   for path,h in doc['current_system_libraries'].items():assert digest(path)==h
   current=copy.deepcopy(old);current['exe']['sha256']=current_sha
   audits.append(dict(consumer=name,prior_manifest=ref(docpath),previous_executable=old['exe'],current_executable=current['exe'],link_unchanged=True,needed_unchanged=True,resolved_unchanged=True,scope='Current native/process loader metadata only; no replay/behavior claim'))
   if changed:
    consumers[name]=current;argv=inventory[name]['command'];obj=pathlib.Path(argv[argv.index('--object')+1]);assert obj.is_relative_to(B)
    if str(exe)not in closures:
     own,=[e for e in rows if(helper.output_path(helper.arguments(e),pathlib.Path(e['directory']),e.get('output')))==obj]
     source=str(pathlib.Path(own['file']).relative_to(R));bound=helper.bind(R,obj,source,exe_path=exe);source_relative=source.removeprefix('uc-library/');assert digest(R/source)==prior_files[source_relative],('Own source changed',source)
     target=exe.name;drivers=[e for e in rows if target+'.dir'in helper.output_path(helper.arguments(e),pathlib.Path(e['directory']),e.get('output')).parts];assert len(drivers)==1;driver=drivers[0];driver_path=pathlib.Path(driver['file']);assert digest(driver_path)==prior_files[str(driver_path.relative_to(R/'uc-library'))],('Replay driver changed',driver_path)
     flags=helper.arguments(driver);effective=[f for f in flags if f.startswith(('-DNDEBUG','-UNDEBUG'))];assert effective and effective[-1]=='-UNDEBUG'
     for path,h in bound['files'].items():bindings[path]=h
     for x in bound['objects']:
      for key in('object','depfile'):bindings[x[key]['path']]=x[key]['sha256']
     role='server'if any('libpresonus_rm_components.a'in token for token in shlex.split(link.read_text()))else'client';before=old_members[role].get(obj.name);own_hash=digest(obj)
     changes=[]
     for path,h in bound['files'].items():
      rel=path.removeprefix('uc-library/')
      if path.startswith('uc-library/')and rel in prior_files and prior_files[rel]!=h:changes.append(dict(path=path,previous=prior_files[rel],current=h))
     closures[str(exe)]=dict(source=ref(R/source),object=ref(obj),own_object_hash_before=before,own_object_bytes_unchanged=before==[own_hash],actual_canonical_binding=bound,driver=driver,driver_assertion_flags=effective,source_dependencies_changed_since_successful2107=changes,source_transition_interpretation='Own application source and replay source unchanged; actual object/depfile/link/provider bytes bound. Changed dependencies and linked role archives need Root source review and exact rerun; no behavioral inference from executable hash.',link=ref(link))
    checker=pathlib.Path(argv[1]);checker=checker if checker.is_absolute()else R/checker;allguards.append(dict(consumer=name,checker=ref(checker),canonical_argv=argv,provider_predecessor=doc['predecessor'],prior_manifest=ref(docpath),source_transition=({'path':argv[argv.index('--canonical-transition')+1],'sha256':argv[argv.index('--canonical-transition-sha')+1]}if'--canonical-transition'in argv else None)))
 assert len(audits)==7 and len(consumers)==6 and len(closures)==3
 successor=copy.deepcopy(docs[0]);successor['consumers']=consumers;successor['prior_independent_manifests']=[ref(q)for q in priors];successor['scope']='Exact6 current executable successor over unchanged original reviewed system/provider policy, source bodies and runtime closure. Three shared executables changed after final15 source integration; every6 actual checker/native/provider test must rerun. No historical execution relabeling or readiness credit.'
 put('DIRECT-SYSTEM-SUCCESSOR.json',successor);put('ALL7-AUDIT.json',audits);put('THREE-EXE-CANONICAL-CLOSURES.json',closures);put('ALL-INDEPENDENT-GUARDS.json',allguards);put('CURRENT-BINDINGS.json',bindings);put('COMMANDS.json',commands)
 patchrows=[];newref=ref(O/'DIRECT-SYSTEM-SUCCESSOR.json')
 for row in allguards:
  src=R/row['checker']['path'];text=src.read_text();oldref=row['prior_manifest'];assert text.count(oldref['path'])==1 and text.count(oldref['sha256'])==1
  after=text.replace(oldref['path'],newref['path']).replace(oldref['sha256'],newref['sha256']);relative=src.relative_to(R);target=O/'files'/relative;target.parent.mkdir(parents=True,exist_ok=True)
  with target.open('x')as f:f.write(after)
  previous=O/'before'/relative;previous.parent.mkdir(parents=True,exist_ok=True)
  with previous.open('xb')as f:f.write(src.read_bytes())
  patchrows.append(dict(consumer=row['consumer'],destination=str(relative),previous=ref(previous),successor=ref(target),change='Only exact successor manifest path/hash; helper, original PROVIDERS, source/native/fixtures/body/deallocator checks and CTest argv unchanged.'))
 put('PATCHES.json',patchrows)
 put('REVIEW-CANDIDATE.json',dict(approved=False,successor=newref,all7=ref(O/'ALL7-AUDIT.json'),three_executable_closures=ref(O/'THREE-EXE-CANONICAL-CLOSURES.json'),patches=ref(O/'PATCHES.json'),package_review=docs[0]['package_review'],original_launch02_policy=runtime_baseline['baseline_policy'],scope='Root review exact changed dependencies, role archives and source body/provider closure; later exact6 bounded replay plus preserved successful full-run subset. No blind repin, new package waiver, fixture edits, SQL or native credit.'))
 print(json.dumps(dict(prepared=True,all7=7,changed6=len(consumers),distinct_executables=3,unchanged_lcd=True,successor=newref)))
if __name__=='__main__':main()
