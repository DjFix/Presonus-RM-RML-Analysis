"""Canonical integration adapter proposal: explicit executable/fixture; no compilation or historical path lookup."""
import argparse,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument('--exe',type=pathlib.Path,required=True);p.add_argument('--fixture',type=pathlib.Path,required=True);a=p.parse_args();fixture=json.loads(a.fixture.read_text());exe=a.exe.resolve(strict=True);cache={};matched=0
for c in fixture['reverb_C2_cases']:
 key=('reverb',c['id'])
 if key not in cache:cache[key]=bytes.fromhex(subprocess.check_output([str(exe),'reverb',str(c['id'])],text=True).strip())
 actual=cache[key];expected=bytes.fromhex(c['memory']);assert len(actual)==len(expected)==1024;assert all(actual[i]==expected[i] for i in c['written_offsets_except_vptr']),(key,'original written-byte projection differs');matched+=1
for c in fixture['dsp_C2_cases']:
 key=('dsp',c['name_length'],c['controller_present'])
 if key not in cache:cache[key]=list(map(int,subprocess.check_output([str(exe),'dsp',str(c['name_length']),str(int(c['controller_present']))],text=True).split()))
 assert cache[key]==c['projection'],(key,'original app constructor projection differs');matched+=1
print(json.dumps({'passed':True,'native_case_projections_compared':matched,'host_constructor_inputs':len(cache),'domain':'Exact C2 projection only; native Core calls opaque, actual host providers checked in executable; vptr/layout/unwritten bytes excluded'}))
