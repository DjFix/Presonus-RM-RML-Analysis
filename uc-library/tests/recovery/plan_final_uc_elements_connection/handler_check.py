import argparse,json,subprocess
p=argparse.ArgumentParser();p.add_argument('--exe',required=True);p.add_argument('--fixture',required=True);a=p.parse_args()
for c in json.load(open(a.fixture))['cases']: assert subprocess.check_output([a.exe,*c['args']],text=True)==c['expected']
