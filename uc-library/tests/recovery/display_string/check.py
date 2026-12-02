"""Replay retained drawString observations with an externally built canonical target.

This runner never compiles or selects historical provider archives. Root's CMake
links the target to current production and CCL. Native mode executes only the
hash-bound app range; libc boundaries are explicitly modeled in native.py.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import native


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--elf", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    fixture = json.loads(args.fixture.read_text())
    assert fixture["elf_sha256"] == native.ELF_HASH
    assert fixture["range_sha256"] == native.RANGE_HASH
    assert (fixture["address"], fixture["size"], fixture["offset"], fixture["section"]) == (
        0x64210, 308, 0x5C210, ".text")
    cases = list(native.cases())
    assert len(cases) == 128 and cases == fixture["cases"]
    expected = fixture["expected_sha256"]
    assert len(expected) == len(cases)
    native_executed = False
    if args.elf:
        code = native.load(args.elf)  # Full ELF and mapped range hashes first.
        observations = [native.execute(code, case) for case in cases]
        native_hashes = [hashlib.sha256(row[0].encode()).hexdigest()
                         for row in observations]
        assert native_hashes == expected
        assert [row[1] for row in observations] == fixture["observations"]
        native_executed = True
    requested = "".join(" ".join(map(str, case)) + "\n" for case in cases)
    result = subprocess.run([str(args.exe.resolve())], input=requested,
                            text=True, capture_output=True, check=True)
    actual = [hashlib.sha256(line.encode()).hexdigest()
              for line in result.stdout.splitlines()]
    assert len(actual) == len(expected), (len(actual), len(expected), result.stderr)
    for index, (observed, wanted) in enumerate(zip(actual, expected)):
        assert observed == wanted, (index, cases[index], observed, wanted)
    receipt = {
        "passed": True,
        "cases": len(cases),
        "native_app_range_executed": native_executed,
        "elf_sha256": native.ELF_HASH,
        "range_sha256": native.RANGE_HASH,
        "fixture_sha256": digest(args.fixture),
        "executable_sha256": digest(args.exe),
        "producer_sha256": digest(Path(__file__)),
        "oracle_producer_sha256": digest(Path(native.__file__)),
        "replay_source_sha256": digest(Path(__file__).with_name("Replay.cpp")),
        "limitations": [
            "Portable void does not establish original return declaration.",
            "Native text pointers normalize to portable one-based handles; no wire/layout/ARM ABI claim.",
            "Only nonnegative command/text cursor states and valid terminated input strings.",
            "Native libc strlen/strncpy boundaries are explicit models; Core native bodies never run.",
            "Post-flush C++ assertions are portable regressions; no newly executed native flush.",
            "No readiness admission, hardware validation or complete application claim.",
        ],
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(receipt, indent=2) + "\n")
    print(f"128 drawString cases passed; native app range executed: {native_executed}")


if __name__ == "__main__":
    main()
