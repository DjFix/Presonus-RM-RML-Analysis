import argparse,json,subprocess
p=argparse.ArgumentParser();p.add_argument("--exe",required=True);p.add_argument("--fixture",required=True);a=p.parse_args()
f=json.load(open(a.fixture));assert len(f["rows"])==5 and sum(len(r["observations"]) for r in f["rows"])==30
subprocess.run([a.exe],check=True)
