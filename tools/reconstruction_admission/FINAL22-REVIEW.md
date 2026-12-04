# Exact22 metadata review contract

`assemble_final22.py` is staged, unexecuted assembly code. It currently accepts
only a genuine terminal fresh full2114 run from `validate_linux_integration.py`.
It rejects unions, inherited/successor phases, old2107 totals, filtered CTest and
missing UpgradeTask3/Mixer5 installed roles. Do not execute it against the live
or failed final15 run. Any reviewed bounded-successor completion support requires
an explicit later change and regression tests; an old failed run must remain raw.

Read-only help and synthetic guard tests:

```sh
uc-library/.venv/bin/python -B tools/reconstruction_admission/assemble_final22.py --help
uc-library/.venv/bin/python -B -m unittest discover \
  -s tools/reconstruction_admission -p test_final22.py -v
```

Future CLI requires `--plan PLAN22-02.json --entry-review REVIEW.json
--integration-evidence E --installed-prefix PREFIX --local-role-bundle BUNDLE
--output uc-library/validation/NEW_OUTPUT`. It creates fragments, never admits SQL.
Output must not exist. Referenced plans/reviews are immutable: use a successor
pathname and exclusive output creation for every correction.

The immutable unapproved scaffold is
`evidence/recovery/2026-12-04/final15-proof-plan01/review-scaffold01/ENTRY-REVIEW22-SCAFFOLD.json`.
It supplies actual22 original ELF offsets/range hashes, original15/provider7
cohorts, exact handoff keys, actual production objects and replay compile-entry
JSON references. All review booleans are false and classifications null. It is
not approved input. Raw combined Field/FXBook handoff notes are flagged as
cross-target context; Root must supply exact per-entry limitations and domain.
Generic earlier storage adaptation prose is not an exact per-entry finding.

A Root review must supply:

- `reviewed: true`, exact `plan_sha256`, `expected_suites: 2114`.
- `integration_completion: {path, sha256}` for terminal genuine E/COMPLETED.json.
- `detailed_test_log: {path, sha256}` for genuine E/LastTest-preserved.log.
  Preserve actual CTest detail before another CTest changes it. Every assigned
  test needs its unique passing block and exact final configured command.
- `network_binding: {path, sha256}` for the reviewed post-build binder document.
- `final_input_reviews`: current path/hash references including exact plan,
  CMakeLists and ProductionSourceGroups; retain required reviewed source/test,
  fixture, guard, policy and metadata successor inputs.
- Exactly22 `records`, keyed by `original_elf_sha256` + original `mangled`.

Each record must independently bind `handoff_key` and `handoff_ref` to that exact
plan entry. Required explicit true flags are `exact_entry_reviewed`,
`declaration_reviewed`, `source_port_reviewed`, `behavior_reviewed`,
`route_reviewed`, `handoff_note_scope_reviewed`, and `actual_intersection_reviewed`.
Supply nonempty `actual_intersection_domain`, exact reviewed `limitations`,
`handoff_note_scope_review`, `typed_receiver_and_argument_provenance`, and
`actual_lifecycle_or_behavior_domain`. Keep `native_equivalence_claimed: false`.

Classification is supplied by Root, never inferred:

- `classification`: `ready` or `pending`.
- `pending_reasons`: a distinct list from `return_type_unresolved` and
  `behavior_mismatch`. Pending must have at least one; ready must have none.
- `declaration_uncertainties`: explicit original declaration gaps; empty for ready.
  A return pending reason requires a concrete original return limitation.
- `native_behavior_differences`: independently recorded semantic differences.
  A behavior pending reason requires these plus `behavior_mismatch_review`.
  It does not require inventing a declaration gap. Ready with an intentional
  bounded difference requires explicit `bounded_adaptation_reviewed: true`.
- Constructors/destructors cannot use return-type pending. Network manager C1/C2
  in this immutable plan cannot become ready from tagged local-listener empty
  state: pending behavior mismatch and `provider_initialization_review` are
  required. Root's source review remains separate from return uncertainties.

Production and route fields: `production_body: {source, object}`, `executable`,
exact assigned `canonical_tests`, `replay_compile_entries: [{path, sha256}]`, and
`route.kind` (`direct_transfer`, `direct_alias_transfer`, `typed_vtable_slot`, or
`checked_canonical_replay`). Direct routes also bind `caller_object`, its SHA and
optional `alias_symbol`; actual relocation and alias-address checks run. Checked
routes require Root's real typed receiver/argument/entry/behavior evidence;
emitted symbol presence alone is insufficient.

Native fields: `native_expected: {path, file_offset, range_sha256}` plus
`native_expected_provenance: {path, sha256}`. The assembler verifies the whole ELF,
exact original name/address/size/section and each distinct range separately.
No Core bodies are recovered, no new native execution is claimed.

Evidence fields: nonempty `evidence: [{path, sha256, actual_per_run_receipt?}]`.
Storm/Field/FXBook and Network use `receipt_kind: actual_per_run_json`; mark actual
full-phase JSON receipts and bind their true final-test-window provenance. Storage
uses `receipt_kind: actual_full_ctest_blocks`: its unchanged adapter emits no JSON
receipt, so genuine full-run pass blocks plus actual driver entries/fixtures are
bound rather than fabricating a receipt. Storage real queue/file/failed-handler
ownership assertions remain in the actual replay; Root's domain must retain
native/parser/invalid-input and failure-adaptation differences.

Network is special: post-build binder records contain BOTH canonical production
objects and instrumented observation objects. The assembler separately validates
both against live compile/depfile/source/link records. Only observation objects
are direct executable inputs. It rejects labelling canonical production objects
as executed. Output records `canonical_production_executed: false` and separate
`instrumented_observation_executed: true`, while checking installed-role archives
contain the actual canonical production objects. No original layout/interface/
ARM ABI credit follows from these source-port observations.

Role gates require explicit fresh UpgradeTask3 and Mixer5 phases, the exact finite
provider manifest, both receipts from this actual run, and unchanged maintained
finite-provider verifiers for UC/CS18/RM installed archives. Reuse or metadata
successors for those fresh role executions are rejected. No readiness can be
inferred from successful metadata assembly; guarded merger dry-run/admission and
tracker updates remain Root-owned.
