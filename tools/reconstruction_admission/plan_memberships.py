"""Read-only bulk source-version membership and contextual-cohort planner."""
from pathlib import Path
import argparse, collections, hashlib, json, sys
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'uc-library/tools/registry'))
import adapter

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--paths', type=Path, required=True)
 p.add_argument('--context-audit', type=Path, required=True)
 p.add_argument('--expected-guard', required=True)
 p.add_argument('--out', type=Path, required=True)
 a=p.parse_args(); lib=ROOT/'uc-library'
 read=lambda q:json.loads(q.read_text())
 sha=lambda q:hashlib.sha256(q.read_bytes()).hexdigest()
 ref=lambda q:dict(path=str(q.resolve().relative_to(ROOT)),sha256=sha(q))
 input_bindings=[ref(a.paths),ref(a.context_audit)]
 paths=read(a.paths); assert len(paths)==len(set(paths))
 assert all(x.startswith('uc-library/') and '..' not in Path(x).parts for x in paths)
 relative=[x.removeprefix('uc-library/') for x in paths]
 context=read(a.context_audit)
 keys=[dict(elf=x['original_elf_sha256'],mangled=x['mangled']) for x in context['records']]
 # Membership query includes all normalized binding fields, not just sources.
 with adapter.snapshot(lib) as s:
  assert s.guard==a.expected_guard, (s.guard,a.expected_guard)
  membership=[dict(r) for r in s.c.execute('''SELECT DISTINCT rs.record_id,rs.field,sv.id version_id,sv.path,sv.digest_json FROM source_versions sv JOIN source_members sm ON sm.version_id=sv.id JOIN record_sets rs ON rs.set_id=sm.set_id WHERE sv.path IN (SELECT value FROM json_each(?))''',(json.dumps(relative),))]
  ids={r['record_id'] for r in membership}
  ids.update(r[0] for r in s.c.execute('''SELECT r.id FROM records r JOIN json_each(?) j ON r.elf=json_extract(j.value,'$.elf') AND r.mangled=json_extract(j.value,'$.mangled')''',(json.dumps(keys),)))
  assert len(ids)>=len(keys)
  records=[dict(r) for r in s.c.execute('SELECT id,elf,mangled,status,proof,metadata FROM records WHERE id IN (SELECT value FROM json_each(?)) ORDER BY elf,mangled',(json.dumps(sorted(ids)),))]
  relations=[dict(r) for r in s.c.execute('SELECT * FROM record_sets WHERE record_id IN (SELECT value FROM json_each(?))',(json.dumps(sorted(ids)),))]
  sets=sorted({r['set_id'] for r in relations})
  members=[dict(r) for r in s.c.execute('SELECT sm.set_id,sm.ordinal,sm.version_id FROM source_members sm WHERE set_id IN (SELECT value FROM json_each(?))',(json.dumps(sets),))]
  vids=sorted({r['version_id'] for r in members})
  versions=[dict(r) for r in s.c.execute('SELECT * FROM source_versions WHERE id IN (SELECT value FROM json_each(?))',(json.dumps(vids),))]
  guard=s.guard
  assert {(x['elf'],x['mangled']) for x in keys} <= {(x['elf'],x['mangled']) for x in records}, 'Context identities missing from registry'
 assert input_bindings==[ref(a.paths),ref(a.context_audit)], 'Planning inputs changed during capture'
 # No SQL reader remains during hashing or output.
 hashes={}; errors=[]
 for name in sorted(set(relative)|{r['path'] for r in versions}):
  physical=((ROOT/name) if name.startswith(('third_party/', 'uc-library/')) else (lib/name)).resolve()
  if not physical.is_relative_to(ROOT) or physical.suffix in ('.a','.o','.so'):
   errors.append(dict(path=name,reason='outside repository or binary artifact excluded'));continue
  hashes[name]=sha(physical) if physical.is_file() else None
 drift=[]
 for v in versions:
  expected=json.loads(v['digest_json']); current=hashes.get(v['path'])
  if current!=expected:drift.append(dict(source_version_id=v['id'],path=v['path'],previous=expected,current=current,proposed=v['path'] in relative))
 audit=dict(version=1,registry_guard=guard,owned_production_files=[x for x in relative if not x.startswith('validation/')],sealing_metadata=[x for x in relative if x.startswith('validation/')],records=[])
 for r in records:
  m=json.loads(r.pop('metadata')); audit['records'].append(dict(original_elf_sha256=r['elf'],mangled=r['mangled'],status=r['status'],proofs={k:m[k] for k in ('validation','validation_sha256','behavior_validation','behavior_validation_sha256') if k in m}))
 a.out.mkdir(parents=True,exist_ok=True)
 outputs={'AUDIT.json':audit,'MEMBERSHIPS.json':dict(records=[{k:v for k,v in r.items() if k!='metadata'} for r in records],changed_path_memberships=membership,record_sets=relations,set_members=members,source_versions=versions),'CURRENT-PATH-HASHES.json':hashes,'SOURCE-DRIFT.json':drift}
 summary=dict(version=1,registry_guard=guard,database_writes=False,sqlite_reader_closed=True,context_preserved=len(keys),records=len(records),statuses=dict(collections.Counter(r['status'] for r in records)),changed_paths=len(paths),changed_path_affected_records=len({r['record_id']for r in membership}),distinct_versions=len(versions),unique_paths_hashed=len(hashes),errors=errors,drift_count=len(drift),inputs=input_bindings,producer=ref(Path(__file__)))
 outputs['SUMMARY.json']=summary
 for name,data in outputs.items():
  with (a.out/name).open('x') as out:out.write(json.dumps(data,indent=2)+'\n')
 print(json.dumps(summary))
if __name__=='__main__':main()
