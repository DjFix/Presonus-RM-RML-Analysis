# Scoped22 implementation metadata

`append_exact22_observations.py` is a dry-run-default, append-only ORM operator.
It supports only immutable PLAN22-02 (original15 plus required provider7). It
never invokes the global `implementation_presence.import_report` fallback.

A final request must have `approved: true`, exact post-admission
`expected_registry_guard`, actual `observed_at`, the fixed `{path, sha256}`
`scope_plan`, final approved `root_entry_review`, hash-bound
`supporting_evidence`, and exactly22 `rows`. Each row contains original ELF/name,
`expected_record` (`status`, canonical metadata JSON SHA, and current actual
`validation: {path, sha256}`), expected latest observation (`run_id`, canonical
whole observation-row SHA, or null), explicit `next_action`, and concrete reason.
The current record's actual metadata validation reference is authoritative;
do not assume it points to central proof rather than an admitted fragment.

Before opening SQLite it verifies input hashes, resolves hash-bound compact
source maps, checks each exact proof function's compiled/mangling flags and its
actual canonical source SHA. Inside one guarded transaction it rechecks the
registry, original catalog identities, all22 current records/proofs and latest
observation hashes. Apply adds only ImplementationRun, ImplementationObservation
and ImplementationBinding ORM rows. It never mutates readiness, declarations,
tasks, claims or other originals. Existing identical latest run is idempotent;
a changed or superseded run rejects. Dry-run rolls back. Source/build presence
literals match the maintained operator: `source_files_observed` and
`definition_observed`.

Exactly managerC1/C2 plus savePreset/saveScene retain
`repair_behavior_mismatch`; the separate ordinary return12 declaration audit
uses the maintained `uc-library/tools/registry/declaration_status.py` after
admission. Constructors are never labelled return-unresolved. Behavior and
return limitations remain separate. Original4/adjunct37 have no request rows and
receive no new unknown observations or changed histories.

```sh
uc-library/.venv/bin/python -B tools/reconstruction_admission/append_exact22_observations.py \
  --request FINAL-APPROVED-REQUEST.json --expected-request-sha256 EXACT_SHA
# Root-authorized apply adds --apply only after successful dry-run and review.
```

Draft requests under `evidence/recovery/2026-12-04/final22-postadmission-metadata01/`
have unresolved guard/proof fields and `approved: false`; they cannot be applied.
They require a new immutable successor after actual readiness admission.

Regression tests use project-local synthetic SQLite fixtures, never operational
SQLite or production reconstruction evidence:

```sh
uc-library/.venv/bin/python -B -m unittest discover \
  -s tools/reconstruction_admission -p test_exact22_observations.py -v
```
