"""Bounded ctor observations; not a readiness admission producer."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

PREFIX = "_ZN8Presonus17IDAWDialogHandler10DialogMenu"
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    for key in ("exe", "object", "fixtures", "mixer", "surface", "out"):
        ap.add_argument("--" + key, required=True)
    a = ap.parse_args()
    assert sha("uc-library/tests/recovery/rolling_dialog_debug/native.py") == "0df5f72eb84b3cdfe0f9bb3b4ca99f121a6c298701593a77823105d8e4d4f626", "reviewed native runner changed"
    assert sha(a.fixtures) == "b3a7232f578a27c9926fda3c32e0ab4c0640795982c23b3bae9474cef4a3b78d", "reviewed predecessor fixture changed"
    native = [sys.executable, "-B", "uc-library/tests/recovery/rolling_dialog_debug/native.py",
              "--mixer", a.mixer, "--surface", a.surface, "--fixtures", a.fixtures]
    native_output = subprocess.check_output(native, text=True)
    fixtures = json.loads(Path(a.fixtures).read_text())
    expected = [f"C{v} prefill={p} null_fields=3 depth=0 count=0 capacity=0 delta=5 storage_null=1"
                for v in (1, 2) for p in (85, 170)]
    actual = subprocess.check_output([a.exe], text=True).splitlines()
    assert actual == expected
    symbols = subprocess.check_output(["nm", "--defined-only", a.object], text=True)
    addresses = {line.split()[-1]: line.split()[0] for line in symbols.splitlines() if len(line.split()) >= 3}
    for v in (1, 2):
        assert PREFIX + f"C{v}Ev" in addresses
    functions = []
    for row in fixtures:
        for v in (1, 2):
            target = next(r for r in row["lifecycle_ranges"] if r["mangled"] == PREFIX + f"C{v}Ev")
            cases = [c for c in row["cases"] if c["constructor"] == f"C{v}Ev"]
            assert {c["prefill"] for c in cases} == {85, 170}
            assert all(c["initialized_words"][:4] == [0]*4 and c["initialized_words"][5:] == [0,0,0,5] for c in cases)
            functions.append(dict(original_elf_sha256=row["elf_sha256"], original=target,
                                  native_cases=cases, portable_direct_entry=f"C{v}",
                                  portable_outputs=[s for s in actual if s.startswith(f"C{v} ")]))
    paths = ["uc-library/src/Presonus/IDAWDialogHandler.cpp", "uc-library/include/presonus/IDAWDialogHandler.hpp",
             "third_party/ccl-framework/core/public/corevector.h", a.fixtures, str(Path(__file__).with_name("Replay.cpp")),
             "uc-library/tests/recovery/rolling_dialog_debug/native.py", __file__, a.exe, a.object]
    result = dict(kind="bounded_constructor_proof_proposal", admission_ready=False,
                  functions=functions, native_argv=native, native_output=native_output,
                  host_argv=[a.exe], host_output=actual, symbol_output=symbols,
                  portable_alias=addresses[PREFIX+"C1Ev"] == addresses[PREFIX+"C2Ev"],
                  hashes={str(p):sha(p) for p in paths},
                  limitations=["Core native bodies modeled, never executed; empty Vector source-provider boundary only.",
                               "Four exact original identities; two native prefills and two host prefills per variant.",
                               "Test-only asm entry calls follow host Itanium ABI, not original C++ declarations or ARM layout proof.",
                               "No populated ownership, D0, original ARM ABI, hardware or readiness admission claim."])
    Path(a.out).write_text(json.dumps(result, indent=2)+"\n")
    print("4 original constructors, 8 native cases, 4 direct host variant cases passed")
if __name__ == "__main__":
    main()
