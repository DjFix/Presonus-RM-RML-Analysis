"""Read exact frozen original653/adjunct49 cohorts from operational SQLite."""
from contextlib import closing
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'uc-library/tools/registry'))
import adapter
import orm


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    base = ROOT / 'evidence/recovery/2026-12-03/implementation-intake-plan-final'
    predecessor = base / 'continuation-after-fifth/presence-consistency-audit/SNAPSHOT02.py'
    inputs = [('original653', base / 'objective-audit/ORIGINAL653.json', 653),
              ('adjunct49', base / 'objective-audit/ADJUNCT-IDENTITIES.json', 49)]
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    selected = {}
    bindings = []
    for group, path, count in inputs:
        identities = json.loads(path.read_text())
        assert len(identities) == count
        assert len({(r['elf'], r['mangled']) for r in identities}) == count
        bindings.append(dict(cohort=group, path=str(path.relative_to(ROOT)), sha256=digest(path)))
        for row in identities:
            selected.setdefault((row['elf'], row['mangled']), []).append(group)
    keys = [dict(elf=e, mangled=m, cohorts=c) for (e, m), c in selected.items()]
    sql = """WITH selected AS (
      SELECT json_extract(value,'$.elf') elf, json_extract(value,'$.mangled') mangled,
             json_extract(value,'$.cohorts') cohorts FROM json_each(?)
    ) SELECT q.elf,q.mangled,q.cohorts,s.anchor,r.status,r.proof
      FROM selected q LEFT JOIN catalog_symbols s ON s.elf=q.elf AND s.mangled=q.mangled
      LEFT JOIN records r ON r.elf=q.elf AND r.mangled=q.mangled ORDER BY q.elf,q.mangled"""
    with closing(orm.Unit(adapter.resolve_db(ROOT / 'uc-library'))) as unit:
        rows = [dict(r) for r in unit.raw.execute(sql, (json.dumps(keys),)).fetchall()]
        unit.rollback()
    assert len(rows) == len(keys)
    counts = {name: dict(total=0, ready=0, pending=0, not_admitted=0, admitted=0) for name, _, _ in inputs}
    for row in rows:
        assert row['anchor'] is not None, row
        row['cohorts'] = json.loads(row['cohorts'])
        status = row['status']
        assert status in (None, 'ready', 'pending'), status
        for group in row['cohorts']:
            counts[group]['total'] += 1
            counts[group][status or 'not_admitted'] += 1
            counts[group]['admitted'] += int(status is not None)
    result = dict(version=1, created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  kind='exact_original653_adjunct49_readback', database_writes=False,
                  query_count_for_cohort=1, cohort_bindings=bindings,
                  predecessor=dict(path=str(predecessor.relative_to(ROOT)), sha256=digest(predecessor)),
                  producer=dict(path=str(Path(__file__).relative_to(ROOT)), sha256=digest(Path(__file__))),
                  counts=counts, rows=rows,
                  limitations='Readiness membership only; no new freshness, behavior, ABI, or hardware claim.')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as output:
        output.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps(counts))


if __name__ == '__main__':
    main()
