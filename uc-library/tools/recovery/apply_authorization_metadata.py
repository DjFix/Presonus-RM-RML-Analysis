"""Guarded append-only authorization routing metadata; dry-run unless --apply.

Reviewed reusable destination: uc-library/tools/recovery/apply_authorization_metadata.py.
No task, readiness, declaration, provider, source or claim mutations are supported.
"""
from contextlib import closing
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'uc-library').is_dir())
sys.path.insert(0, str(ROOT / 'uc-library/tools/registry'))
import adapter
import orm
import schema


def require(value, message):
    if not value:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--proposal', type=Path, required=True)
    parser.add_argument('--expected-proposal-sha256', required=True)
    parser.add_argument('--registry-db', type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    fingerprints, bindings = {}, {}

    def bind(relative, expected):
        path = (ROOT / relative).resolve()
        require(path.is_relative_to(ROOT) and path.suffix == '.json', 'Only project-local metadata JSON inputs are permitted')
        before = path.stat()
        stamp = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, 'Stale metadata input: ' + str(path))
        after = path.stat()
        require(stamp == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), 'Metadata changed during read')
        name = str(path.relative_to(ROOT))
        require(name not in bindings or bindings[name] == expected, 'Conflicting metadata binding')
        bindings[name], fingerprints[name] = expected, stamp
        return path

    def unchanged():
        for name, stamp in fingerprints.items():
            value = (ROOT / name).stat()
            require(stamp == (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns), 'Metadata changed before commit: ' + name)

    proposal_path = args.proposal.resolve()
    require(proposal_path.is_relative_to(ROOT), 'Proposal outside project')
    bind(str(proposal_path.relative_to(ROOT)), args.expected_proposal_sha256)
    proposal = json.loads(proposal_path.read_text())
    require(len(proposal['observation_updates']) == 1, 'Expected exactly one operative metadata successor')
    update = proposal['observation_updates'][0]
    new = update['new_observation']
    key = (new['elf'], new['mangled'])
    require(update['old_action'] == 'extend_existing_variant_validation_pending_authorization' and new['next_action'] == 'review_existing', 'Unsupported routing transition')
    require(key == ('9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07', '_ZN8Presonus5Mixer18FilterGroupManagerD0Ev'), 'Unexpected original identity')
    scope = None
    for item in proposal['scope_bindings']:
        path = bind(item['path'], item['sha256'])
        if path.name == 'ORIGINAL653.json':
            scope = {(r['elf'], r['mangled']) for r in json.loads(path.read_text())}
    require(scope is not None and len(scope) == 653 and key in scope, 'Exact original653 scope not proven')
    successor = update['successor_handoff']
    path = bind(successor['path'], successor['sha256'])
    handoff = json.loads(path.read_text())
    require(any((r.get('elf_sha256'), r.get('mangled')) == key for r in handoff['originals']), 'Handoff lacks exact target original')
    run = proposal['new_run']
    require(run['id'] == digest({'guard': proposal['expected_registry_guard'], 'updates': proposal['observation_updates'], 'kind': 'authorization_supersession'}), 'Run identity mismatch')
    bind(run['report_path'], run['report_sha256'])
    evidence = json.loads(new['evidence_json'])
    require(evidence['metadata_only_successor'] is True and evidence['no_new_execution_or_source_presence_claim'] is True, 'Missing metadata-only provenance')
    previous_ref = evidence['previous_observation_ref']
    require((previous_ref['run_id'], previous_ref['elf'], previous_ref['mangled'], previous_ref['sha256']) ==
            (update['expected_latest_run_id'], *key, update['expected_previous_observation_sha256']), 'Previous observation reference mismatch')
    frozen = previous_ref['snapshot']
    bind(frozen['path'], frozen['sha256'])
    require(frozen['json_pointer'] == '/operative_target/latest_observation', 'Unexpected frozen snapshot location')
    captured = json.loads((ROOT / frozen['path']).read_text())['operative_target']['latest_observation']
    require(digest(captured) == previous_ref['sha256'], 'Frozen previous-observation hash mismatch')
    facts = evidence['source_build_facts']
    require((new['source_presence'], new['build_presence']) == (facts['source_presence'], facts['build_presence']), 'Cannot invent new source/build observations')
    # Bind this reviewed producer too; generic proposal inputs remain JSON-only.
    producer = Path(__file__).resolve()
    stamp = producer.stat()
    producer_stamp = (stamp.st_dev, stamp.st_ino, stamp.st_size, stamp.st_mtime_ns, stamp.st_ctime_ns)
    producer_name = str(producer.relative_to(ROOT))
    bindings[producer_name] = hashlib.sha256(producer.read_bytes()).hexdigest()
    stamp = producer.stat()
    require(producer_stamp == (stamp.st_dev, stamp.st_ino, stamp.st_size, stamp.st_mtime_ns, stamp.st_ctime_ns), 'Producer changed during read')
    fingerprints[producer_name] = producer_stamp
    db = adapter.resolve_db(ROOT / 'uc-library', args.registry_db)
    with closing(orm.Unit(db, write=args.apply)) as unit:
        c = unit.raw
        schema.require_current(c)
        require(adapter.generation_guard(c) == proposal['expected_registry_guard'], 'Registry guard changed; prepare a reviewed successor')
        task = c.execute('SELECT t.* FROM catalog_tasks t JOIN catalog_symbols s ON s.anchor=t.anchor WHERE s.elf=? AND s.mangled=?', key).fetchone()
        require(task is not None, 'Missing exact catalog task')
        task = dict(task)
        expected = update['expected_catalog_task']
        require(all(task[k] == expected[k] for k in ('revision', 'state', 'owner', 'batch')), 'Task revision/state/custody changed')
        require(hashlib.sha256(task['notes'].encode()).hexdigest() == expected['notes_sha256'], 'Task notes changed')
        require(c.execute('SELECT 1 FROM records WHERE elf=? AND mangled=?', key).fetchone() is None, 'Original is already admitted')
        history = [dict(r) for r in c.execute('SELECT o.* FROM implementation_observations o JOIN implementation_runs u ON u.id=o.run_id WHERE o.elf=? AND o.mangled=? ORDER BY u.rowid', key)]
        before_history = [r for r in history if r['run_id'] != run['id']]
        require(before_history and digest(before_history[-1]) == update['expected_previous_observation_sha256'], 'Latest prior observation changed')
        previous = before_history[-1]
        require((previous['source_presence'], previous['build_presence']) == (new['source_presence'], new['build_presence']), 'Historical source/build facts changed')
        existing = c.execute('SELECT * FROM implementation_runs WHERE id=?', (run['id'],)).fetchone()
        if existing:
            require(dict(existing) == run, 'Existing run has different metadata')
            expected_observation = dict(new, run_id=run['id'])
            require(history[-1] == expected_observation and sum(r['run_id'] == run['id'] for r in history) == 1, 'Existing successor differs or was superseded')
            require({r['path']: r['sha256'] for r in c.execute('SELECT path,sha256 FROM implementation_bindings WHERE run_id=?', (run['id'],))} == bindings, 'Existing run metadata bindings differ')
            unchanged()
            unit.rollback()
            applied, idempotent = False, True
        else:
            require(history[-1]['run_id'] == update['expected_latest_run_id'], 'Unexpected latest run')
            view = c.execute('SELECT next_action FROM symbol_implementation_status WHERE elf=? AND mangled=?', key).fetchone()
            require(view is not None and view[0] == update['old_action'], 'Obsolete action is no longer current')
            unchanged()
            if args.apply:
                unit.session.add(orm.ImplementationRun(**run))
                unit.session.flush()
                unit.session.add(orm.ImplementationObservation(run_id=run['id'], **new))
                unit.session.add_all(orm.ImplementationBinding(run_id=run['id'], path=name, sha256=value) for name, value in bindings.items())
                unit.session.flush()
                require(adapter.generation_guard(c) == proposal['expected_registry_guard'], 'Admission/history changed during metadata append')
                require(dict(c.execute('SELECT * FROM catalog_tasks WHERE anchor=?', (task['anchor'],)).fetchone()) == task, 'Task mutation forbidden')
                require(dict(c.execute('SELECT * FROM implementation_observations WHERE run_id=? AND elf=? AND mangled=?', (previous['run_id'], *key)).fetchone()) == previous, 'Historical observation changed')
                require(c.execute('SELECT next_action FROM symbol_implementation_status WHERE elf=? AND mangled=?', key).fetchone()[0] == 'review_existing', 'New action not exposed')
                unchanged()
                unit.commit()
            else:
                unit.rollback()
            applied, idempotent = args.apply, False
    print(json.dumps({'applied': applied, 'dry_run': not args.apply, 'idempotent': idempotent, 'observations': 1, 'implementation_run': run['id'], 'task_revisions_state_notes_owner_batch_preserved': True, 'readiness_declarations_providers_claims_unchanged': True, 'archives_builds_native_tests_executed': False}, indent=2))


if __name__ == '__main__':
    main()
