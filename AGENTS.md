# Firmware extraction and C++ reconstruction policy

These rules apply to recovery of the PreSonus mixer/surface applications and
their UC, DICE, audio, panel, hardware and supporting functions.

## Preserve symbol identity and C++ scopes

- Retain each original ELF mangled name verbatim, alongside its demangled name,
  address, size, section, firmware version and input ELF SHA-256. Never replace
  an original name with a generated friendly name in the recovery manifest.
- Reconstructed original interfaces and implementations must retain the
  original, case-sensitive C++ namespace and class scopes: for example
  `Presonus::UC::DicePacketQueue`, `Presonus::DICE::SysexPacket` and `Core`.
  Put buildable definitions inside their corresponding namespace/class scopes.
  A qualified name printed by a decompiler is not a recovered class definition.
- Place buildable implementations directly under `src/` (for example
  `src/Presonus/UC/`); do not add a `src/recovered/` directory component.
  Public include directories must also omit `_recovered` suffixes.
- Preserve the recovered parameter types, const/reference/pointer qualifiers,
  overloads, member/static distinctions and C linkage where evidence establishes
  them. Do not infer return types, class fields, inheritance, ownership or static
  membership from a mangled name alone; record unresolved details explicitly.
- Track constructor/destructor variants, aliases and compiler thunks by their
  original symbols. Shared entry addresses may share code/pseudocode, but every
  symbol's byte range must be checked separately. Do not invent ordinary C++
  method names for compiler-generated ABI variants.
- Check the compiled symbols of reconstructed implementations against the
  original mangled names with a suitable symbol tool. Account explicitly for
  object-format decoration, such as Mach-O's extra leading underscore.
- Portable convenience APIs may use a separate namespace, such as
  `presonus::uc`, but must be identified as independent wrappers. They do not
  replace the recovered original namespaces or establish original ABI fidelity.
- Matching names is not proof of binary compatibility. Distinguish a portable
  source port from an ARM32 ABI-compatible implementation; claim layouts,
  calling conventions and binary interoperability only with matching evidence.
- Use filesystem include paths with consistent actual casing on macOS and Linux.
  Do not create case-only sibling directories on a case-insensitive filesystem;
  filesystem path casing does not change the required original C++ namespace.

## Core upstream source policy

- Read [Core framework lineage and API comparison](docs/core-framework-lineage.md)
  before Core recovery or integration. The captured earliest public release is
  CCL 5.0.0, commit `e8cbdea4a4a20e15111f5a690798a259c0374b31`; verify it from
  fetched Git history. The historical report also compares CCL 5.2.0; the
  completed 5.0.0 mapping is in the recovery library's
  `validation/core-upstream/source-map/`. Reuse that hash-bound evidence rather
  than repeating the historical comparison.
- Do not reconstruct Core implementation source from firmware binaries. Use
  the pinned official CCL source under `third_party/` and bind recovered
  application code to its actual types and implementations. Preserve upstream
  namespaces, source, commit identity and license notices.
- Replace unresolved Core dependency hooks with real CCL-backed adapters where
  an appropriate API exists (sockets, locks, buffers, containers, clocks and
  parameters). Do not define fake Core classes or legacy Core implementations.
  Test doubles may capture boundaries but are not production Core providers.
- Match the selected release's real declarations and implementations against
  original ELF symbol identities and compiled mangling. Skip manual recovery
  for source-provided matching APIs; reconstruct remaining app-specific work.
  Preserve original symbol/version/hash records and explicit API differences.
- Where upstream Core differs, prefer source-based behavior and record any
  app-specific adaptation as an intentional source port. Do not label matching
  mangling or available upstream source as original binary-behavior, layout,
  ARM ABI or hardware verification. Unencoded original return types remain
  unresolved unless independently established.
- Keep Core binary decompilation excluded. Actual CCL source integration and
  application bindings are authorized and required. Track source-provided methods separately from validated portable
  reconstructions and unresolved app-specific dependencies.

## libpng and zlib source providers

- Use official upstream source for libpng and zlib, as for Core. Before assigning
  reconstruction, check whether the original belongs to either library, including
  internal or static helpers. For a confirmed match, use the pinned implementation
  and retain the original ELF identity and binding evidence. Never manually
  reconstruct a vendor body or count its source binding as a recovered application
  function. Application-owned callers, wrappers and adaptations remain eligible.
- For CS18AI surface 13840 use libpng 1.6.10 at
  `third_party/libpng-reference-1.6.10` (commit
  `4df37bfa4f79dcd742fca6155e26b8d37b591c30`). For both that surface and
  RM/RML mixer 13731 use zlib 1.2.11 at `third_party/zlib-reference-1.2.11`
  (commit `cacf7f1d4e3d44d871b605da3b647f07d718623f`).
  Keep upstream licenses and commit pins. Recheck other firmware versions or
  binary roles against their own version APIs, constants and symbol inventories.
  A matching name alone does not establish origin, configuration or ABI.
- When integrating an application dependency on these libraries, build or link
  the applicable pinned source provider and verify the resulting binding.
  Keep missing exports, version-specific differences and adapter work explicit.

## Share client/server reconstruction where supported

- Before introducing separate client/server source folders, compare exact
  mangled-symbol intersections and existing non-Core decompiler patterns for
  the selected binaries. Record denominators, normalization rules and concrete
  differences; similarity alone is not semantic or ABI verification.
- Recover a shared implementation once. Preserve per-binary original identities
  and evidence, and retain distinct original namespaces through thin original
  interfaces plus an explicitly independent common helper when appropriate.
- Prefer a common source library with separate CMake client/server targets when
  measured overlap supports it. Keep proven role-specific behavior explicit;
  do not create stub applications or rename original symbols merely to obtain
  two build targets. Core continues to come from CCL source.
- The active build uses `cmake/ProductionSourceGroups.cmake`: add each new
  production CPP to exactly one common/CS18/RM OBJECT partition. Keep shared or
  mixed units common; classify exclusive units from original symbol ownership
  and native dependency evidence. Do not add CPP bodies directly to archive
  facade targets or duplicate them for both roles. Keep explicit public header
  lists consistent and replay the per-role archive/compile-once audit.

## Automatic C++ formatting

- Always run an automatic syntax formatter on reconstructed `.cpp`, `.hpp` and
  `.h` files before their final build, validation replay or readiness seal.
  Use the project's configured C++ formatter. If none is configured, use
  `clang-format --style=file --fallback-style=LLVM -i` on explicit source paths.
- Verify the same paths with `clang-format --style=file --fallback-style=LLVM
  --dry-run --Werror`. Record the formatter version in the validation evidence.
  If the formatter is absent, install it in the project-local tool environment;
  do not silently skip formatting.
- Format only the reconstructed files in scope; preserve unrelated/vendor code
  and raw, unvalidated decompiler output. A formatter does not turn pseudocode
  into valid C++ and does not prove semantic or ABI equivalence.
- Format before recording source hashes. If formatting changes an already
  sealed source, replay the affected compile/symbol/behavior checks and reseal
  its current hashes before marking the function ready again.

## Keep an evidence-backed symbol tracker

- Linux on VM101 is the canonical validation target. Run reconstruction builds,
  formatter checks, symbol checks, behavioral replays and integration tests on
  Linux; skip further macOS builds/tests unless the user explicitly requests them.
  Ongoing editing and hash audits run on VM101; historical Mac data stays in backups.
- Preserve existing macOS evidence as historical results. Do not wait for or
  require a macOS replay before admitting Linux-validated work. The canonical
  `validation/integration.json` must contain the current Linux proof; retain
  `integration-linux.json` as its compatibility copy and archive prior proofs.

- Maintain a Markdown symbol tracker covering the entire requested workload,
  with per-binary function/data tables and links to recovery evidence. The
  canonical tracker is `uc-library/SYMBOLS.md` on VM101.
- Current catalog identities, reconstruction statuses and imported library
  ownership are authoritative only in the operational SQLite selected by
  `uc-library/validation/registry-sqlite/ACTIVE.json`. Markdown, coverage JSON,
  previous reports and chat totals are derived snapshots, never live state.
- Generate reconstruction statistics exclusively with
  `uc-library/.venv/bin/python uc-library/tools/recovery/symbol_statistics.py report`.
  Update the statistics section in `uc-library/SYMBOLS.md` with the same command
  plus `--update-symbols` after status/catalog/provider changes, before committing
  a checkpoint or reporting persisted current totals. Do not hand-edit totals or
  use the old extraction-range counting loop as the reconstruction summary.
  `generate_symbol_tracking.py` must delegate that section to the same SQL reporter.
- Count ELF functions by distinct `(ELF SHA-256, original mangled name)` over
  `STT_FUNC`, including zero-size entries. The unique-name table uses disjoint
  rows: CS18AI-only, RM/RML-only, and common exact mangled names. Common names
  are reconstructed only if every corresponding ELF identity is admitted;
  partial coverage stays in the remaining count. All-ready is ready; otherwise
  fully admitted mixed ready/pending groups are declaration-pending. Separate
  Core, libpng and zlib source routes; subtract their exact SQLite ownership,
  never guessed name prefixes. Different ABI/alias names are not merged without
  separate equivalence evidence. Each column must sum to the unique-name union,
  and total must equal reconstructed + libraries + remaining. SQL counts do not
  replace proof freshness, behavior, ABI or hardware validation.
- Keep operational audit plans compact: reference previous proofs and shared source
  maps by exact path and SHA-256 instead of embedding whole historical documents
  per symbol. Before writing a large cohort report, check its serialized size and
  deduplicate repeated payloads. Preserve identity coverage, hash checks and old
  evidence; do not solve duplicated metadata by dropping validation or targets.
- Update the tracker after each extraction/reconstruction phase. Use separate
  statuses for catalogued symbols, extracted bytes, verified bytes, exported
  pseudocode, compiled C++, mangling/namespace checks, behavioral validation and
  hardware validation. Record failures, pending work and bounded test domains.
- Verify extracted bytes against the SHA-256-identified source ELF using the
  symbol's actual section mapping and range. ELF symbol-table row numbers are
  not file offsets. Record zero-initialized `SHT_NOBITS` data separately.
- A decompiler export is unvalidated analysis evidence. Keep it separate from
  buildable sources, label it clearly, and do not mark a function ready merely
  because pseudocode exists or a stub compiles.
- Mark a reconstructed function ready only for the scope supported by its
  namespace/signature checks, reviewed implementation and behavioral evidence.
  Byte matches, roundtrip tests, loopback tests and ARM differential tests prove
  different things; do not substitute one for a broader completion claim.
- Preserve the full requested scope. Extract DICE first, then proceed through
  the remaining mixer/surface and supporting functions. Reuse completed work
  only after checking source identity and maintain explicit coverage of aliases.
- Keep background-job handles, logs and resumable state. Inspect a live job
  before retrying; an observation timeout alone does not justify restarting it.
- Preserve newly produced logs, fixtures, source hashes and validation proofs in
  a structured local `evidence/recovery/` tree on the analysis VM; reverse synchronization to Mac is no longer required.
  Capture new output going forward; do not spend time recovering historical logs
  instead of processing remaining symbols.
- Resume a completed worker with `collaboration.followup_task`; a message alone
  does not start an idle turn. Check the live agent status before counting that
  worker as active. Use `send_message` for coordination of already running work.
- During delegated work, assign separate class/namespace and file ownership.
  The coordinating agent integrates shared build files and the global readiness
  ledger so independent workers do not overwrite one another's results.
- Keep ready and declaration-pending ledgers disjoint, keyed by original ELF
  SHA-256 and mangled name. Pointer-valued/string behavior alone does not prove
  the original static pointer return declaration or character const qualification.
- The converted `merge_readiness.py`, `generate_symbol_tracking.py` and
  `generate_checkpoint.py` use the operational SQLite registry identified by
  `uc-library/validation/registry-sqlite/ACTIVE.json`. Use the shared registry
  adapter and an explicit database override for isolated tests. Do not fall back
  to, overwrite or refresh the preserved legacy ready/pending JSON implicitly.
  Explicit JSON imports create a new independent baseline and working generation;
  preserve meaningful task/history data by original identity and retain old DBs.
  Keep fresh proof/source/Core/format/integration checks, optimistic transaction
  guards, backups and append-only classification journals. Stale existing records
  must fail admission rather than disappear silently. Archive historical producer
  inputs with exact hashes and explicit provenance when their working paths change;
  never relabel a historical proof as having executed a newly changed producer.
  Other legacy JSON consumers require explicit migration before using them after
  SQLite admission changes. Operator and schema-upgrade instructions are in
  `uc-library/tools/registry/README.md`.
- Use the readiness merger's guarded `--demote` manifest for ready-to-pending
  transitions: previous proof hash, explicit reason and fresh pending validation.
  A validated explicit promotion must remove the old pending entry. Preserve both
  previous ledgers and classification journals; do not disguise demotion as stale
  source removal. Verify read-only preflight before actual admission.
- Constructor/destructor readiness must reflect actual variant and lifecycle
  observations. Record native C1/C2 aliasing explicitly while checking every
  original range separately. Validate D1/D0 target identities and actual
  deallocation/cleanup behavior; a manually appended delete event is not evidence
  that the native deleting destructor deallocated an object.
  When native insertion retains pointers and the native group destructor deletes
  every stored nonnull pointer, validate the production add-to-destruction path
  using heap objects and real destructor/deallocator observations. Test-only
  ownership insertion cannot establish production equivalence. Preserve failed
  insertion ownership and call order; label independent borrowing APIs explicitly.
- Before handing off active-source fragments, run `tools/merge_readiness.py
  --dry-run` with their ready/pending arguments on the analysis checkout.
  Preserve its output and expected totals. Include canonical proof flags,
  nonempty per-function validation domains, current formatting bindings and
  explicit repository-relative CCL dependencies. A green fixture replay alone
  does not prove that a fragment meets the readiness schema.

## Project trash and deletion approval

- Use `.trashes/` at the repository root as the project trash. During project
  housekeeping, move files selected for deletion there first, retaining their
  original paths relative to the repository root: `path/to/file` becomes
  `.trashes/path/to/file`. Do not discard existing work products directly.
- Record each move with its original path, trash path, size, SHA-256, timestamp
  and reason in a managed move manifest. Verify the moved bytes; preserve links
  to prior evidence and do not rewrite historical provenance cosmetically.
- Never overwrite an existing trash entry. If the original relative path is
  already occupied, use a dated batch directory inside `.trashes/`, retaining
  the complete original relative path beneath that directory.
- Permanently delete trash contents only after the user's explicit permission
  for that deletion. Moving something to trash is not permission to purge it.
- Keep trash contents outside Git. This policy does not authorize moving
  unrelated user files, firmware inputs or still-required evidence into trash.

## Working locations and firmware boundaries

- The canonical project is `/home/rs/projects/opencs/ai-line-analysis`
  on VM101, with `uc-library/` at its root. Work directly on VM101; do not run
  legacy Mac-to-VM or VM-to-Mac synchronization.
- Recovery operators are in `uc-library/tools/recovery/`. Runtime control
  and scratch use `temp/recovery-work/`; generated CTest work uses
  `temp/test-work/`. The complete former temporary tree is preserved at
  `evidence/recovery/2026-10-28/vm-migration/legacy-uc-recovery/`.
  Exact moves are recorded in the adjacent `relocation.json`.
- When a scratch script becomes a reusable operator or another working script
  imports it, promote it and its live module dependencies into
  `uc-library/tools/recovery/` before the next operational use. Do not keep the
  maintained implementation in `temp/`. Preserve prior producer bytes and hashes
  in a relocation manifest; historical proof snapshots are not working scripts.
- Use `uc-library/.venv/bin/python` and its CMake, CTest and clang-format
  for validation. Agent utilities are in `/home/rs/.local/bin`.
  The active Linux build is `temp/core-upstream/root-integration-01`.
- Historical chat paths and proofs retain their original provenance.
  Translate working paths using the relocation record; do not cosmetically
  rewrite historical proof files. Decode FPGA board photographs are in
  `images/board-attachments/` with a SHA-256 manifest.
- Extract UC launch is awaiting a directly approved user message to migrated
  thread `01a17fc6-3e44-7dd1-beb3-319f5d4d97a0`. Preserve the research pause
  until that launch message arrives. Then work directly on Linux with subagents,
  using this checkout and the existing proof/readiness workflow.
  Scoped exception: the user explicitly authorized one real reconstruction trial
  in the current graph-development chat on 2026-10-31, after ELF context and empty
  packet rejection are implemented. This authorization supersedes the destination
  chat restriction for that one trial only. That trial is now closed with two new
  C++ implementations and three compiled-pending ELF identities; evidence is in
  `evidence/recovery/2026-10-31/dependency-graph/live-trial-02/`. Do not start another
  reconstruction batch without a new user instruction.
- Use `docs/vm101-chats.md` for migrated destination thread IDs and explicit
  VM101 host links. Historical source IDs retain their original provenance.

- Keep temporary scripts, scratch files, archives and work products inside the
  project's `temp/`, never in system temporary directories. Maintained tools may
  live with the recovery library. The same rule applies on the analysis VM.
- Wait for an existing checkout to finish before modifying its tracked content;
  do not interrupt or replace a clone without authorization. A verified matching
  VM checkout may be used for analysis while the local clone is unfinished.
- Preserve existing guides, firmware inputs, completed exports and unrelated
  user changes. Record which checkout, ELF version and hash each result uses.
- Distinguish host application functions, embedded DICE/processor firmware and
  FPGA data. Extract blobs with their names, offsets, sizes and hashes; do not
  present them as recovered C++ functions without further architecture/layout
  analysis and validation.
- Analyze firmware programming/erase functions offline. Do not execute device
  update, erase or flashing operations as part of extraction or verification.
  Hardware interoperability testing is deferred until the devices are available
  and the user authorizes that testing.

## Approved efficiency trial

- The user approved process-audit recommendations 2, 3, 4, 6 and 9 on
  2026-10-27. Follow `docs/reconstruction-process-trial.md` for the next
  three completed batches: generated compact checkpoints, small disjoint
  candidate batches, consolidated scoped sync, phase/queue timing and compact
  conversational output with full logs retained.
- Preserve all existing formatting, full Linux tests, active-source proof,
  mangling, readiness, installed-role and mirror-audit requirements. Keep exact
  shell commands visible. These recommendations do not authorize the separate
  admission-runner/schema redesign or proof-reuse changes from the audit.

## Graph-selected context before reconstruction subagents

- The user authorized Memgraph context selection on 2026-10-31. Before delegating
  a reconstruction/research subtask, Root prepares a task with exact original
  ELF SHA-256 and mangled identities, namespace ownership and disjoint owned files.
  Run `uc-library/.venv/bin/python uc-library/tools/recovery/select_context.py
  prepare --task TASK.json --out temp/recovery-work/UNIQUE_PACKET`, then `dispatch
  --packet PACKET`. Use the generated `DISPATCH.json` as the arguments to
  `collaboration.spawn_agent`, normally with `fork_turns="none"`. Do not replace
  the packet with the whole coordinator chat or broad proof bundles.
- For parallel workers prepare all packets before edits, then use
  `batch-dispatch --packets PACKET... --out temp/recovery-work/UNIQUE_BATCH` before
  spawning the first worker. It rejects write/read dependency conflicts and mixed
  generations. Dispatch the sealed batch, not independently reselected contexts
  after another worker has begun editing. Root retains shared CMake/build files,
  global trackers, registry and final admission ownership.
- Workers read AGENTS.md, TASK.md, SOURCE_SLICES.md and CONTEXT.md. Use the bound
  ELF_CONTEXT.md supplies hash/range-verified native target bodies and typed
  one-hop relationships for unreconstructed methods. Each target must have a real
  source or native body; research mode and uncertainty_work never permit an empty
  packet. ELF SHA-256, firmware version, role and original range remain separate
  identities. Cross-version name correspondences are never execution edges.
  SQL symbol_resolution.strategy=external_source means use the pinned provider,
  not firmware recovery. Binding status verifies only its recorded scope; it is
  not readiness or proof of original return/layout/behavior/ARM ABI.
  baseline source snapshots if workspace files changed. Missing context is an
  explicit request to Root with a query, seed and reason; Root uses `expand`.
  `expand --baseline` is for an already dispatched task's frozen generation,
  never a claim that its graph describes newly edited source. No silent truncation
  or interpreting missing mappings as independence. Unmapped original symbols
  require an explicitly scoped research task, not an empty reconstruction packet.
- Memgraph is a derived code index; SQLite remains canonical for original
  identities, readiness and current proof links. Ordinary registry assignments
  do not invalidate code context. Selected target/evidence changes require a new
  packet. `prepare` automatically refreshes changed source/build observations and
  registers the new graph under a shared lock before selecting context. It reuses
  unaffected compiler observations; headers invalidate all captured dependent TUs,
  configuration changes and added/deleted source/header paths conservatively
  replay all current compile commands (including optional-include/glob cases).
  Prepare the next batch after the preceding workers finish editing. A failed
  refresh blocks preparation; a durable publication journal is retried on the next
  preparation. There is no ignore-staleness override. Registration must not
  bless source hashes that differ from the graph's captured inputs.
- This gate changes initial reading context only. Preserve all existing Linux,
  formatting, active-source, mangling, behavior, role and readiness gates. It
  does not release the Extract UC launch pause or authorize hardware work.
  Operator details: `dependency-graph/CONTEXT_SELECTION.md`.

## Worker delivery and automatic acceptance

- Reconstruction workers own the complete local cycle: original ELF range
  verification, C++ implementation, independent native/provider observations,
  replay fixtures, executable replay, formatting, compilation, mangling checks
  and local proof. Follow `docs/worker-handoff.md`, version 1. Deliver a
  hash-bound `HANDOFF.json`; prose alone is not a reconstruction handoff.
  Research-only tasks must explicitly report no reconstruction handoff.
- Workers use original ELF instructions as the native oracle, not expected
  values computed from their new C++ or decompiled pseudocode. Core continues
  to use the pinned official provider; no Core binary reconstruction. Record
  memory assumptions, stubs, coverage, unresolved declarations and exclusions.
  Prepare replay integration metadata without editing shared CMake or ledgers.
- Root reviews the bounded handoff and exact argv, then runs
  `uc-library/.venv/bin/python uc-library/tools/recovery/accept_worker.py
  --handoff PATH/HANDOFF.json --out temp/recovery-work/UNIQUE_ACCEPTANCE`.
  It checks hashes, runs format/compile/symbol/replay checks and records timings
  and logs. This executes worker code; it is not a sandbox or semantic reviewer.
  Local acceptance is not readiness admission. Root retains shared integration,
  canonical Linux/full CTest, installed-role/compile-once audits, fresh proof,
  guarded SQLite dry-run/admission, tracker and mirror audit. Preserve every
  existing gate; do not invent fixtures or rewrite a worker's native proof at
  Root merely to make admission pass. Return local failures to the owner.
- The user authorized a follow-up real reconstruction trial after completion
  of the Compare SQLite and Neo4j thread
  `01a18eec-1cfe-7962-8411-1bfd168bba4f`. This is conditional authorization,
  not an immediate batch launch. Record explicit completion evidence before
  starting; no new permission is needed once that condition is satisfied.
  Freeze infrastructure before measurement. Record Root and each worker's
  session ID, cumulative token baseline/end (cached input is a subset), wall
  timestamps and tool durations separately. Distinguish packet preparation,
  worker reconstruction, local acceptance, global integration and reporting;
  record overlaps, context requests, failed preparation and redundant checks.
  Infrastructure changes during the trial are separately charged, never hidden
  as ordinary reconstruction or omitted from whole-cycle totals.

## Unique ELF work before graph packets

- The derived unique-work index is selected by `dependency-graph/DEDUP_ACTIVE.json`.
  `select_context.py prepare` plans and claims one unique work item before source
  refresh/selection and includes all covered original identities in the packet.
  Name equality, exact bytes and shared portable implementation are distinct.
  Unresolved equivalence requires a research comparison; external providers use
  binding/adapter work. Existing canonical C++ goes to explicit
  `review_existing_result` audit/research, never repeated firmware reconstruction.
- Keep claims and their history. A failed prepare retains its claim. Inspect the
  live process/agent and resumable state before explicit release; timeout alone
  does not authorize stealing. Batch dispatch checks unique work identities in
  addition to file/dependency conflicts. Changed generations or decisions require
  re-preparation. No group automatically inherits readiness from a representative.
- Operator/schema details: `dependency-graph/DEDUPLICATION.md`. This gate does not
  authorize a new reconstruction batch or change the canonical readiness schema.

## Conversational reporting adjustment

- When the user says "ещё 60" or explicitly asks to continue another bounded
  pass, execute that pass without asking for the same confirmation again.
  Record its starting SQLite counts and remaining allowance in RESUME.json;
  automatic continuations consume that same allowance rather than restarting
  it. When the user reactivates the full four-stage goal, read that active
  objective before choosing a boundary. A completed historical allowance does
  not impose a new 60-item cap: continue the full objective unless the latest
  user instruction explicitly renews a bounded pass. Record the active scope
  and superseded boundary in RESUME.json; commits are checkpoints, not automatic
  pause requests. Verify the goal text and latest instruction before stopping. If the user corrects a mistaken stop with "я же написал", treat that as
  a direct continuation instruction and act immediately. A completed earlier
  allowance is not grounds to reject this new instruction. Before requesting
  clarification, check the latest explicit user instruction and saved pass
  identifier; do not loop through confirmation, idle continuations and blocked
  status. Stop at the agreed commit boundary with verified admission counts.

- The user requests status separately. Omit routine cycle/checkpoint reports and
  unsolicited progress counts. Keep required work updates and actionable blockers
  brief. Preserve all validation gates, evidence logs, generated checkpoints and
  symbol tracker updates; avoid repeated inspections solely for chat reporting.

## Production delivery priority — explicit user correction, 2026-11-04

These instructions preserve the user's operating intent across context
compression. They supersede earlier instructions to finish every target of an
old batch, close the remaining 20 targets before moving on, or finish performance
measurements before continuing production. All validation gates remain in force.

- Optimize for sustained, reproducible volume of accepted reconstruction per
  unit of elapsed time. Batch completeness is not a prerequisite for continuing.
  Use rolling production selections of 200 targets: if 150 pass all applicable
  gates, admit those 150, record the other 50 as unresolved with concrete reasons,
  and proceed to the next 200. Never hold accepted work or the next selection
  hostage to making an earlier batch reach 200/200.
- Preserve rejected/unresolved work, original identities, evidence and claims.
  Record the blocker, owner and concrete condition for retry. Do not delete work,
  silently release live claims, count failures as reconstructed, or repeatedly
  retry an unchanged blocker. Revisit parked work when its inputs change or its
  actual priority warrants it; it must not monopolize the production queue.
- Persist reconstruction remarks as reusable project history, including for
  accepted results: unresolved declarations, assumptions, bounded validation,
  observed discrepancies, failed approaches and concrete follow-up questions.
  Bind each note to the original ELF SHA-256 and mangled identity (and unique
  work item where available), with evidence/proof links, date, status and a
  resolution or retry condition. Use the existing operational SQLite history
  facilities and linked artifacts under `evidence/recovery/`; if the current
  schema has no suitable note field, retain a linked evidence record rather
  than blocking production on a schema change. Chat alone is not storage.
  Before subsequent selection, reconstruction, review or readiness promotion,
  consult this history and pass relevant remarks into the worker context.
  Use new evidence to refine earlier results and resolve recorded questions;
  append the resolution and its proof without erasing the original observation.
  Notes do not waive validation gates or establish readiness by themselves.
- Admit completed independent results as they become eligible. Respect actual
  shared-file/hash dependencies and required canonical integration checks, but
  do not invent a whole-batch acceptance barrier. Keep the next production
  selection and ownership plan ready while compatible checks/publication run.
- Start each production selection from the current operational SQLite catalog,
  canonical reconstruction statuses, task notes/history and active unique-work
  claims. Select unreconstructed, available original identities there first;
  then query Memgraph dependencies to choose related scopes and prioritize
  restored inputs. A historical ranking database is not the candidate source
  of truth and its rebuild is not a prerequisite for production selection.
  Use a derived ranking only when it is current and cheap to calculate or
  reuse. Ranking is optional: if it is broken, incompatible, stale or expensive
  to refresh, skip it and continue SQLite -> Memgraph -> scope selection ->
  prepare/dispatch. Do not repair or rebuild ranking as a production gate or
  start an infrastructure project merely to make it useful. Preserve the agreed
  complexity weights and all packet freshness/ownership/validation gates;
  skipping optional ranking never permits stale dependency context.
- Prefer related work with more already reconstructed inputs and less missing
  implementation work, using the agreed complexity weights. Zero-reconstructed-
  input functions remain eligible for bounded research/reconstruction; missing
  declarations/state/adaptations belong in an explicitly owned task, not a
  universal exclusion. Do not repeatedly reconstruct existing canonical C++ or
  source-provided Core implementations.
- Graph, SQLite, caches and profiling are helpers for delivering reconstruction.
  Stop optional benchmarks, expensive measurements and infrastructure work when
  they delay production. Cheap automatic accounting may continue in the
  background. Three timing reports, a speed claim or completion of a historical
  tail are never conditions for launching the next authorized production work.
- Preserve all existing native/provider, identity/range, namespace/mangling,
  formatting, compile, behavior, full Linux, role/installed/compile-once,
  active-source, guarded SQLite admission, tracker and mirror gates. Throughput
  comes from scheduling and removing wasted work, not lowering acceptance.
  Do not bypass source freshness, publication or ownership conflicts to create
  apparent parallelism.
- Report actual accepted functions over elapsed time when asked. Separate
  unique functions from ELF identities/ABI variants, ready from declaration-
  pending, and historical batch targets from helper work. A selected batch of
  200 is not the entire project; helpers are real delivered work but do not
  secretly close unrelated historical targets. Avoid making old fractions such
  as 180/200 the headline measure of production progress.
- The user's authorization to continue production and take subsequent batches
  persists. Do not request permission again merely because a prior batch has
  unresolved entries. After compaction, read this section and the actual live
  state before planning; continue the delivery stream instead of reopening a
  finished scaling trial or returning to a small test batch.

## Canonical production source organization

- Organize production headers and implementations by their actual class,
  subsystem or coherent responsibility. Batch names, worker numbers, trial
  identifiers, ranking labels and scheduling history must not define public
  include paths, production source paths or convenience API namespaces.
- Do not introduce production paths such as frontier01/frontier01_w01.hpp,
  reconstruction200/large01_w06.hpp or rank20cycle01/rank20c01_w02.hpp.
  Keep task/worker identifiers in candidates, evidence, scratch and recovery
  test artifacts where they describe provenance.
- Before dispatching implementation work, Root assigns canonical owned source
  and header paths. Check existing declarations and implementations first.
  Extend the existing canonical class definition rather than introducing
  another partial definition in a worker-specific header.
- Preserve original case-sensitive C++ namespaces and symbol identities.
  Use existing filesystem casing conventions. A partial portable source port
  must document its limitations inside the canonical class files; uncertainty
  does not justify a temporary production path.
- Prefer a header named for its principal class. Related types may share a
  semantically named header when their relationship warrants it. Do not group
  unrelated classes solely because one worker reconstructed them together.
- Resolve parallel ownership through disjoint class/file assignments and
  dependency scheduling. Do not create duplicate class headers or permanent
  worker-specific production units to avoid a shared-file conflict.
  Root owns shared build integration and final source organization.
- Before integration and admission, review canonical placement, includes,
  public header lists and the exactly-one production OBJECT partition rule.
  Compilation, matching symbols and behavioral tests do not substitute for
  this structural review.
- Add an automated production-path check to the integration preflight.
  It must reject new batch/worker/trial-named production paths and production
  dependencies on candidates or scratch. Keep any existing exceptions in an
  explicit migration inventory with owner, reason and destination. Do not
  silently extend the exception list. This inventory does not authorize new
  exceptions or require delaying unrelated production until migration ends.
- Normalize existing files in coherent, bounded migrations. Preserve original
  ELF identities, existing work and historical evidence. Record old/new paths
  and hashes; do not cosmetically rewrite historical proof provenance.
  Follow the project trash policy for retired files.
- A move or split that changes proof-bound files requires fresh affected
  formatting, compile, symbol and behavior checks, the mandatory Linux
  integration and role/install/compile-once gates, current proof bindings,
  guarded registry admission where applicable, tracker and mirror audit.
  Refresh affected graph context before subsequent dispatch.
- Commit each validated and admitted coherent migration separately after
  reviewing the staged diff. Workers do not commit shared integration.
  Do not rewrite Git history or push without explicit user authorization.
- Changes to AGENTS.md and other packet-bound instructions must occur at a
  controlled preparation boundary unless the user explicitly requests an
  immediate change. Such a change does not authorize bypassing freshness
  checks or relabeling old packets as current. Preserve live jobs and their
  evidence; inspect their actual outcome before re-preparing affected work.

## Keep reconstruction agents working until the current selection is finished

Explicit user correction, 2026-11-05. This section supersedes scheduling rules
that allow stopping after research, completion of only the initially dispatched
workers, or preparation of an integration draft.

- Keep agents doing actual C++ reconstruction until the entire current selection
  of 200 original targets has been processed. Use up to ten GPT-6.1-Sol (`gpt-6.1-sol`) workers
  in separate physical Git repositories; fill available implementation capacity
  whenever independent eligible work exists. Root integrates their owned diffs.
- Research, a contract, a prepared packet, a compiling stub, or an idle worker
  is not completed reconstruction. A worker owns implementation, independent
  native/provider observations, executable replay, formatting, compilation,
  exact-symbol checks and a hash-bound delivery. Root owns final acceptance,
  integration and admission.
- When an agent finishes, promptly dispatch the next feasible implementation
  or return a concrete validation failure to its owner. Keep a prepared queue
  of exact original identities, canonical file ownership and necessary context.
  Do not leave agents idle merely because Root is reporting status, reviewing
  other results, preparing Git publication or waiting on unrelated checks.
- Overlap independent implementation with integration, validation and graph
  publication where actual source/hash/ownership dependencies allow it. Prepare
  fresh packets at the earliest safe boundary. If a provider has already been
  delivered, integrate or otherwise lawfully provide that dependency promptly;
  do not repeatedly research it or reconstruct it again.
- Finish feasible owned state, declarations, lifecycle and source-port adapters.
  Missing work inside the assigned scope is work to perform, not automatically
  a blocker. Park only a concrete evidenced impediment or ownership conflict,
  with exact original identity, owner, evidence and retry condition. Do not
  classify an unassigned or merely researched target as blocked to close the
  selection. Revisit dependent targets when a delivered prerequisite resolves
  their blocker.
- If implementation capacity cannot be filled, persist the specific reason for
  each unavailable scope and the next action that will unblock it. Preparation
  mistakes or delayed Root dispatch are scheduling failures to fix, not a
  reason to claim that reconstruction has finished.
- Preserve every existing instruction-freshness, graph-publication, unique-work
  claim, native/provider, formatting, Linux, symbol/behavior, installed-role,
  compile-once, active-source, admission, tracker and mirror gate. More parallel
  work never permits stale packets, duplicate definitions or stolen live claims.
- The user's latest goal update authorizes continuous production and supersedes
  the earlier stop-after-current200 instruction. After completing assigned
  symbols, each worker reviews its staged diff and commits its own completed
  source/tests/evidence in its isolated local repository, then takes the next
  feasible bounded assignment. Do not wait for the entire selection, Root
  publication, or unrelated workers before preparing the next assignment.
- Worker-local commits are now explicitly authorized; earlier worker prompts
  saying no commits are superseded for completed owned work. Never commit
  shared integration files, unrelated changes, scratch, firmware inputs or raw
  binaries. Preserve proof provenance and give Root the commit hash, exact
  owned diff and hash-bound delivery. Local commits are not global admission.
  Workers must not push. Root retains shared integration, all canonical gates,
  admission and publication under the user's explicit push authorization.
- Continue rolling selections of 200, retaining concrete blockers and revisiting
  them when prerequisites change. Current unfinished implementable work remains
  assigned; starting subsequent selections must not silently abandon it.
- An immediate user-requested AGENTS.md change invalidates affected packet
  instruction bindings. Record the old/new instruction hashes, preserve current
  work and actual job outcomes, and prepare affected subsequent dispatches with
  the new instructions. Never silently re-seal old packets as current.

- Explicit recurrence correction, 2026-11-13: before starting canonical
  publication or integration, prepare and dispatch a reserve of independent
  implementation packets to GPT-6.1-Sol (`gpt-6.1-sol`) workers in separate physical Git
  repositories. Keep those workers running while Root publishes or validates.
  Check actual live worker IDs, owned classes/files and sealed packet paths;
  a planned queue or Root's solo implementation does not satisfy this rule.
- If that reserve was missed and publication is already live, preserve the job
  and document the scheduling failure and exact packet barrier. Root may do
  independent native observations/implementation in an explicitly owned isolated
  copy as temporary useful work, but must not present it as restored parallel
  execution. Dispatch eligible remaining groups as soon as their packets seal.
  Keep canonical publication inputs unchanged and bind early isolated work to
  fresh context before admission. Never bypass freshness or steal claims.
- The recurrence was failure to apply the existing subagent scheduling rule:
  Root started refresh with no runnable reserve, then substituted solo work.
  Scheduled monitoring and solo fallback are not a replacement for the agreed
  worker mechanism. After each delivery, prepare the next independent work
  before the next canonical source change makes that preparation expensive.

## Publisher polling cadence — explicit user correction, 2026-11-06

- Launch graph publication and publication resume without a Docker RAM cap.
  Verify the generated publisher argv omits --memory and, for a fresh
  container, verify HostConfig.Memory is zero and cgroup v2 memory.max is max.
  Check the live cgroup after changing a running job; a successful Docker
  update alone does not establish the effective limit.
- Use a periodic task for publisher waiting/checks, at a five-minute cadence.
  Reuse the existing task; persist its actual ID, schedule and verified state.
  A timestamp file or a manual check after five minutes is not a periodic task.
  Do not substitute chat continuation loops, sleep loops or manual deadline
  checks for the agreed scheduler. If scheduler tools are unavailable, report
  that concrete limitation once; do not claim a task was created or silently
  fall back to manual polling. Continue independent authorized work.
  The task must stay quiet on unchanged state and notify on completion, failure
  or a change requiring action; disable it when its watched job is terminal.
- Poll a running graph publisher no more often than once every five minutes
  (300 seconds). Persist the last observation and next permitted poll time so
  this interval survives goal continuations and context compaction.
- This limit includes process/container checks, log or resource-counter reads,
  session polling, and checking preparation receipts or sealed packet files
  merely to infer whether the same publication has finished. Do not replace
  one publisher poll with several indirect checks or minute-long wait loops.
- Between permitted polls, perform independent useful work. Do not repeatedly
  inspect an unchanged waiting job or send routine unchanged-status messages.
  A genuine unsolicited completion/failure notification may be handled when
  received; an explicit user request for current status may be answered then.
- A timeout is not a failure or authorization to restart. Preserve the live
  publisher, claims, logs and resumable state. Keep all context freshness and
  instruction-hash checks; this cadence does not waive any validation gate.

## Work during publication — mandatory scheduling rule

Explicit user correction, 2026-11-06. Apply this rule after every continuation
or context compaction, together with the publisher polling cadence above.

- A running graph publication blocks only operations that actually depend on
  its fresh context or conflict with captured source/file ownership. It is not
  a reason to stop all reconstruction coordination or leave eligible workers
  idle. Respect the five-minute polling interval while doing other work.
- Before choosing to wait, take the next available independent action: dispatch
  an already valid sealed assignment in its isolated repository; return an
  actionable acceptance failure to its owner; review a delivered implementation
  and its exact native/provider evidence; prepare a complete implementation
  contract and canonical ownership for missing dependencies; prepare isolated
  repositories, integration diffs or required acceptance inputs. Do the action,
  not merely list it in chat. Preserve all freshness and ownership gates.
- Keep a compact durable queue with each scope's owner, actual next executable
  action, dependencies and exact blocking condition. After compaction consult
  that queue and actual results, not chat promises. A planned task, prepared
  packet or status report is not a reconstructed function.
- Choose pure waiting only after checking that no independent useful action is
  currently available. Record concrete reasons for the unavailable scopes;
  "publish is running" alone is insufficient. Do not manufacture busywork,
  repeat completed research/tests, start optional infrastructure work, or bypass
  validation gates to avoid waiting.
- Preserve the distinction between waiting for a particular job and stopping
  production. Resume the first newly eligible action promptly; do not turn a
  status question, Git publication or publisher check into a scheduling barrier.

## Git artifact boundary — explicit user correction, 2026-11-06

- Version production source, maintained build/validation tools, executable tests,
  necessary bounded replay fixtures and concise human documentation. Keep full
  validation proofs, admission fragments, source-hash/registry snapshots, worker
  HANDOFFs, logs, machine coverage and one-run coordinator scripts local in their
  existing evidence/validation/temp locations. Local evidence remains required
  for validation and provenance; Git exclusion never waives an admission gate.
- Before every commit run `python3 tools/check_git_artifacts.py --tracked` against the staged
  index and review its diff. Install the tracked hook in each new checkout with
  `git config --local core.hooksPath .githooks`. The current checkout uses it.
  Do not bypass the hook with `--no-verify` or turn it off to commit a report.
- The recurrence was caused by coordinator staging scripts recursively collecting
  evidence and invoking `git add -f`, despite existing ignore rules. Never use
  recursive force-add for evidence/validation/candidates or regard a size below
  GitHub's warning threshold as proof that a file belongs in Git. Old scratch
  staging scripts must not be replayed without applying this boundary.
- `tools/git-artifact-policy.json` enumerates legacy test-input exceptions only.
  New replay inputs belong under `uc-library/tests/`; adding an exception requires
  a concrete test consumer and review, not a desire to publish a service report.
  New/modified staged blobs above 20 MiB are rejected for explicit review.
- For local-only cleanup use index-only removal and verify that local paths and
  byte hashes remain unchanged. Do not move, delete, rewrite proofs, normalize
  historical provenance or rewrite Git history as part of such cleanup.
- Keep old executed sealing scripts immutable with their original local proofs.
  Their names identify runs, not separate persistent coordinators. Reusable
  validation code belongs in maintained tools; a new run needs fresh input/proof
  bindings, not a copied historical output tree committed as source.
- This instruction update is authorized while reconstruction is paused. Record
  the old/new instruction hashes and reconcile affected packets on explicit
  resume; do not reseal packets or restart reconstruction during housekeeping.


## Return to reconstruction after graph relocation — 2026-11-12

- The user explicitly directs: copy/move Memgraph and resume reconstruction;
  do not make repeated migration comparisons, another snapshot restore, matched
  kit assembly or extra consumer rehearsals prerequisites for production.
- This corrects failure to apply the existing production-delivery priority:
  Root kept adding assurance stages after the graph relocation was already
  verified. On this trigger, stop optional infrastructure work, retain its
  actual results, use the available verified graph and dispatch reconstruction.
  Do not replace this action with another validation plan or approval request.
- CT126 now owns shadow Memgraph; VM101 owns source, SQLite and workers. Preserve
  the existing original-identity, current-packet, ownership, implementation,
  native/provider, Linux build/behavior and guarded readiness-admission gates.
  The user has explicitly requested reconstruction to start with this graph.

## VM101 derived graph state storage — 2026-11-13

- `dependency-graph/state` is a persistent bind mount from
  `/srv/pvdata-ai/temp/dependency-graph-state-20261113` on VM101's existing
  analysis data disk. Keep the canonical path; Memgraph itself remains in CT126.
- Before a source-index publication after restart, ensure this mount is present.
  Do not recreate the mutable refresh index on the nearly full system volume:
  its SQLite rollback journal can exceed that volume's free space. A missing
  mount is a storage repair condition, not permission to bypass graph freshness.
- The first failed publication and unchanged prior state remain preserved.
  Relocation and boot configuration evidence is in
  `evidence/recovery/2026-11-13/graph-state-storage/RESULT.json`; the old state is
  in the adjacent `state-before-relocation/`. Do not purge it implicitly.

## VM101 heavy project archives on pvdata — 2026-11-13

- `evidence/`, `.backups/` and `dependency-graph/runs/` reside on the existing
  `/srv/pvdata-ai` working disk, under `ai-line-analysis/`, with persistent
  bind mounts preserving their canonical project paths. Retain these mounts
  across restarts; do not recreate large artifact trees on the system SSD.
- Before resuming consumers after a storage interruption, verify the bind
  mounts. Missing mounts require restoring storage, not generating replacement
  evidence or changing historical paths. Source code and Git remain on SSD.
- User-authorized relocation preserved the artifacts without purging them.
  The resumable operator, transfer logs and completion receipt are under
  `temp/storage-migration-20261113/`; the existing temp bind mount remains
  on the same pvdata disk.

## Archive-bound replay preflight

- After a production archive changes, inspect registered replay arguments for
  hash-bound archive manifests before starting the full Linux suite. Refresh
  affected manifests only from actual current role links and object/dependency
  evidence, preserve previous manifests, and run their affected replay gates.
  A stale whole-archive hash in an unrelated test is not a reason to disable the
  guard or alter expected native results. The full suite follows this preflight;
  do not rediscover the same known manifest mismatch at its end.

## Isolate test CMake registration — user correction, 2026-11-13

- Put new test targets, fixtures, replay commands and test registration under
  `uc-library/cmake/tests/`, using the existing subsystem module. Keep production
  sources, compile settings, public headers and installation outside this tree.
  Do not append ordinary test registration to the top-level production CMake.
- CMake reconfiguration alone must not force compiler-observation extraction for
  every production TU when only isolated tests change. Compare actual compile
  commands and captured dependencies after configuration; refresh test/build
  metadata even when compiler observations are reused. Unknown dependencies,
  optional includes, new/deleted headers and global configuration remain
  conservative. Verify realistic generated build inputs as well as source edits.

## Publication redesign and rollback — user correction, 2026-11-13

- Reconstruction and the former publication continuation are paused by explicit user instruction. Finish the publication algorithm/storage redesign before resuming production. Never automatically restart the interrupted prepare12 journal.
- Use one verified VM101 snapshot as the rollback point for this redesign, including the pvdata working disk. Do not create additional full database generations, repository copies or numbered backup archives as a fallback. Keep compact change records and required source/validation evidence; the external Memgraph CT is outside the VM snapshot.
- Routine publication must update changed facts only, with compact identities and ownership/provenance separated from wide edge keys. No three full old/prior/new edge copies, no full-index delete/reinsert for a local change, and no automatic full refresh caused solely by test registration.
- Validate result equivalence, shared-owner removal, interruption/retry and measured disk writes/journal/transfer sizes. An unchanged refresh must produce no graph mutations. Reject an unexpectedly oversized routine update before bulk writes rather than silently escalating to a multi-gigabyte rebuild. Full rebuild is an explicit separate operation.


## Rolling implementation selection — user correction, 2026-11-14

- Effective 2026-11-25, select and issue reconstruction work exclusively from
  the operational SQLite registry. Workers resolve dependencies from current
  code and pinned sources during reconstruction. Stop all production graph
  updates, including deferred refresh and publication. This overrides earlier
  Memgraph requirements throughout this file for current and future production.
  Preserve all other quality gates and historical data. See
  [SQLite-only reconstruction](docs/reconstruction-sqlite-only-trial.md).

- Launch C001 and subsequent rolling batches with ten GPT-6.1-Sol workers
  (ten targets per worker when available). Set `model="gpt-6.1-sol"` and
  `fork_turns="none"` explicitly when submitting each sealed dispatch,
  including replacements. Record the actual launch and packet together.
  Keep a class with one owner and assign more than ten methods to that worker
  when needed to finish the class. Fill short lanes with compatible classes.
  Count distinct implementation methods separately from ABI variants and
  per-firmware ELF records when reporting throughput.
- The user authorizes a rolling 10-worker x 10-target reconstruction run. This
  requires fresh SQLite and source evidence for each assignment. Do not silently substitute 100 research tasks
  or a reduced closed batch for the requested implementation flow.
- The previous run failed to apply the existing production-delivery rule:
  availability and coarse ownership checks were mistaken for implementation
  eligibility; blocked targets then shrank the queue without replacement.
- Before expensive packet preparation, inspect current SQLite status, notes,
  active claims AND retained reservations, existing canonical implementations,
  evidence-backed reconstruction contracts, and selected read/write dependencies.
  Classify candidates as implementation-eligible, research-needed, or parked.
  Research-needed targets do not occupy implementation slots. Preserve uncertainty
  and bounded work explicitly; do not fabricate declarations or readiness.
- When a target blocks, persist its original identity, reason, evidence and concrete
  retry condition, inspect any live owner before releasing its claim, and select
  a compatible replacement from the eligible reserve immediately. Do not retry an
  unchanged blocker or wait for the whole cohort to finish before replacing it.
- Admit independently completed handoffs as they meet existing gates. Never make
  completion of all 100 targets a prerequisite. Coordinate actual shared-source
  dependencies and current SQLite assignment revisions; do not dispatch stale packets to
  manufacture parallelism. Root retains shared build/registry ownership.
- Finishing an intake, ownership audit or saving RESUME.json does not complete an
  authorized reconstruction request. Continue to the next executable preparation,
  implementation, proof or admission action in the same run. A retained assignment
  requires inspecting its owner and artifacts, not ending the turn. Stop only for
  a user stop or an evidenced blocker with no independent authorized work left;
  record the exact blocker and remaining scope rather than claiming completion.
  For a named-scope completion request, report each scope's baseline source,
  production source changes in this run, separately admitted existing work, and
  current unresolved identities. The SQL remaining count means not admitted;
  check canonical compiled definitions and retained handoffs before labelling
  these symbols unwritten or assigning reconstruction from scratch. Report
  source presence separately from acceptance and from missing declarations.
  Do not present admission counts as newly written
  functions or substitute a successful acceptance checkpoint for completion of
  the requested declaration work. Verify these distinctions against Git and
  current SQLite before reporting the result.
- Closing a trial or admitting a batch triggers continued production. Before
  releasing the coordinator, issue available replacements from the SQLite
  reserve and launch workers from their dispatch receipts. Record the active
  worker IDs alongside the assigned task IDs. While validation is running,
  prepare the next independent groups. Stop only on user request or after a
  live SQLite selection documents the concrete blocker for every remaining
  eligible group. A completed benchmark or a temporarily empty prepared queue
  does not establish exhaustion.
- Before each dispatch record actual implementation slots, eligible reserve,
  parked targets and read/write-conflict evidence. Verify ALL captured read inputs
  in reused worker repositories against sealed packets, not only owned files.
  No unexplained dependency mismatch may be called a current workspace.
- Preserve phase timings, accepted unique-method and ELF-identity denominators,
  new ready vs declaration-pending results, failures and infrastructure costs.
  No further full repository/database copies; reuse immutable packet inputs with
  a finite new-payload budget and the existing rollback snapshot.

## Publication budget correction — explicit user instruction, 2026-11-15

- The user raised all publication budgets after repeated stops on small limits.
  Since the 2026-11-16 correction, routine defaults are 3 GiB journal,
  12 GiB cumulative process disk writes, 3 GiB serialized transfer and
  30,000,000 charged rows. Explicit review ceilings
  must accept these values. Do not restore the old 64/256 MiB or 100,000-row
  defaults on continuation or silently inherit a historical smaller review.
- The recurrence came from retaining small routine defaults while granting only
  per-run exceptions. Verify effective limits in each new publication plan.
  Keep finite accounting, compact incremental updates and snapshot rollback;
  increased budgets do not authorize copies of historical databases. A live job
  retains its original limits: inspect its outcome before retrying saved capture
  under the new profile, without repeated compiler extraction.

- Preparation snapshots use the same raised finite profile: 1 GiB physical-copy
  budget through the library, production CLI and measurement CLI. The 2026-11-15
  recurrence was failure to propagate the earlier all-limits correction to this
  separate 64 MiB default. Before a new preparation, verify effective defaults
  across all entry points; a per-run override alone is not a completed fix.
  Keep explicit smaller overrides and verified large-file references; do not
  replace them with database copies. Regression tests must exercise all three
  entry points. Finish live frozen work before changing its bound instructions
  or tools, and mark its packets historical after those bindings change.

## Operational symbol consumers — SQLite cutover, 2026-11-27

- Current statistics, UC registration maps, HAL selection, checkpoints and role
  audits must read catalog/admission from the operational SQLite adapter.
  Whole-project counts must use tools/recovery/symbol_statistics.py.
  Never overlay ready fragments or generated tracking JSON onto current status.
- Keep admitted counts distinct from fresh proof/range-check results. A changed
  source must still fail fresh validation; generating statistics cannot promote,
  demote or silently remove a database record.
- Consult uc-library/tools/recovery/symbol_statistics.md for supported
  operational entrypoints. Historical fixed-batch counters/admission scripts are
  evidence producers, not live operators. Before reusing one, migrate its inputs
  to SQLite and test it; never restore legacy JSON as an operational fallback.

## Original return declarations: explicit SQLite status

- Use `symbol_declaration_status` for the explicit current declaration status.
  `return_type_unresolved` is an evidence-backed assessment of unavailable exact
  original return-type information, separate from ready/pending admission.
  Store it through the ORM-backed `tools/registry/declaration_status.py` and
  Alembic revision 0004; chat, Markdown and guessed uncertainty text are not state.
- Require an exact-identity original-type route audit and current proof binding.
  Never mark all pending methods automatically, infer original returns from a
  register value/current upstream API, or promote readiness through this label.
  Preserve other declaration/layout limitations. A changed proof invalidates
  the current assessment (`needs_review`); previous assessments remain history.
- Revisit this blocker when original typed evidence or the reviewed assumptions
  change. Do not repeat reconstruction of its accepted implementation merely
  because the exact historical return type is unavailable. Generate counts with
  the canonical SQL statistics reporter, including its declaration breakdown.

## Implementation presence is separate from admission — 2026-12-02

- Query `symbol_implementation_status` in operational SQLite for source/build
  observations, admission, declaration status, next action, observation time and
  current owner. Import fresh audits through `tools/registry/implementation_presence.py`;
  its Alembic 0005 tables retain append-only observations and exact file hashes.
- `unknown` is not absence of implementation. `definition_observed` and
  `candidate_source_observed` are not behavior or ABI validation. Check bound
  evidence freshness and existing live ownership before executing the next action.
  Existing implementations go to review/integration, never repeated reconstruction
  merely because they have no readiness record. Preserve older observations as
  history when a new audit supersedes them.
- When pending includes a proven behavior mismatch, preserve that reason as
  `repair_behavior_mismatch` in SQLite and expose it in the implementation queue.
  Do not label every pending entry as declaration-only or ready + pending as
  completed implementation. Read the latest explicit observation and proof;
  never synthesize `return_type_unresolved` from admission status.
- Report new production code, existing-code acceptance and parked blockers
  separately. Generate the implementation queue breakdown through the canonical
  SQLite statistics reporter. Do not treat unknown or stale observations as proof
  that a function must be written, or as permission to release an owned claim.
- Before refreshing proofs after edits, query current SQLite source memberships
  for the complete changed-path set, including test, CMake and tool files. Union
  these identities with the previously reviewed dependent set; do not drop
  contextual dependents or use a worker's narrow source list as the whole scope.
  Inspect affected replay manifests as well: runtime hash guards can bind files
  beyond a record's direct source list. Preserve predecessor bytes and use
  explicitly reviewed successor bindings; never rewrite historical evidence or
  remove guards to accommodate a legitimate source change.
- After building and before full CTest, validate explicit archive-binding pins
  against the actual archives through the integration runner's archive-bindings
  phase. A manifest's own matching hash does not establish that its referenced
  archives still match. A stale pin requires reviewed member/provider evidence
  and a fresh binding, not another unchanged full-suite attempt. Retain the
  failure and rerun affected tests before the next full integration.
- Treat shared build artifacts as unavailable while the canonical build phase
  runs. Workers must not link its archives until the maintained runner records
  build returncode 0; a present archive pathname is not a completion signal.
  Then recheck actual archive/provider hashes before linking. If a link failed
  because an archive was being regenerated, retain the failure and resume only
  that link after the barrier when object/source hashes still match; do not
  rebuild unchanged objects or replace the missing provider with a stub.
- This shared-artifact barrier applies to every `cmake --build`, including a
  single test target: transitive custom targets can regenerate provider archives.
  Before starting any build, suspend worker links/archive hashing and confirm
  no active reader/link; after exit 0 release the barrier explicitly. Never infer
  archive stability from a test-only target name. Keep completed worker objects
  and retry only invalidated link/binding steps after a concurrent rebuild.
  Save the build argv and terminal exit code beside its log, so continuation
  can verify completion without repeating a build merely to recover a lost
  tool-session result. Inspect the live process and durable receipt first.
- When validating several new test targets, use one common build (`cmake
  --build BUILD --parallel N`) or an existing aggregate target. Do not pass a
  list of individual Make targets: each recursive target can repeat the shared
  ExternalProject/provider preparation. Keep the build log and verify shared
  provider preparation occurs once per build before starting the selected tests.
- Before accepting a replay that uses C/C++ `assert`, inspect the effective
  compiler command and verify `NDEBUG` is absent after all flags are applied.
  Add a compile-time guard to new replay drivers and verify an intentional
  `-DNDEBUG` build is rejected. A zero exit with disabled assertions is not
  behavioral evidence. If discovered after a full run, rebuild and rerun the
  affected drivers and preserve the original run; do not repeat unrelated tests.
- Issued worker packets are immutable once dispatch or a handoff references
  their hashes. Before updating context, inspect dispatch, handoff and artifact
  references. New SQLite notes require a separate context successor; do not
  refresh an issued CONTEXT or MANIFEST in place. If accidental mutation occurs,
  preserve the incident and changed bytes, restore the exact original bytes,
  and verify every bound handoff hash before further acceptance.
- When auditing source drift for an exact registry cohort, select its distinct
  source-set/version IDs first, filtering the required RecordSet field in SQL.
  Hash each distinct path once after closing the read transaction; expand back
  to identities only for changed versions. Do not materialize every repeated
  record-to-member join in Python and filter it afterward. Verify cohort and
  changed-version coverage before using the optimized audit for admission.
