"""Audit unadmitted originals against compiled definitions and retained handoffs.

Read-only observation, not a second readiness registry or a semantic acceptance.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'uc-library/tools/registry'))
import adapter
import orm
import schema
from symbol_scope_statistics import scope_parts


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def nm_definitions(text):
    result = defaultdict(set)
    for line in text.splitlines():
        columns = line.split()
        if len(columns) == 3 and columns[1] in ('T', 't', 'W', 'w'):
            # GNU nm -A: archive:member:address TYPE mangled
            parts = columns[0].rsplit(':', 2)
            if len(parts) == 3:
                result[columns[2]].add(parts[1])
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--registry-db', type=Path)
    p.add_argument('--build', type=Path, default=ROOT/'temp/core-upstream/root-integration-01')
    p.add_argument('--snapshot', type=Path, required=True)
    p.add_argument('--handoff-list', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=False)
    db = adapter.resolve_db(ROOT/'uc-library', a.registry_db)
    with closing(orm.Unit(db)) as unit:
        schema.require_current(unit.raw)
        all_rows = [dict(r) for r in unit.raw.execute('''SELECT c.*,r.status AS admission_status,
            t.state AS task_state,t.owner,t.batch FROM catalog_symbols c
            LEFT JOIN records r ON r.elf=c.elf AND r.mangled=c.mangled
            LEFT JOIN catalog_tasks t ON t.anchor=c.anchor WHERE c.kind='STT_FUNC' ''')]
        vendors = {(r[0], r[1], r[2]) for r in unit.raw.execute('SELECT elf,mangled,address FROM provider_definitions')}
    candidates = {(r['elf'], r['mangled']):r for r in all_rows
        if r['admission_status'] is None and r['policy'] not in ('core-deferred','core-source-provided')
        and (r['elf'],r['mangled'],r['address']) not in vendors}
    snapshot = json.loads(a.snapshot.read_text())
    source_hashes = {name:value for name,value in snapshot.items()
                     if name.startswith(('src/','include/'))}
    drift = [name for name,value in source_hashes.items()
             if not (ROOT/'uc-library'/name).is_file() or digest(ROOT/'uc-library'/name) != value]
    if drift:
        raise ValueError('Build source snapshot differs: '+repr(drift))
    commands = json.loads((a.build/'compile_commands.json').read_text())
    sources = defaultdict(set)
    for c in commands:
        source = Path(c['file'])
        if source.is_relative_to(ROOT/'uc-library/src'):
            sources[Path(c['output']).name].add(str(source.relative_to(ROOT)))
    compiled = {}
    archives = {}
    for role,tag in [('client','cs18'),('server','rm')]:
        archive = a.build/f'libpresonus_{tag}_components.a'
        archive_hash = digest(archive)
        run = subprocess.run(['nm','-A','--defined-only',str(archive)],text=True,capture_output=True,check=True)
        if digest(archive) != archive_hash:
            raise ValueError('Archive changed during inspection')
        (a.out/f'{role}-nm.txt').write_text(run.stdout)
        compiled[role] = nm_definitions(run.stdout)
        archives[role] = {'path':str(archive),'sha256':archive_hash}
    handoff_list_hash = digest(a.handoff_list)
    deliveries = defaultdict(list)
    coverage = Counter()
    for line in a.handoff_list.read_text().splitlines():
        path = ROOT/line
        try:
            body = json.loads(path.read_text())
        except (ValueError,OSError):
            coverage['unreadable'] += 1
            continue
        originals = body.get('originals')
        if not isinstance(originals,list) or not all(isinstance(x,dict) and 'elf_sha256' in x and 'mangled' in x for x in originals):
            coverage['unsupported_historical_schema'] += 1
            continue
        coverage['structured'] += 1
        keys = [(x['elf_sha256'],x['mangled']) for x in originals]
        if not any(key in candidates for key in keys):
            continue
        marker = '/uc-library/candidates/'
        owner_root = Path(str(path).split(marker,1)[0])
        artifacts = body.get('artifacts',[])
        src = [x for x in artifacts if isinstance(x,dict) and
               x.get('path','').startswith('uc-library/src/') and x['path'].endswith('.cpp')]
        bound = bool(src) and all((owner_root/x['path']).is_file() and
                    digest(owner_root/x['path']) == x.get('sha256') for x in src)
        observation = {'path':str(path.relative_to(ROOT)), 'sha256':digest(path),
            'task':body.get('task_id'), 'source_hashes_match':bound,
            'sources':src, 'workspace':str(owner_root.relative_to(ROOT)) or '.'}
        for key in keys:
            if key in candidates:
                deliveries[key].append(observation)
    if digest(a.handoff_list) != handoff_list_hash:
        raise ValueError('Handoff discovery is still changing; wait for it to finish')
    rows = []
    for key,row in sorted(candidates.items()):
        members = sorted(compiled.get(row['role'],{}).get(row['mangled'],()))
        handoffs = deliveries.get(key,[])
        bound = any(x['source_hashes_match'] for x in handoffs)
        if not members and not handoffs:
            continue
        category = ('compiled_definition_and_bound_handoff' if members and bound else
                    'compiled_definition_only' if members else
                    'bound_handoff_only' if bound else 'historical_handoff_needs_review')
        rows.append({**row, 'observation':category,'scope':'::'.join(scope_parts(row['demangled'],row['mangled'])),
            'archive_members':members,'possible_canonical_sources':sorted({p for m in members for p in sources[m]}),
            'handoffs':handoffs})
    counts = Counter(r['observation'] for r in rows)
    scopes = defaultdict(lambda: {'identities':0,'names':set()})
    for row in rows:
        scopes[row['scope']]['identities'] += 1
        scopes[row['scope']]['names'].add(row['mangled'])
    compiled_names = {r['mangled'] for r in rows if r['archive_members']}
    handoff_names = {r['mangled'] for r in rows if any(h['source_hashes_match'] for h in r['handoffs'])}
    presence_counts = {'compiled':len(compiled_names), 'bound_handoff_without_compiled_definition':len(handoff_names-compiled_names), 'historical_only':len({r['mangled'] for r in rows}-compiled_names-handoff_names)}
    report = {'producer':{'path':str(Path(__file__).relative_to(ROOT)), 'sha256':digest(Path(__file__))}, 'disjoint_unique_presence':presence_counts, 'registry':str(db),'read_only':True,'candidate_originals_without_admission':len(candidates),
        'matched_identities':len(rows),'matched_unique_names':len({r['mangled'] for r in rows}),
        'categories':dict(counts),'handoff_search':dict(coverage),'handoff_list':{'path':str(a.handoff_list),'sha256':handoff_list_hash},'archives':archives,
        'source_snapshot':{'path':str(a.snapshot),'sha256':digest(a.snapshot),'source_files_checked':len(source_hashes)},
        'limitations':['Compiled exact name is implementation presence evidence, not original behavior/ABI proof.',
          'Bound handoff verifies production CPP hashes only; full acceptance and header/test/provider freshness still required.',
          'Unsupported historical handoffs are reported, not treated as absent implementations.',
          'No match means implementation presence unknown; it does not prove code is unwritten. This is a lower bound, not exhaustive semantic validation.'],
        'scopes':[{'scope':k,'identities':v['identities'],'unique_names':len(v['names'])} for k,v in sorted(scopes.items())],
        'records':rows}
    (a.out/'REPORT.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    lines=['# Unadmitted implementation observations','',*report['limitations'],'',
        '| Scope | ELF identities | Unique names |','|---|---:|---:|']
    lines += [f"| {r['scope']} | {r['identities']} | {r['unique_names']} |" for r in report['scopes']]
    lines += ['', '| Original function | Role | Observation | Sources |','|---|---|---|---|']
    lines += [f"| {r['demangled'].replace('|', '&#124;')} | {r['role']} | {r['observation']} | {', '.join(r['possible_canonical_sources'] or sorted({str(Path(h['workspace'])/s['path']) for h in r['handoffs'] if h['source_hashes_match'] for s in h['sources']}))} |" for r in rows]
    (a.out/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('records','scopes')},indent=2))


if __name__ == '__main__':
    main()
