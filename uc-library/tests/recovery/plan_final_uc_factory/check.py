import argparse,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument('--exe',required=True);p.add_argument('--fixture',type=pathlib.Path,required=True);a=p.parse_args()
d=json.loads(a.fixture.read_text());assert len(d['cases'])==2
for case in d['cases']:
 assert case['args'] in [['local'],['singleton']]
 actual=subprocess.check_output([a.exe,*case['args']],text=True)
 assert actual==case['stdout'],(case['args'],actual,case['stdout'])
