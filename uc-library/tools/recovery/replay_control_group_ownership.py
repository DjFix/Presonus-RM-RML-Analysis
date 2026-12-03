"""Compare immutable original observations with canonical owning C++ objects.
No native execution, compilation, hardware or historical working-path lookup.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def execute(argv):
    return subprocess.check_output(list(map(str, argv)), text=True, timeout=120)


def definitions(path):
    return {row.split()[-1] for row in execute(["nm", "--defined-only", path]).splitlines()
            if len(row.split()) >= 3 and row.split()[-2] in ("T", "W")}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("executable", "base-object", "gpio-object", "archive", "link-map",
                "base-fixtures", "gpio-fixtures", "out"):
        p.add_argument("--" + key, required=True, type=Path)
    p.add_argument("--base-sha256", required=True)
    p.add_argument("--gpio-sha256", required=True)
    args = p.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    os.environ.update({name: str(args.out.parent.resolve()) for name in ("TMPDIR", "TMP", "TEMP")})
    inputs = [(args.base_fixtures, args.base_sha256), (args.gpio_fixtures, args.gpio_sha256)]
    for path, expected in inputs:
        assert digest(path) == expected, "Immutable native observation hash changed"
    observations = [item for path, _ in inputs for item in json.loads(path.read_text())]
    expected_elves = {
        "304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0",
        "9320c53b9bccf379a823ce4b24822b29eae4f5558f9221925c935adfc7a16f07",
    }
    expected = {(elf, "_ZN8Presonus5Panel" + cls + variant + "Ev")
                for elf in expected_elves
                for cls, variants in (("12ControlGroup", ("D0", "D1", "D2")),
                                      ("16GPIOControlGroup", ("D0", "D1")))
                for variant in variants}
    assert {(x["elf_sha256"], x["target"]["mangled"]) for x in observations} == expected
    assert len(observations) == 10
    members = execute(["ar", "t", args.archive]).splitlines()
    map_text = args.link_map.read_text()
    assert args.archive.name in map_text
    for obj, member, cls in ((args.base_object, "ControlGroup.cpp.o", "12ControlGroup"),
                             (args.gpio_object, "GPIOControlGroup.cpp.o", "16GPIOControlGroup")):
        assert members.count(member) == 1, "Ambiguous canonical archive member"
        raw = subprocess.check_output(["ar", "p", str(args.archive), member], timeout=120)
        assert hashlib.sha256(raw).hexdigest() == digest(obj), "Canonical object/archive bytes differ"
        assert member in map_text, "Canonical object member absent from executable link map"
        required = {"_ZN8Presonus5Panel" + cls + variant + "Ev" for variant in ("D0", "D1", "D2")}
        assert required <= definitions(obj)
        assert required <= definitions(args.executable)
    # The same executable's default mode exercises the actual production
    # Surface registrar insertion/group-clear at 0/1/3/257 heap controls.
    execute([args.executable])
    cache = {}
    functions = []
    for native in observations:
        target = native["target"]
        assert hashlib.sha256(bytes.fromhex(target["range_hex"])).hexdigest() == target["range_sha256"]
        variant = target["mangled"][-4:-2]
        kind = "gpio" if "GPIO" in target["mangled"] else "base"
        assert len(native["cases"]) == 4
        for case in native["cases"]:
            roster = "".join(map(str, case["entries"])) or "-"
            key = (kind, variant, roster)
            if key not in cache:
                cache[key] = execute([args.executable, *key]).strip()
            calls = ",".join(case["control_d0_order"]) or "-"
            frees = ",".join(case["free_order"]) or "-"
            assert cache[key] == f"{calls} {frees} {int(case['receiver_mapped'])}", (key, cache[key])
        functions.append({"original_elf_sha256": native["elf_sha256"], "mangled": target["mangled"],
                          "original_range": target, "cases_matched": 4,
                          "domain": "Original constructor/add/destructor four-roster native observations versus canonical original-add heap children, actual destructor/free ordering and D0 receiver lifetime."})
    result = {"version": 1, "passed": True, "native_fixtures_verified": True,
              "fresh_native_execution": False, "canonical_host_replay_passed": True,
              "production_surface_counts": [0, 1, 3, 257], "native_identity_cases_matched": 40,
              "distinct_host_lifecycle_cases": len(cache), "functions": functions,
              "inputs": {str(path): digest(path) for path in
                         (args.executable, args.base_object, args.gpio_object, args.archive,
                          args.link_map, args.base_fixtures, args.gpio_fixtures, Path(__file__))},
              "limitations": ["Exact previously executed native observation bytes reused; no native rerun.",
                              "Guest delete sites unmap modeled heap; actual host deallocator runs independently.",
                              "No original layout, ARM ABI or hardware claim. Independent borrowing fixtures are separate domains."]}
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print("PASS 10 original identities / 40 native observation cases; canonical owning lifecycle and actual Surface production insertion")


if __name__ == "__main__":
    main()
