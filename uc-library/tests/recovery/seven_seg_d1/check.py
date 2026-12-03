"""Maintained bounded D1 replay adapter; executable and fixture are explicit inputs."""
import argparse,json,os,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument("exe");p.add_argument("fixtures");p.add_argument("--scratch",required=True);a=p.parse_args()
s=pathlib.Path(a.scratch).resolve();s.mkdir(parents=True,exist_ok=True)
f=json.loads(pathlib.Path(a.fixtures).read_text());assert f["host_case_count"]==16 and f["native_case_count"]==32 and len(f["native_cases"])==32
r=subprocess.run([str(pathlib.Path(a.exe).resolve())],env=dict(os.environ,TMPDIR=str(s),TMP=str(s),TEMP=str(s)),text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
print(r.stdout,end="");assert r.returncode==0 and r.stdout==f["expected_stdout"]
