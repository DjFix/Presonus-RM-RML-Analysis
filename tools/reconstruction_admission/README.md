# Post-integration admission metadata

These maintained entrypoints assemble evidence after Linux validation. They do
not build production code, rerun native targets, or admit SQLite records.

They live at the repository level because the UC integration snapshot includes
all files under `uc-library/tools/`. Adding a report assembler to that frozen
snapshot after validation would invalidate its own input evidence. These tools
instead bind their actual producer and shared-validator hashes in their outputs,
and use the unchanged UC validators to check the captured inputs. No freshness,
behavior, symbol, formatting, installed-role, or admission check is bypassed.

- `assemble_next24.py`: the reviewed 24-identity cohort.
- `assemble_mixer_local5.py`: the five reviewed local-class destructor identities.
- `reviewed_phase_chain.py`: validates actual successful phases across preserved
  failed invocations and a separately identified remaining-phase executor.

Use the project Python environment and each entrypoint's `--help`. Inputs require
Root-reviewed exact entries and a completed integration receipt. Original failed
logs remain unchanged. Copied supporting documents carry source/copy hashes;
copying them never claims another execution. The local5 metadata successor may
relocate only a journal prefix whose exact bytes match its original recorded hash.

Regression tests:

```sh
uc-library/.venv/bin/python -B -m unittest discover \
  -s tools/reconstruction_admission -p 'test_*.py'
```

Existing UC assembler bytes remain frozen historical inputs for this integration.
The operational entrypoints for this cohort are the scripts in this directory.
Generated fragments still require the canonical readiness merger's dry-run and
SQLite admission; successful assembly alone changes no reconstruction status.

`plan_memberships.py` captures a pre-edit, read-only bulk dependency cohort:

```sh
uc-library/.venv/bin/python -B tools/reconstruction_admission/plan_memberships.py \
  --paths evidence/recovery/DATE/BATCH/PROPOSED-PATHS.json \
  --context-audit evidence/recovery/DATE/PRIOR/AUDIT.json \
  --expected-guard EXACT_OPERATIONAL_SQLITE_GUARD \
  --out evidence/recovery/DATE/BATCH/membership-capture
```

`--paths` is a JSON array of unique repository-relative `uc-library/` paths.
`--context-audit` is a prior audit with `records` containing exact
`original_elf_sha256` and `mangled` keys. Its identities are retained even when
not direct members of the proposed paths. The planner joins all normalized
binding fields, closes its SQLite snapshot, then hashes each distinct path
once. Outputs distinguish ordinary source scope from sealing metadata and
retain version IDs, set membership and historical digests. It makes no writes
to SQLite and does not copy the database, read archives, configure, build or
execute tests. Runtime-only checker policies can have no normalized SQLite
membership: review their real configured callers separately. Preserve every
prior identity-to-test association, including multiple tests for one identity.
A pre-edit capture is not final proof: after sealing, compare every captured
version again and review all changed metadata dependencies explicitly.

`avb_archive_successor.py` retains the UC operator's archive/member, role-link,
compile/dependency, provider and explicit Root review predicates. The additional
`--prior-manifest-name` and `--successor-manifest-name` arguments name a specific
preserved predecessor and a new successor. `prepare` reads released build
outputs and creates isolated role relinks; `seal` requires an exact Root review.
Neither phase executes the 33 native/provider replay tests or admits readiness.
Its relocation and initial use are bound under
`evidence/recovery/2026-12-04/final15-provider-successors01/`.

Once an evidence candidate's path and SHA-256 have been sent for review, preserve
that pathname's bytes. Any added receipt, corrected mapping or changed producer
requires a distinct successor pathname, a predecessor path/hash reference, and
exclusive output creation (`open('x')`). Do not overwrite a referenced candidate
with a corrected result. Verify the predecessor digest before producing its
successor; keep the old producer bytes if its working path must change.

## Final15 checkpoint operators

`assemble_final22.py` assembles the current original15 plus seven required
provider identities after a successful fresh full2114 integration. It preserves
Root classifications and separate behavior/declaration limitations. See
`FINAL22-REVIEW.md`. Storage child handoffs retain their actual aggregate
acceptance chain; system compiler headers are separately hash-bound and never
presented as repository sources.

`append_exact22_observations.py` appends source/build observations and reviewed
next actions only after readiness admission. Its default is dry-run. See
`EXACT22-OBSERVATIONS.md`; declaration assessments use the existing registry
operator separately. Neither operator starts another reconstruction batch.

The unused six-guard bounded-resume prototype was archived without execution;
its preserved move manifest is under
`evidence/recovery/2026-12-04/final15-bounded-preflight01/UNUSED-PROTOTYPE-MOVE.json`.
The final checkpoint uses the actual complete full2114 run.
