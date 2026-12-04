"""Rehash every persisted strict-linkmap snapshot binding; no replay or writes to inputs."""
from pathlib import Path
import argparse,hashlib,json,re
ROOT=Path(__file__).resolve().parents[2]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--verification',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 bindings={}
 def add(path,digest):
  path=Path(path);path=(path if path.is_absolute()else ROOT/path).resolve();previous=bindings.setdefault(str(path),digest);assert previous==digest,('Contradictory captured input',path)
 def visit(value):
  if isinstance(value,dict):
   if isinstance(value.get('path'),str)and isinstance(value.get('sha256'),str)and re.fullmatch('[0-9a-f]{64}',value['sha256']):add(value['path'],value['sha256'])
   for key,item in value.items():
    if isinstance(key,str)and key.startswith('/')and isinstance(item,str)and re.fullmatch('[0-9a-f]{64}',item):add(key,item)
    visit(item)
  elif isinstance(value,list):
   for item in value:visit(item)
 data=json.loads(a.verification.read_text());visit(data);failures=[]
 for name,expected in sorted(bindings.items()):
  path=Path(name)
  if path.is_file():
   with path.open('rb')as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
  else:actual=None
  if actual!=expected:failures.append(dict(path=name,expected=expected,actual=actual))
 result=dict(version=1,passed=not failures,verification=dict(path=str(a.verification),sha256=hashlib.sha256(a.verification.read_bytes()).hexdigest()),distinct_persisted_inputs=len(bindings),original_invocation_snapshot_count=data['hash_snapshot']['distinct_inputs'],failures=failures,scope='Persisted all-target map/source/object/archive/provider/depfile/compile-table frozen-input bindings only; no native, behavior or readiness credit.')
 a.out.parent.mkdir(parents=True,exist_ok=True)
 with a.out.open('x')as f:f.write(json.dumps(result,indent=2)+'\n')
 print(json.dumps(dict(passed=result['passed'],distinct_persisted_inputs=len(bindings),failures=len(failures))))
 if failures:raise SystemExit(1)
if __name__=='__main__':main()
