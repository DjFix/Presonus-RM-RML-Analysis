# Exact MCU lifecycle replay

Scope: the four CS18AI13840 original identities listed in targets.json: C2, D0,
D1 and D2. Existing implementation only; no new reconstructed production bodies.

Test target/CTest registration lives in this directory’s CMakeLists.txt.
The parent uc-library/cmake/tests/ComponentCallbackReplays.cmake only adds
add_subdirectory(tests/recovery/mcu_vpot_lifecycle) inside its existing
BUILD_TESTING AND PRESONUS_ENABLE_UPSTREAM_CORE block before mcu_vpot_draw_replay.
Both canonical executables link presonus::cs18_components. No production CPP is
compiled by the checker or added directly to a facade archive.

Run after canonical build:

```sh
uc-library/.venv/bin/python -B uc-library/tests/recovery/mcu_vpot_lifecycle/check.py --executable temp/core-upstream/root-integration-01/tests/recovery/mcu_vpot_lifecycle/mcu_vpot_lifecycle_observers --references-executable temp/core-upstream/root-integration-01/tests/recovery/mcu_vpot_lifecycle/mcu_vpot_lifecycle_references --out temp/test-work/mcu-vpot-lifecycle
```

CTest name: mcu_vpot_lifecycle_replay. The checker never compiles. It verifies
current reviewed source hashes, every original ELF symbol/section/range and the
shipped delete-provider hash, then runs31 original app/provider cases and both
externally built host executables. Logs, command argv, executable/test hashes and
results go in a unique project-local output directory; no canonical file output.

Original app instruction replay observes SliderC2, removeObserver and ControlD2
as opaque boundaries and does not invent their effects. Native setters map
style0x60/dot0x64. Native app instructions provide the observer order and direct
bitmap decrement oracle. D0 then executes the shipped libstdc++ delete/PLT path
into a bridge that really frees its host backing allocation and unmaps it.
This excludes firmware libc/dynamic-loader behavior. D1/D2 do not free.

HostObservers calls actual C++ D0/D1/D2, forwards the typed linker wrapper into
real pinned Parameter::removeObserver and measures actual observerList contents,
including same-subject duplicate registration. Real pinned Control cleanup adds
primary-parameter removal after style/dot; native Core equivalence is excluded.
HostReferences emits image/style/dot nullness immediately after construction,
before setters/draw or bitmap attachment. The checker compares these actual host
observations with the independent native C2 writes at0x58/0x60/0x64. Native0x5c
is observed zero but has no typed value_ mapping here; portable_value and extra
references are checked separately as source-port state. The checker verifies the
actual host C1/C2 shared entry before using the construction observation for C2.
It also checks three actual portable BitmapReference releases and real virtual
deletion through Slider. Native Slider initialization remains an opaque boundary. Host C1/C2 and D1/D2 aliases
must not be treated as alias proof for separate native original ranges.

The earlier31+30+1 observations are retained in standalone RESULT02.json.
This successor adds explicit constructor output/comparison and moves CMake
registration into this directory. Those changes have static checks only; Root
must execute the canonical integration test before using the new C2 comparison.
Exception landing pads, original class layout/return declarations, ARM32 ABI,
hardware and whole-application equivalence remain outside this bounded domain.
No production patch is justified by the observed normal paths. Root owns affected
source/dependency audit, archive pins, full Linux/role gates and guarded admission.
