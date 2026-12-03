"""Explicit executable+independent fixture adapter; all output in owned scratch."""
from pathlib import Path
import argparse,json,os,subprocess,tempfile
p=argparse.ArgumentParser();p.add_argument('--executable',required=True);p.add_argument('--oracle',required=True);p.add_argument('--out',required=True);a=p.parse_args();R=Path.cwd();base=Path(a.out).resolve();assert base.is_relative_to(R/'temp');base.mkdir(parents=True,exist_ok=True);O=Path(tempfile.mkdtemp(prefix='replay-',dir=base));env={**os.environ,'TMPDIR':str(O),'TMP':str(O),'TEMP':str(O),'PYTHONDONTWRITEBYTECODE':'1','LD_LIBRARY_PATH':str(R/'temp/core-upstream/external-dev/usr/lib/x86_64-linux-gnu')}
def run(argv,label):
 q=subprocess.run(list(map(str,argv)),cwd=R,env=env,text=True,capture_output=True,timeout=120);(O/(label+'.stdout')).write_text(q.stdout);(O/(label+'.stderr')).write_text(q.stderr);assert q.returncode==0,(label,q.stderr);return q.stdout
text=run([Path(a.executable).resolve()],'plain')
run([R/'uc-library/.venv/bin/python','-B',Path(__file__).with_name('ptrace_order.py'),'--executable',Path(a.executable).resolve(),'--out',O/'counter-order.json'],'order')
original=json.loads(Path(a.oracle).read_text());assert original['passed'] and original['original_identity']['mangled']=='_ZN8Presonus17FocusHelperButtonD1Ev';assert original['original_identity']['elf_sha256']=='304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0'
actual=json.loads((O/'counter-order.json').read_text())['cases'];assert len(actual)==30
patterns=[([0,0],[1,1]),([0x304000,0],[1,1]),([0,0x304200],[1,1]),([0x304000,0x304200],[1,1]),([0x304000,0x304000],[2,0])]
for case in actual:
 slots,counts=patterns[(case['case']//3)%5];observations=[r for r in original['cases'] if r['fill']==0 and r['slots']==slots and r['initial_counts']==counts];assert len(observations)==1 and case['writes']==observations[0]['actual_counter_writes']
lines=[list(map(int,line.split())) for line in text.splitlines()];assert len(lines)==30
for case,line in enumerate(lines):assert line==[case,case//15,(case//3)%5,[-2,0,7][case%3],0,0,0,0,1]
receipt={'passed':True,'portable_cases':30,'temporal_cases_compared_to_original_D1':30,'executable':str(Path(a.executable).resolve()),'oracle':str(Path(a.oracle).resolve())};(O/'replay.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps({'passed':True,'receipt':str(O/'replay.json')}))
