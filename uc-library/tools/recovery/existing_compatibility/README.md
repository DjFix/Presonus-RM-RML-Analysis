# Existing implementation compatibility proofs

`refresh_existing.py` preserves previously admitted identities, classifications,
and bounded domains after reviewed source changes. It creates new evidence and
fragments; it neither runs tests nor writes to SQLite. New reconstruction needs
its own independent proof and admission.

Before running it, prepare a current SQLite audit, an exact identity-to-CTest
plan, and a Root review binding their hashes, registry guard, status counts,
producer hashes and approved source changes. Finish the maintained full Linux
integration on the final formatted sources, including install, role and
compile-once audits. All mapped tests must appear in that actual successful run
with the reviewed argv. Historical source, native observations and proofs remain
unchanged and are linked from the successor evidence.

Use `--repository`, `--audit`, `--plan`, `--review`, `--integration-evidence`
and a new library-local `--output`. `--transitions` additionally binds explicitly
reviewed dependency changes outside the owned source set to preserved prior
bytes. Run `--help` for the argument contract. Outputs still require the normal
readiness merger dry-run and guarded admission.

Registry rows are materialized and copied inside a short snapshot. The snapshot
must close before file hashing, native range inspection, subprocesses or waits.
The producer checks the registry guard again before writing output. Do not retain
a read transaction across non-SQL work: it can block a concurrent SQLite commit.

The producer and `visibility.py` were promoted from the preserved historical
`next28-seal-proposal/existing` directory. The relocation and successor hashes are
recorded in `evidence/recovery/2026-12-02/compiled-audits/mixer_base_a/proposal/PRODUCER-RELOCATION.json`.
No historical proof is relabelled as having executed this maintained successor.

Run the reader-lifetime and guard regressions with:

```
uc-library/.venv/bin/python -m unittest discover -s uc-library/tools/recovery/existing_compatibility -p 'test_*.py' -v
```
