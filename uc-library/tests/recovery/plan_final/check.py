import argparse, json, pathlib, subprocess
p=argparse.ArgumentParser()
p.add_argument('--group',choices=['simple_lifecycle','meter_d1','callback'],required=True)
p.add_argument('--exe',type=pathlib.Path,required=True)
p.add_argument('--fixture',type=pathlib.Path,required=True)
a=p.parse_args();d=json.loads(a.fixture.read_text());args=[]
if a.group=='callback':
 rows=d['native_executions'];assert len(rows)==32
 assert [r['seed'] for r in rows]==list(range(32))
 assert all(r['r0_unchanged'] and r['r1_unchanged'] and r['no_object_writes'] for r in rows)
else:
 for row in d['rows']:
  obs=row['observations'];assert len(obs)==256
  assert [r['pattern'] for r in obs]==list(range(256))
  assert all(r['payload_unchanged'] for r in obs)
  deleting=row['mangled'].endswith('D0Ev')
  assert all(len(r['calls'])==(1 if deleting else 0) for r in obs)
  if deleting:
   dispatch={r['dispatch'] for r in obs};assert len(dispatch)==1
   assert all(r['calls'][0]['dispatch']==r['dispatch'] for r in obs)
   args=[str(dispatch.pop())]
subprocess.run([str(a.exe.resolve()),*args],check=True)
