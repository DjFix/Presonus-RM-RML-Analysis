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
