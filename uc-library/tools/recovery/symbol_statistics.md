# Symbol statistics from the operational registry

Run from the repository root:

```sh
uc-library/.venv/bin/python uc-library/tools/recovery/symbol_statistics.py report
```

Refresh the generated statistics section of the canonical tracker with:

```sh
uc-library/.venv/bin/python uc-library/tools/recovery/symbol_statistics.py report --update-symbols
```

This preserves the detailed extraction/behavior evidence sections. The full
`generate_symbol_tracking.py` generator delegates its summary to the same SQL
implementation; it no longer renders its old range-based reconstruction table.
Run this update after registry changes before committing a checkpoint. SQLite
is always the live state; the Markdown tables are a generated snapshot.

Optional `--registry-db /absolute/path.sqlite` selects an isolated registry;
`--json-out temp/recovery-work/symbol-statistics/new-report.json` saves a new
report without overwriting an older result. Both Markdown tables are printed.

The command resolves ACTIVE.json through the shared registry adapter and uses
the existing ORM read transaction. It reads only narrow catalog/status/provider
columns, closes the snapshot, then aggregates them with SQL in memory. No graph,
compiler, proof hashing, JSON provider fallback, migration or database write
occurs during reporting.

## Counting rules

- The first table counts distinct `(ELF SHA256, original mangled name)` among
  catalog `STT_FUNC` rows. Duplicate catalog occurrences do not add credit.
  Zero-size functions are included, matching the conversational table. Data,
  file symbols and other ELF symbol kinds are excluded.
- The second table groups by exact original mangled name and partitions names
  into names exclusive to each binary and names shared by multiple binaries.
  Each name belongs to exactly one row; every column sums to the union row.
  This is name deduplication, not reviewed implementation equivalence. Constructor
  variants, thunks and aliases with different names remain separate.
- In the union the compatibility field `reconstructed` counts a name only when
  **all** its ELF identities have ready/pending records. All-ready means ready;
  a complete group containing a pending record remains pending. Neither field
  establishes completed implementation or a declaration-only blocker. Partially admitted names remain in the
  remaining column and are additionally counted in `partial`.
- Core follows both `core-source-provided` and `core-deferred` catalog policies.
  This means source-provider routing, not completed binding/ABI validation.
  libpng/zlib use exact imported ELF/name/address bindings, including internal
  functions. Unknown libraries are not guessed and remain in the remainder.
- Library/admitted overlaps and incompatible same-name library ownership fail
  explicitly instead of subtracting twice or inventing a unique-function count.
  Counts do not assert fresh proof, native equivalence or hardware validation.

## ORM import and migration

`tools/registry/schema.py` revision `0003_provider_definitions` adds two ORM
tables: `provider_imports` (hash-bound full original document/provenance) and
`provider_definitions` (normalized exact identities, size, section and library).
Both are append-only. No existing catalog/readiness rows are rewritten.

Before an explicit upgrade, retain a consistent SQLite backup. The migration
runner creates one by default. `--reuse-backup` accepts an already requested
backup only after verifying it equals the locked working database; it never
overwrites the backup or silently accepts a stale one.

```sh
uc-library/.venv/bin/python uc-library/tools/registry/schema.py \
  --db /absolute/working.sqlite --backup /absolute/backup.sqlite \
  --reuse-backup --apply
uc-library/.venv/bin/python uc-library/tools/recovery/symbol_statistics.py import-providers \
  --manifest /absolute/archived-provider.json --sha256 EXPECTED_SHA256
```

The importer validates all original ranges against the catalog and uses
`orm.Unit`/SQLAlchemy models for one atomic transaction. Reimporting identical
evidence is idempotent; conflicting ownership requires explicit reconciliation.
Consumers use `tools/registry/providers.py`, pinning the import SHA256. They do
not reopen the JSON file. The original JSON may be archived outside the project;
its historical source path and exact contents stay in SQLite provenance.

Maintained consumers are `packet_planning/packet_cycle.py` and
`reconstructed_library_callers.py`. The planner's module family was moved with
it; its historical runtime data remains under the original `temp/` path.
`reconstructed_library_callers.py --out PATH` performs its explicit native-index
analysis; merely importing the module or requesting `--help` does not run it.

Migration/import/move receipts and the initial report are under
`temp/recovery-work/symbol-statistics/`. Original producer bytes are preserved in
project trash with exact paths/hashes in `SCRIPT-MOVES.json`, not relabelled as
having executed the new maintained code.

## Operational consumers

Current entrypoints read the operational database selected by ACTIVE.json
(or an explicit test database); they never overlay historical admission JSON:

| Entrypoint | SQLite input / output |
| --- | --- |
| symbol_statistics.py report | canonical totals and disjoint unique-name groups |
| count_current_unique.py | same report schema; old fixed-workload schema is retired |
| generate_checkpoint.py | admitted identities plus shared canonical statistics |
| generate_symbol_tracking.py | shared totals; fresh source/range validation separately |
| generate_hal_symbol_tracking.py | SQL catalog and admitted statuses; scoped HAL selection |
| uc_registration_map.py | SQL catalog and admitted registrations, without candidate fragments |
| audit_role_build.py | admitted SQL identities and role ownership |

The existing SQLite admission, packet-planning, provider and current role-audit
adapters remain authoritative. Transaction row counts, task-state monitoring and
bounded HAL/registration counts describe their explicit scope; they are not
alternative whole-project reconstruction statistics.

Historical fixed-batch count_*, apply_*, admit_*, preflight_* scripts and old
role-audit variants are retained as evidence producers, not supported current
operational entrypoints. Do not run them against the live checkout, restore
their legacy JSON inputs, or use their hardcoded totals. A new current consumer
must use the registry adapter and this report generator; historical scripts
require explicit migration and review before reuse.

Immutable ELF inventories, native observations, test fixtures and unadmitted
handoff fragments remain evidence. Their existence does not establish current
admission. Generated coverage/checkpoint JSON and Markdown are disposable views,
never input registries. HAL extraction/export flags not read from validated
evidence are null / “not evaluated”, not a fabricated negative result.
Historical observations in ACTIVE.json are labelled as such; it selects the
database and does not provide current counts.

## Recursive namespace/class scope report

Run from the repository root:

    uc-library/.venv/bin/python uc-library/tools/recovery/symbol_scope_statistics.py --output-dir temp/recovery-work/symbol-statistics/scopes-NEW

The output directory receives scopes.md and scopes.json (existing files are
never overwritten). Trees cover each binary, the disjoint binary-only and shared
name groups, and the exact-name union. Every node includes its descendants.
Do not add parent and child totals together.

Catalog demangled names provide lexical scope nesting, but do not prove which
components are namespaces or classes. Template argument types and function
parameters are not hierarchy edges. Unresolved or inconsistent names remain in
an explicit bucket; C/global functions have a separate bucket. No symbol is
dropped. Every root partition is checked against the same canonical SQL totals
for every status/library column. No DB migration or graph refresh is required.

## Admission is not implementation presence

`remaining` / «Не принято без библиотек» counts original identities without a
ready/pending admission, after exact provider exclusion. It must never be
labelled «код не написан» or used alone to assign reconstruction from scratch.
Catalog task states (`todo`, `assigned`, `done`) are not implementation proof.

For a read-only presence audit, use `implementation_backlog.py` with the current
Linux source snapshot, build directory and a completed list of HANDOFF.json
paths. It compares exact catalog names per binary role with defined function
symbols in the canonical archives and checks production-source hashes of
structured worker handoffs. The report lists every original identity and source
location. Keep these observations separate:

- compiled definition exists in the canonical role archive;
- a worker handoff retains matching production source bytes;
- only historical/stale handoff evidence exists;
- no presence evidence found in the searched inputs (unknown, not proven absent).

A definition or handoff is not semantic validation or readiness admission.
Unsupported historical handoff schemas remain explicit coverage gaps. Reports
are timestamped observations, not an alternative live registry. SQLite remains
authoritative for original identities, ownership and admission.

## Rendering admission statuses without inferring the blocker

Markdown tables label the existing SQL/API fields `ready`, `pending` and
`reconstructed` as «Статус ready», «Статус pending» and «Всего ready + pending».
The schema, JSON keys, aggregation rules and arithmetic are unchanged.
`reconstructed` is a compatibility name for ready + pending admission records,
not a fresh implementation-completion claim. The scope reporter uses the same
status labels and shared explanation.

A pending record may require behavior correction, implementation/provider work,
lifecycle validation or declaration evidence. For example, an explicit behavior
mismatch demotion must remain such a mismatch; it must not be recast as
`return_type_unresolved`. Read the exact identity's current proof and append-only
history to determine its action. This rendering change creates no assessments.

The declaration-status table is an independent axis for pending records, not an
exhaustive list of their blockers. The implementation-presence/next-action table
selects `not_admitted` identities plus pending identities whose latest stored
observation explicitly requests `repair_behavior_mismatch`; it is not an exhaustive
list of pending implementation actions. Neither table substitutes for identity-level history.

## Explicit pending behavior-repair view migration

Revision `0006_implementation_pending_actions` is a new backed-up Alembic step;
it does not rewrite revision 0005. It requires the exact normalized 0005 view
definition before replacing that view in the existing guarded ORM transaction.
Only a latest stored `repair_behavior_mismatch` observation on a pending record
is exposed as that action; no new observation or declaration assessment is
inferred. Ready still maps to `none`, provider routing and all other precedence
remain unchanged. The compatibility fallback `review_declaration` for other
pending records is a legacy action label, not evidence that declarations are
their sole remaining issue. The independent assessments and identity history
remain necessary.

The existing explicit schema-upgrade operator requires an independent working
copy, consistent backup, lock/fingerprint checks, and append-only migration
journal. Root must review/retain a backup before applying this migration.
No operational database is upgraded by the report or by this proposal.
