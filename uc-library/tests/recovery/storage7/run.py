"""Proposed maintained host adapter; no issued packets, candidate directories or worker objects.
New adapter bytes are unexecuted until Root canonical integration. Original producers
and accepted receipts remain preserved separately with their original hashes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[4]
SCRATCH = ROOT / "temp/test-work/storage7"


def execute(argv, extra=None):
    SCRATCH.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, **{k: str(SCRATCH) for k in ("TMPDIR", "TMP", "TEMP")},
               PYTHONDONTWRITEBYTECODE="1")
    env.update(extra or {})
    return subprocess.run([str(x) for x in argv], check=True, text=True,
                          capture_output=True, timeout=120, env=env).stdout


def offsets(executable, originals):
    rows = execute(["readelf", "--wide", "--syms", executable]).splitlines()
    result = {}
    for index, original in enumerate(originals, 1):
        matches = [line.split() for line in rows
                   if line.split() and line.split()[-1] == original["mangled"]]
        if len(matches) != 1 or matches[0][3] != "FUNC" or int(matches[0][2]) <= 0 or matches[0][6] == "UND":
            raise AssertionError((original, matches))
        result[index] = int(matches[0][1], 16)
    return result


def findlocal(executable, fixture):
    for case in fixture["cases"]:
        actual = execute([executable, case["name"], case["folder"]]).splitlines()
        expected = [case["before"]["output"], case["after"]["output"], "2"]
        if actual != expected:
            raise AssertionError((case, actual))
    print(len(fixture["cases"]), "findLocalFile cases matched preserved ARM fixtures")


def storage(executable, fixture):
    entry = offsets(executable, fixture["originals"])
    for case in fixture["cases"]:
        method, args = case["method"], case["args"]
        extra = {"STORAGE_REPLAY_NAME": case.get("display_name", "Display")}
        if case.get("throw_save"):
            extra["STORAGE_REPLAY_THROW_SAVE"] = "1"
        output = execute([executable, str(method), *map(str, args), format(entry[method], "x")], extra)
        rows = output.splitlines()
        trace = [json.loads(row) for row in rows if row.startswith("[")]
        if trace != case["native"]["trace"]:
            raise AssertionError((case, trace))
        state = list(map(int, next(row for row in rows if row.startswith("RESULT ")).split()[1:]))
        # Explicit source-port ownership/return adaptation; never native equivalence.
        expected_return = case["native"]["result"] and not (method == 2 and args[-1])
        notification = any(row[0] == "notification" for row in trace)
        throws_network = args[5] and args[4] and notification
        sends = 1 if throws_network else args[4] if notification else 0
        if any(row[0] == "cascade" for row in trace) and args[2] == 2:
            sends += 1
        expected = [int(expected_return), int(case["native"]["exception"]), sends,
                    int(notification and not throws_network)]
        if state != expected:
            raise AssertionError((case, state, expected))
        ownership = [row.split() for row in rows if row.startswith("OWNERSHIP ")]
        if method == 2 and args[-1]:
            if (len(ownership) != 1 or len(ownership[0]) != 4
                    or int(ownership[0][1], 16) == 0
                    or list(map(int, ownership[0][2:])) != [1, 0]):
                raise AssertionError((case, "rejected handler ownership", ownership))
        elif ownership:
            raise AssertionError((case, "unexpected rejected handler", ownership))
    print(len(fixture["cases"]), "six-target cases matched ARM traces within explicit failure adaptation")


def providers(executable):
    SCRATCH.mkdir(parents=True, exist_ok=True)
    for method, extension, notify in [(2, "channel", 1), (2, "geq", 1), (2, "reverb", 1),
                                      (4, "scene", 1), (4, "scene", 0)]:
        folder = Path(tempfile.mkdtemp(prefix="queue-", dir=SCRATCH)).relative_to(ROOT)
        output = execute([executable, str(method), "1", extension, str(notify), "1", "1", "0", "0", "0"],
                         {"STORAGE_REPLAY_REAL": "1", "STORAGE_REPLAY_FOLDER": str(folder)})
        rows = output.splitlines()
        queue = next(row for row in rows if row.startswith("QUEUE ")).split(maxsplit=3)
        if list(map(int, queue[1:3])) != [int(method == 4), int(method != 4 or notify != 0)]:
            raise AssertionError(output)
        saved = json.loads((ROOT / queue[3]).read_text())
        if extension == "channel":
            assert "gain" not in saved and saved["eq"]["gain"] == 3 and saved["eq"]["secret"] == 7
        elif extension == "geq":
            assert saved["gain"] == 3 and "secret" not in saved
        elif extension == "reverb":
            assert saved["gain"] == 3 and saved["secret"] == 7 and "loaded_num" not in saved
        else:
            assert saved["gain"] == 3 and saved["secret"] == 7 and "mixscene" not in saved
        trace = [json.loads(row) for row in rows if row.startswith("[")]
        notifications = [row for row in trace if row[0] == "notification"]
        if method == 4 and not notify:
            assert not notifications
        else:
            expected = "presets/scene/2.  New  .scene" if method == 4 else str(folder) + "/2.  New  ." + extension
            assert len(notifications) == 1 and notifications[0][2] == expected
    for method, slot, extension in [(0, 1, "channel"), (2, -1, "channel"),
                                     (2, 5, "channel"), (4, 5, "scene")]:
        output = execute([executable, str(method), str(slot), extension, "1", "1", "1", "0", "0", "0"])
        rows = output.splitlines()
        assert rows[-1] == "RESULT 0 1 0 0"
        assert all(json.loads(row)[0] == "parse" for row in rows if row.startswith("["))
    print("Five actual CCL queue saves and four explicit portable-domain guards passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", choices=("findlocal", "storage6", "providers"), required=True)
    parser.add_argument("--executable", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--fixture-sha256", required=True)
    args = parser.parse_args()
    data = args.fixture.read_bytes()
    if hashlib.sha256(data).hexdigest() != args.fixture_sha256:
        raise ValueError("Preserved fixture hash mismatch")
    fixture = json.loads(data)
    executable = args.executable.resolve(strict=True)
    if args.group == "findlocal":
        findlocal(executable, fixture)
    elif args.group == "storage6":
        storage(executable, fixture)
    else:
        providers(executable)


if __name__ == "__main__":
    main()
