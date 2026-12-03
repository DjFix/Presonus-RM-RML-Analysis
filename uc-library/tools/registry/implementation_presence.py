"""Import verified implementation observations without admitting reconstructed code."""
import argparse
from contextlib import closing
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import adapter
import orm
import schema

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'uc-library/tools/recovery'))
from implementation_backlog import nm_definitions


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def import_report(database, report_path, apply=False):
    report_path=report_path.resolve()
    document=json.loads(report_path.read_text())
    report_hash=digest(report_path)
    bindings={}
    fingerprints={}
    def bind(path, expected):
        path=Path(path).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError('Evidence outside repository: '+str(path))
        key=str(path.relative_to(ROOT))
        stat=path.stat(); stamp=(stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns)
        if key in bindings:
            if bindings[key]!=expected or fingerprints[key]!=stamp:
                raise ValueError('Conflicting or changed evidence: '+key)
            return
        if digest(path)!=expected:
            raise ValueError('Stale evidence: '+key)
        end=path.stat()
        if stamp!=(end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns,end.st_ctime_ns):
            raise ValueError('Evidence changed during read: '+key)
        bindings[key]=expected;fingerprints[key]=stamp
    def unchanged():
        for path,stamp in fingerprints.items():
            st=(ROOT/path).stat()
            if stamp!=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns):
                raise ValueError('Evidence changed before commit: '+path)
    bind(report_path,report_hash)
    for key in ('producer','source_snapshot','handoff_list'):
        item=document[key];bind(ROOT/item['path'],item['sha256'])
    snapshot=json.loads((ROOT/document['source_snapshot']['path']).read_text())
    for path,sha in snapshot.items():
        if path.startswith(('src/','include/')):
            bind(ROOT/'uc-library'/path,sha)
    defined={}
    for role,archive in document['archives'].items():
        bind(ROOT/archive['path'],archive['sha256'])
        run=subprocess.run(['nm','-A','--defined-only',str(ROOT/archive['path'])],text=True,capture_output=True,check=True)
        defined[role]=nm_definitions(run.stdout)
    observations={}
    for row in document['records']:
        key=(row['elf'],row['mangled'])
        if key in observations:
            raise ValueError('Duplicate original identity')
        members=sorted(defined.get(row['role'],{}).get(row['mangled'],()))
        if members!=row['archive_members']:
            raise ValueError('Compiled definition mapping changed')
        verified_sources=[]
        handoffs=[]
        for handoff in row['handoffs']:
            bind(ROOT/handoff['path'],handoff['sha256'])
            if handoff['source_hashes_match']:
                actual=json.loads((ROOT/handoff['path']).read_text())
                if not any((o.get('elf_sha256'),o.get('mangled'))==key for o in actual.get('originals',[])):
                    raise ValueError('Handoff does not name this original')
                artifacts=actual.get('artifacts',[])
                for src in handoff['sources']:
                    if src not in artifacts:
                        raise ValueError('Source not bound by handoff')
                    path=ROOT/handoff['workspace']/src['path'];bind(path,src['sha256'])
                    verified_sources.append(str(path.relative_to(ROOT)))
                handoffs.append(handoff['path'])
        canonical=[]
        for path in row['possible_canonical_sources']:
            relative=Path(path).relative_to('uc-library').as_posix()
            if relative not in snapshot:
                raise ValueError('Canonical source missing from build snapshot')
            bind(ROOT/path,snapshot[relative]);canonical.append(path)
        source=('source_files_observed' if canonical else 'candidate_source_observed' if verified_sources else 'unknown')
        action=('review_existing' if members else 'integrate_candidate' if verified_sources else 'refresh_historical_evidence')
        observations[key]=dict(source_presence=source,build_presence='definition_observed' if members else 'not_observed_in_checked_archives',
            next_action=action,reason=('Exact compiled name exists; review behavior and admission proofs' if members else
                'Hash-bound production source delivery exists; integration and full acceptance required' if verified_sources else
                'Only historical handoff evidence remains; inspect source drift before retry'),
            evidence_json=json.dumps({'role':row['role'],'address':row['address'],'size':row['size'],
                'archive_members':members,'possible_canonical_sources':canonical,'bound_candidate_sources':verified_sources,
                'bound_handoffs':handoffs,'historical_handoffs':[h['path'] for h in row['handoffs']],
                'limits':'Presence only; source-by-member-basename mapping can be ambiguous. No semantic/ABI/readiness credit.'},sort_keys=True))
    with closing(orm.Unit(database,write=apply)) as unit:
        schema.require_current(unit.raw)
        existing=unit.session.get(orm.ImplementationRun,report_hash)
        if existing:
            unchanged()
            return {'applied':False,'idempotent':True,'run_id':report_hash}
        for row in document['records']:
            if not unit.raw.execute('SELECT 1 FROM catalog_symbols WHERE elf=? AND mangled=? AND role=? AND address=? AND size=? AND kind=?',
                    (row['elf'],row['mangled'],row['role'],row['address'],row['size'],'STT_FUNC')).fetchone():
                raise ValueError('Original catalog identity changed')
        # Every currently unadmitted application original gets an explicit unknown
        # observation if this search has no match. Unknown is never "unwritten".
        for row in unit.raw.execute("""SELECT DISTINCT c.elf,c.mangled FROM catalog_symbols c
            LEFT JOIN records r ON r.elf=c.elf AND r.mangled=c.mangled
            WHERE c.kind='STT_FUNC' AND r.id IS NULL AND c.policy NOT IN ('core-deferred','core-source-provided')
            AND NOT EXISTS(SELECT 1 FROM provider_definitions p WHERE p.elf=c.elf AND p.mangled=c.mangled AND p.address=c.address)"""):
            observations.setdefault((row['elf'],row['mangled']),dict(source_presence='unknown',build_presence='not_observed_in_checked_archives',
                next_action='inspect_implementation_presence',reason='No identity-bound match in audited inputs; missing implementation is not established',
                evidence_json='{}'))
        unchanged()
        if apply:
            unit.session.add(orm.ImplementationRun(id=report_hash,observed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                report_path=str(report_path.relative_to(ROOT)),report_sha256=report_hash,
                coverage_json=json.dumps({'handoff_search':document['handoff_search'],'limitations':document['limitations']},sort_keys=True)))
            unit.session.flush()
            unit.session.add_all(orm.ImplementationObservation(run_id=report_hash,elf=e,mangled=n,**value) for (e,n),value in observations.items())
            unit.session.add_all(orm.ImplementationBinding(run_id=report_hash,path=p,sha256=s) for p,s in bindings.items())
            unit.session.flush();unchanged();unit.commit()
    return {'applied':apply,'run_id':report_hash,'observations':len(observations),'positive_or_historical':len(document['records']),
            'file_bindings':len(bindings),'readiness_changed':False,'assignment_changed':False}


def summary(database):
    with closing(orm.Unit(database)) as unit:
        schema.require_current(unit.raw)
        return [dict(row) for row in unit.raw.execute("""SELECT source_presence,build_presence,next_action,
            count(DISTINCT elf||':'||mangled) AS identities,count(DISTINCT mangled) AS names
            FROM symbol_implementation_status WHERE
              (admission_status='not_admitted' AND next_action!='use_source_provider')
              OR (admission_status='pending' AND next_action='repair_behavior_mismatch')
            GROUP BY source_presence,build_presence,next_action ORDER BY next_action""")]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--registry-db',type=Path);p.add_argument('--report',type=Path);p.add_argument('--apply',action='store_true')
    a=p.parse_args()
    if a.apply and not a.report:p.error('--apply requires --report')
    db=adapter.resolve_db(ROOT/'uc-library',a.registry_db)
    print(json.dumps(import_report(db,a.report,a.apply) if a.report else summary(db),indent=2))


if __name__=='__main__':main()
