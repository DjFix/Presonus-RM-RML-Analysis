"""Guarded scoped22 post-admission implementation observations; dry-run default.
Append only ImplementationRun/Observation/Binding via ORM. No global fallback,
readiness/declaration/task/claim/source/schema mutation or test execution.
"""
from contextlib import closing
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'uc-library/tools/registry'))
sys.path.insert(0,str(ROOT/'uc-library/tools/recovery'))
import adapter
import orm
import schema
from source_map_fragments import resolve_document

SCOPE_PLAN={'path':'evidence/recovery/2026-12-04/final15-proof-plan01/PLAN22-03-AGGREGATE-CUSTODY.json','sha256':'e1288bd6cdf28f7190621967393402faad8910bb887b7f361fbb2f2f52cb1fea'}

BEHAVIOR4=frozenset(('_ZN8Presonus2UC20NetworkClientManagerC1Ev','_ZN8Presonus2UC20NetworkClientManagerC2Ev',
 '_ZN8Presonus5Mixer18MixerComponentBase10savePresetERKN4Core8Portable8FileNameEPKcNS2_11ConstStringE',
 '_ZN8Presonus5Mixer18MixerComponentBase9saveSceneERKN4Core8Portable8FileNameEPKcb'))

def canonical_hash(value):
 return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()

def require(value,message):
 if not value:raise ValueError(message)

def row_key(row):return(row['original_elf_sha256'],row['mangled'])

def expected_action(review):
 if review['classification']=='ready':return'none'
 if 'behavior_mismatch'in review['pending_reasons']:return'repair_behavior_mismatch'
 return'review_declaration'

def admitted_proof_reference(root,metadata):
 root=Path(root).resolve();value=Path(metadata['validation'])
 require('..' not in value.parts,'Parent traversal in admitted proof path')
 path=(value if value.is_absolute()else root/'uc-library'/value).resolve()
 require(path.is_relative_to(root),'Admitted proof outside repository')
 return dict(path=str(path.relative_to(root)),sha256=metadata['validation_sha256'])

def prepare(root,request_path,expected_sha256):
 root=Path(root).resolve();request_path=Path(request_path).resolve();bindings={};stamps={}
 def bind(path,sha256):
  expected=sha256
  p=Path(path);p=(p if p.is_absolute()else root/p).resolve();require(p.is_relative_to(root),'Input outside repository')
  before=p.stat();raw=p.read_bytes();after=p.stat();stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
  require(stamp(before)==stamp(after),'Input changed while reading');actual=hashlib.sha256(raw).hexdigest();require(actual==expected,'Stale evidence: '+str(p))
  name=str(p.relative_to(root));require(name not in bindings or bindings[name]==actual,'Conflicting binding');bindings[name]=actual;stamps[name]=stamp(after)
  return p,raw
 require(request_path.is_relative_to(root),'Request outside repository');_,raw=bind(request_path,expected_sha256);request=json.loads(raw)
 require(request['version']==1 and request['kind']=='exact22_postadmission_implementation_observations' and request['approved']is True,'Concrete Root-approved postadmission request required')
 require(isinstance(request['expected_registry_guard'],str)and len(request['expected_registry_guard'])==64,'Final postadmission guard required')
 require(request['scope_plan']==SCOPE_PLAN,'Only the exact immutable final22 scope plan is supported');_,raw=bind(**request['scope_plan']);plan=json.loads(raw);scope={row_key(dict(original_elf_sha256=r['original']['elf_sha256'],mangled=r['original']['mangled'])):r['original']for r in plan['entries']}
 require(len(scope)==len(plan['entries'])==22 and plan['original15']==15 and plan['required_provider7']==7,'Exact immutable original15/provider7 scope required')
 _,raw=bind(**request['root_entry_review']);review=json.loads(raw);require(review['reviewed']is True,'Final Root per-entry review required');review_rows={row_key(r):r for r in review['records']};require(set(review_rows)==set(scope)and len(review['records'])==22,'Root review exact22 mismatch')
 rows=request['rows'];require(len(rows)==22 and {row_key(r)for r in rows}==set(scope),'Exactly22 positive scoped rows; no fallback allowed')
 for item in request['supporting_evidence']:bind(**item)
 proofs={};observations=[]
 for row in rows:
  key=row_key(row);entry=review_rows[key];original=scope[key];expected=row['expected_record'];require(expected['status']==entry['classification'],'Classification differs from explicit Root review')
  action=expected_action(entry);require(row['next_action']==action,'Action must reflect separate reviewed behavior/declaration axes')
  require((key[1]in BEHAVIOR4)==(action=='repair_behavior_mismatch'),'Exact4 behavior repair scope required')
  require(row['reason'].strip(),'Concrete reusable remark required')
  proofref=expected['validation'];_,proofraw=bind(**proofref)
  if proofref['sha256']not in proofs:proofs[proofref['sha256']]=resolve_document(json.loads(proofraw))
  proof=proofs[proofref['sha256']];matched=[f for f in proof['functions']if(f['original_elf_sha256'],f['mangled'])==key];require(len(matched)==1,'Current proof lacks exact original');function=matched[0]
  require(function['cpp_compiled']is True and function['mangling_namespace_checked']is True,'Observed actual compiled definition proof required')
  source=entry['production_body']['source'];require(source.startswith('uc-library/src/'),'Canonical production source required');relative=source.removeprefix('uc-library/');require(relative in function['sources'],'Actual source absent from admitted proof map');bind(source,function['sources'][relative])
  evidence=dict(kind='exact22_postadmission_source_build_observation',admitted_proof=proofref,root_entry_review=request['root_entry_review'],source=dict(path=source,sha256=function['sources'][relative]),previous_observation=row['expected_latest_observation'],pending_reasons=entry['pending_reasons'],native_behavior_differences=entry['native_behavior_differences'],limits='Source/build presence and reviewed next action only; no new native/ABI/hardware/readiness claim. Original4/adjunct37 and all task/claim histories untouched.')
  observations.append(dict(elf=key[0],mangled=key[1],source_presence='source_files_observed',build_presence='definition_observed',next_action=action,reason=row['reason'],evidence_json=json.dumps(evidence,sort_keys=True,separators=(',',':'))))
 def unchanged():
  for name,expected in stamps.items():
   s=(root/name).stat();require((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==expected,'Evidence changed before commit: '+name)
 producer=Path(__file__).resolve();require(producer.is_relative_to(root),'Producer outside repository');bind(producer,hashlib.sha256(producer.read_bytes()).hexdigest())
 return request,scope,observations,bindings,unchanged

def append(database,request_path,expected_sha256,apply=False,root=ROOT):
 request,scope,observations,bindings,unchanged=prepare(root,request_path,expected_sha256)
 producer=Path(__file__).resolve();require(producer.is_relative_to(Path(root).resolve()),'Producer outside repository')
 # Bind actual producer separately; source/script hash checks precede SQLite transaction.
 producer_name=str(producer.relative_to(Path(root).resolve()));bindings[producer_name]=hashlib.sha256(producer.read_bytes()).hexdigest()
 run_id=expected_sha256;run=dict(id=run_id,observed_at=request['observed_at'],report_path=str(Path(request_path).resolve().relative_to(Path(root).resolve())),report_sha256=expected_sha256,coverage_json=json.dumps(dict(exact_scope=22,original15=15,provider7=7,no_global_fallback=True,source_build_presence_only=True),sort_keys=True))
 bykey={row_key(r):r for r in request['rows']};desired={(r['elf'],r['mangled']):dict(r,run_id=run_id)for r in observations}
 with closing(orm.Unit(database,write=apply))as unit:
  c=unit.raw;schema.require_current(c);require(adapter.generation_guard(c)==request['expected_registry_guard'],'Registry guard changed; prepare reviewed successor')
  existing=c.execute('SELECT * FROM implementation_runs WHERE id=?',(run_id,)).fetchone()
  # Bulk exact readback; no per-symbol SQL or unknown/unadmitted sweep.
  keys=[dict(elf=e,mangled=n)for e,n in scope]
  actual=[dict(r)for r in c.execute("SELECT r.* FROM records r JOIN json_each(?) j ON r.elf=json_extract(j.value,'$.elf') AND r.mangled=json_extract(j.value,'$.mangled')",(json.dumps(keys),))]
  require(len(actual)==22,'All22 must already be admitted')
  catalogs=[dict(r)for r in c.execute("SELECT s.* FROM catalog_symbols s JOIN json_each(?) j ON s.elf=json_extract(j.value,'$.elf') AND s.mangled=json_extract(j.value,'$.mangled')",(json.dumps(keys),))]
  require(len(catalogs)==22,'Original catalog scope mismatch')
  for cat in catalogs:
   original=scope[(cat['elf'],cat['mangled'])];require(cat['kind']=='STT_FUNC'and json.loads(cat['section_json'])==original['section']and all(cat[k]==original[k]for k in('role','address','size')),'Original identity changed')
  for r in actual:
   expected=bykey[(r['elf'],r['mangled'])]['expected_record'];meta=json.loads(r['metadata']);require(r['status']==expected['status']and canonical_hash(meta)==expected['metadata_sha256'],'Admitted status/metadata changed')
   require(admitted_proof_reference(root,meta)==expected['validation'],'Current admitted proof changed')
  latest=[dict(r)for r in c.execute("""WITH chosen AS(SELECT json_extract(value,'$.elf')elf,json_extract(value,'$.mangled')mangled FROM json_each(?)), ranked AS(SELECT o.*,row_number()OVER(PARTITION BY o.elf,o.mangled ORDER BY u.rowid DESC)n FROM implementation_observations o JOIN implementation_runs u ON u.id=o.run_id JOIN chosen q ON q.elf=o.elf AND q.mangled=o.mangled)SELECT run_id,elf,mangled,source_presence,build_presence,next_action,reason,evidence_json FROM ranked WHERE n=1""",(json.dumps(keys),))];latest={(r['elf'],r['mangled']):r for r in latest}
  if existing:
   require(dict(existing)==run,'Existing run differs')
   stored={(r['elf'],r['mangled']):dict(r)for r in c.execute('SELECT * FROM implementation_observations WHERE run_id=?',(run_id,))};require(stored==desired and all(latest.get(k)==v for k,v in desired.items()),'Exact run differs or was superseded')
   require(dict((r['path'],r['sha256'])for r in c.execute('SELECT * FROM implementation_bindings WHERE run_id=?',(run_id,)))==bindings,'Existing bindings differ');unchanged();unit.rollback();return dict(applied=False,idempotent=True,identities=22,run_id=run_id)
  for key,row in bykey.items():
   previous=latest.get(key);expected=row['expected_latest_observation'];require((previous is None and expected is None)or(previous is not None and expected is not None and previous['run_id']==expected['run_id']and canonical_hash(previous)==expected['sha256']),'Latest observation changed: '+key[1])
  unchanged()
  if apply:
   unit.session.add(orm.ImplementationRun(**run));unit.session.flush();unit.session.add_all(orm.ImplementationObservation(**row)for row in desired.values());unit.session.add_all(orm.ImplementationBinding(run_id=run_id,path=p,sha256=h)for p,h in bindings.items());unit.session.flush()
   require(adapter.generation_guard(c)==request['expected_registry_guard'],'Readiness/task/workflow state mutated');unchanged();unit.commit()
  else:unit.rollback()
 return dict(applied=apply,idempotent=False,identities=22,run_id=run_id,behavior_repair_observations=sum(r['next_action']=='repair_behavior_mismatch'for r in observations),readiness_changed=False,tasks_claims_changed=False)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--request',type=Path,required=True);p.add_argument('--expected-request-sha256',required=True);p.add_argument('--registry-db',type=Path);p.add_argument('--apply',action='store_true');a=p.parse_args();db=adapter.resolve_db(ROOT/'uc-library',a.registry_db);print(json.dumps(append(db,a.request,a.expected_request_sha256,a.apply),indent=2))
if __name__=='__main__':main()
