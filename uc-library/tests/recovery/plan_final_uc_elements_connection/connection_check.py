import argparse,json,subprocess
from pathlib import Path
def cmd(args,**kw): return subprocess.run(args,text=True,check=True,**kw)
def compare(case, operation, exe):
    initial = [str(value) for pair in case["initial"] for value in pair]
    args = [operation, str(case["kind"]), str(case["remote"]),
            str(len(case["initial"])), *initial]
    host = cmd([exe.resolve()], input=" ".join(args) + "\n", capture_output=True)
    outputs = {}
    for line in host.stdout.splitlines():
        key, *tail = line.split()
        outputs.setdefault(key, []).append([int(number) for number in tail])
    calls = case["calls"]
    if operation.endswith("construct"):
        assert [name for name, *_ in calls] == ["base", "lock", "resize"]
        assert case["writes"]["0x170"] == 0
        assert case["writes"]["0x174"] == 0
        assert case["writes"]["0x178"] == 5 and case["writes"]["0x16c"] == 0
        assert case["flags"] == [0, 0]
        assert outputs == {"constructed":[[calls[0][1], 1, 1, 0]]}
    elif operation.endswith("destroy"):
        # Real CCL storage and EventQueue cleanup yield the item destructor AND
        # its runtime free. The modeled native queue boundary is entered once.
        expected = []
        for name, *arguments in calls:
            if name == "vector":
                continue
            expected.append(" ".join(map(str, [name, *(arguments + [0] * (3 - len(arguments)))])))
            if name in {"incoming", "outgoing"}:
                expected.append(f"{name}_free 0 0 0")
        assert host.stdout.splitlines() == expected, (host.stdout, expected)
        assert ("receiver_delete" in outputs) == case["receiver_deleted"]
    else:
        expected = {"roster":[[*pair, int(case["kind"] == 2)] for pair in case["roster"]]}
        if "lookup" in case:
            expected["lookup"] = [[case["lookup"]]]
        if "local" in case:
            expected["local"] = [[case["local"]]]
        if not expected["roster"]:
            del expected["roster"]
        for name, *arguments in calls:
            if name in {"kind", "register", "unregister", "sender_delete"}:
                expected.setdefault(name, []).append(arguments + [0] * (3 - len(arguments)))
        assert outputs == expected, (outputs, expected)
        # Removal checks cross-event order as well as ordered retained entries.
        if operation == "remove_sender" and not case["fault"]:
            side_effects = [line.split()[0] for line in host.stdout.splitlines() if not line.startswith("roster")]
            assert side_effects == ["unregister", "sender_delete"]
        # The portable miss leaves the real roster and registrations untouched.
        if case["fault"]:
            assert operation == "remove_sender" and not calls
    return host.stdout.splitlines()
p=argparse.ArgumentParser();p.add_argument("--exe",type=Path,required=True);p.add_argument("--fixture",type=Path,required=True);a=p.parse_args()
for row in json.loads(a.fixture.read_text()):
 for case in row["native"]: compare(case,row["operation"],a.exe)
