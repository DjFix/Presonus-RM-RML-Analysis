import argparse,json,hashlib,subprocess,tempfile
from pathlib import Path
from native import Native
from comparison import compare
T=Path(__file__).resolve().parent;p=argparse.ArgumentParser();p.add_argument('mode',choices=['native','symbols','replay']);p.add_argument('--exe',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix=a.mode+'-',dir=a.out));fixture=json.loads((T/'fixtures.json').read_text());assert len(fixture)==9;keys={(r['original']['elf'],r['original']['mangled']) for r in fixture};assert len(keys)==9;count=0;observations=[];exe_hash=hashlib.sha256(a.exe.read_bytes()).hexdigest()
for row in fixture:
 op=row['operation'];original=row['original']
 if a.mode=='native':
  native=Native(original)
  for case in row['cases']:
   fresh=native.run(op,**{k:case[k] for k in ['initial','remote','kind','capacity','fill']});assert json.loads(json.dumps(fresh))==case;observations.append(dict(original=original,case=fresh,excluded_divergence=bool(case.get('fault'))));count+=1
 elif a.mode=='replay':
  for case in row['cases']:
   if op=='remove_sender' and case.get('fault'):continue
   compare(case,op,a.exe);count+=1
 else:
  syms=subprocess.check_output(['/usr/bin/nm','--defined-only',a.exe],text=True);assert original['mangled'] in {line.split()[-1] for line in syms.splitlines() if line.split()}
assert hashlib.sha256(a.exe.read_bytes()).hexdigest()==exe_hash
(out/'RECEIPT.json').write_text(json.dumps(dict(mode=a.mode,originals=sorted(keys),cases=count,observations=observations,exe_sha256=exe_hash,missing_id_removeSender='Native fault; portable unchanged roster. Excluded differential domain; retained negative control.'),indent=2)+'\n');print(out)
