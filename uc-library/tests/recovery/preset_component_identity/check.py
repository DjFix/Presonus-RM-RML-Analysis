"""Regenerate independent native fixtures, then run real portable lifecycle cases.
The two domains remain explicit: original ARM subobject and singleton layout are
not the portable injected services/observer-token layout.
"""
import argparse, importlib.util, json, pathlib, subprocess
HERE=pathlib.Path(__file__).resolve().parent

def load(name):
 spec=importlib.util.spec_from_file_location(name,HERE/(name+'.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def main():
 p=argparse.ArgumentParser();p.add_argument('--exe',required=True);a=p.parse_args()
 constructors=load('constructors');destructors=load('destructors')
 actual={str(v):constructors.generate(v) for v in (1,2)}
 assert actual==json.loads((HERE/'constructors.json').read_text()),'constructor native fixtures changed'
 assert destructors.generate()==json.loads((HERE/'destructors.json').read_text()),'destructor native fixtures changed'
 r=subprocess.run([a.exe],capture_output=True,text=True,check=True)
 assert r.stdout=='portable identity lifecycle cases 30\n',(r.stdout,r.stderr)
 print('2 independently ranged native constructors; 30 native destructor cases; 30 portable direct-symbol lifecycle cases. Normal-path source-port evidence only.')
if __name__=='__main__':main()
