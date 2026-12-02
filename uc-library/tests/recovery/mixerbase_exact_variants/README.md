# MixerComponentBase exact variants

Maintained integration of the independent proposal in
`evidence/recovery/2026-12-02/compiled-audits/mixer_base_b/proposal/`.
The original `README.md`, `RESULT.json`, `COMPATIBILITY.json` and command logs
remain historical evidence; they have not been relabeled as canonical runs.
`PATCH.diff` and then `PATCH-compatibility.diff` supplied these inputs.

The local CMake target links the current `presonus::rm_components` production
library. Root registers this directory in the shared test configuration. Run:

```
uc-library/.venv/bin/python -B uc-library/tests/recovery/mixerbase_exact_variants/run.py --executable /absolute/path/to/mixerbase_exact_variants --out temp/test-work/mixerbase_exact_variants
```

The runner never compiles or formats source, reads a historical link command,
or selects an old provider binary. It inspects the supplied executable's exact
symbols and preserves unique per-run evidence. Each host invocation gets a
separate directory, preventing reuse of an earlier serialized output. CMake
must retain PIE, assertions, disabled LTO and both linker capture wrappers.
All seven original ELF identities and separately mapped range hashes appear
in each result. Native ARM observations remain independent of C++ results.

The original limitations apply: queue/save interception excludes normal queued
ownership transfer; the existing finalfive test supplies separate queue/provider
coverage. Core firmware bodies are capture boundaries, while the host uses
actual pinned source providers. Nonzero native save flags have no matching host
storage-adaptation proof. The callback singleton is initialized and its lazy
construction is excluded. Injected completion/cascade services do not establish
full application integration. Native and host observations are complementary;
this test does not claim complete behavioral equality, original return types,
class layout, ARM ABI, hardware validation, readiness or admission.
