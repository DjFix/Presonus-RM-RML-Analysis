import argparse,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument('--group',choices=['MarkerPageComponentD0','StartPageComponentD0','CapturePageComponentD1','EQGetter'],required=True);p.add_argument('--exe',required=True);p.add_argument('--fixture',type=pathlib.Path,required=True);a=p.parse_args();d=json.loads(a.fixture.read_text())
if a.group=='EQGetter':
 for row in d['cases']:assert subprocess.check_output([a.exe,str(row['value_bits'])],text=True).strip()==str(row['result'])
elif a.group=='CapturePageComponentD1':assert subprocess.check_output([a.exe],text=True).splitlines()==[f'{n} {n} 0 1' for n in range(4)]
else:
 expected=[]
 for n in range(4):expected.extend([f'release {n} {n}',f'{n} {n} {n} 1 borrowed-alive'])
 assert subprocess.check_output([a.exe,a.group[:-2]],text=True).splitlines()==expected
