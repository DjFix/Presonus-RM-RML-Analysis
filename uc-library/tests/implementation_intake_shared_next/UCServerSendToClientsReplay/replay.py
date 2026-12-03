"""Canonical executable-aware exact send helper replay; no compiler or historical script imports."""
from pathlib import Path
import argparse,hashlib,json,subprocess
p=argparse.ArgumentParser();p.add_argument('--exe',type=Path,required=True);p.add_argument('--fixtures',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();rows=[];h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
for c in json.load(open(a.fixtures))['cases']:
 argv=[str(a.exe),str(c['count']),str(c['flags_bits']),str(c['server_identifier_bits']),str(c['seed'])];actual=json.loads(subprocess.check_output(argv,text=True));assert actual=={k:c[k] for k in ['trace','final_event','result_bits']};rows.append(dict(argv=argv,actual=actual))
assert len(rows)==108;a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(dict(passed=True,comparisons=len(rows),cases=rows,executable_sha256=h(a.exe),fixture_sha256=h(a.fixtures),producer_sha256=h(__file__),scope='Exact108 original application send helper cases over actual heap-owned roster, application manager boundary returns, routes/flags and activity trace; no original layout/ARM ABI/hardware claim.'),indent=2)+'\n');print('108 exact sendToClients native/host cases')
