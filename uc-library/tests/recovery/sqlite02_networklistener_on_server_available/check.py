"""Replay hash-bound listener observations against a canonical built executable."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--fixtures", type=Path, required=True)
    p.add_argument("--fixture-sha256", required=True)
    p.add_argument("--scratch", type=Path, required=True)
    a = p.parse_args()
    raw = a.fixtures.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == a.fixture_sha256
    data = json.loads(raw)
    scratch = a.scratch.resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for key in ("TMPDIR", "TMP", "TEMP"):
        env[key] = str(scratch)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    method = a.fixtures.parent.name.removeprefix("sqlite02_networklistener_")
    count = 0
    for observation in data["observations"]:
        for case in observation["cases"]:
            i = case["inputs"]
            args = [method, i["prior_messages"], i["identifier"], i["flags"],
                    *["~" if v is None else v for v in i["fields"]]]
            value = case["portable"]
            expected = (f"{value['message_deletions']} {int(value['receiver_deallocated'])}\n"
                        if method.endswith("destroy") else
                        "".join(json.dumps(v) + "\n" for v in value["messages"]))
            result = subprocess.run([str(a.exe.resolve()), *map(str, args)],
                                    env=env, text=True, capture_output=True, check=True)
            assert result.stdout == expected, (method, result.stdout, expected)
            count += 1
    print(json.dumps({"cases": count, "fixture_sha256": a.fixture_sha256}))


if __name__ == "__main__":
    main()
