"""Canonical exact getServerInfo replay adapter. No compilation or historical lookup."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
EXACT = "_ZNK8Presonus2UC12MidiEndpoint13getServerInfoERNS0_10ServerInfoE"
def metadata(data):
    return " ".join([str(data["flags"]), *(json.dumps(value) for value in data["strings"])])


def replay(binary, fixture):
    data = json.loads(Path(fixture).read_text())
    initial = data["initial"]
    count = 0
    for entry in data["entries"]:
        assert len(entry["dependencies"]) == 2
        for case in entry["cases"]:
            rows = [f'{case["requested"]} {case["distractor"]} {initial["size"]}',
                    metadata(initial)]
            for index, server in enumerate(data["servers"]):
                roster = 1 if index in case["local"] else 2 if index in case["remote"] else 0
                rows.append(f'{server["id"]} {roster} {metadata(server)}')
            actual = shlex.split(subprocess.check_output(
                [binary], input="\n".join(rows) + "\n", text=True))
            result = case["result"]
            selected = -1 if case["selected"] is None else case["selected"]
            expected = [str(case["status"]), str(selected), str(result["size"]),
                        str(result["flags"]), *result["strings"]]
            assert actual == expected, (case, actual, expected)
            count += 1
    print(f"{count} portable replays matched original return status, metadata and selected storage")


def main():
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['replay']);p.add_argument('--exe',required=True,type=Path);p.add_argument('--object',required=True,type=Path);p.add_argument('--fixtures',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    hashes={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in [a.exe,a.object,a.fixtures,Path(__file__)]}
    for path in [a.exe,a.object]:
        rows=subprocess.check_output(['nm','--defined-only',str(path)],text=True).splitlines()
        exact=[r for r in rows if r.split()[-1:]==[EXACT]]
        assert len(exact)==1 and exact[0].split()[-2]=='T'
    dis=subprocess.check_output(['objdump','-d',str(a.exe)],text=True)
    assert any('call' in line and '<'+EXACT+'>' in line for line in dis.splitlines())
    replay(str(a.exe),str(a.fixtures))
    assert hashes=={name:hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in hashes}
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps({'portable_match':True,'inputs':hashes,'return_declaration_pending':True,'case_count':12},indent=2)+'\n')

if __name__=='__main__':main()
