import argparse,json,pathlib,subprocess,shlex
p=argparse.ArgumentParser();p.add_argument('--group',choices=['element','midi'],required=True);p.add_argument('--exe',required=True);p.add_argument('--registry-exe');p.add_argument('--fixture',type=pathlib.Path,required=True);a=p.parse_args();d=json.loads(a.fixture.read_text())
for row in d['rows']:
 if 'input' in row:
  assert a.registry_exe;subprocess.run([a.registry_exe,*row['args']],input=row['input'],text=True,check=True)
 else:
  for case in row['cases']:
   out=subprocess.check_output([a.exe,*case['args']],text=True)
   actual=out.split() if a.group=='element' else [shlex.split(line) for line in out.splitlines()]
   assert actual==case['expected'],(row['original'],case,actual)
