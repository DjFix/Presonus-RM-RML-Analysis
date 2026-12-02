"""Join named native/portable observations, preserving raw boundary differences.
Normal-path observer identity mapping: original this+0x84 maps to the explicit
portable observer token 3; synthetic fixture peer pointers map to IDs 0,1,2.
The portable ensure-service event and native singleton creation are outside the
common cleanup projection and are retained separately in the comparison record.
"""
import argparse, importlib.util, json, pathlib, subprocess
HERE=pathlib.Path(__file__).resolve().parent

def load(name):
 spec=importlib.util.spec_from_file_location(name,HERE/(name+'.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def native_id(pointer):
 if pointer==0x1000084:return 3
 delta=pointer-0x1004000
 assert delta in (0,4,8),hex(pointer)
 return delta//4

def digits(value):
 assert all(x in '0123' for x in value)
 return [int(x) for x in value]

def main():
 p=argparse.ArgumentParser();p.add_argument('--exe',required=True);p.add_argument('--out');a=p.parse_args()
 constructors=load('constructors');destructors=load('destructors')
 actual={str(v):constructors.generate(v) for v in (1,2)}
 assert actual==json.loads((HERE/'constructors.json').read_text()),'constructor native fixtures changed'
 native=destructors.generate()
 assert native==json.loads((HERE/'destructors.json').read_text()),'destructor native fixtures changed'
 r=subprocess.run([a.exe],capture_output=True,text=True,check=True)
 rows={};comparisons=[]
 for line in r.stdout.splitlines():
  fields=line.split('|');assert len(fields)==9,fields
  ctor,variant,position=map(int,fields[:3]);key=(ctor,variant,position)
  assert ctor in (1,2) and variant in (0,1,2) and position in (-2,-1,0,1,2) and key not in rows
  # Events are emitted by actual ensure/lookup calls, real backing delete[],
  # wrapped-and-forwarded Core Component D2 entry, and actual object delete.
  events=fields[4];assert events.count('E')==1 and events.startswith('E')
  host={'survivors':digits(fields[3]),'events':list(events),'deleted':int(fields[5]),'vector_survivors':digits(fields[6]),'base_survivors':digits(fields[7])}
  # Final reserved field records the forward-provider completion observation.
  assert fields[8]=='1','real Component provider did not return'
  rows[key]=host
 assert len(rows)==30
 for case in native['cases']:
  for ctor in (1,2):
   host=rows[(ctor,case['variant'],case['position'])]
   trace_map={'lookup':'L','vector':'V','component':'B','delete':'D'}
   expected_trace=[trace_map[x] for x in case['trace'] if x in trace_map]
   survivors=list(map(native_id,case['after']))
   snapshots={x['stage']:list(map(native_id,x['observers'])) for x in case['cleanup_snapshots']}
   projection={'survivors':survivors,'events':expected_trace,'deleted':len(case['delete_boundary']),'vector_survivors':snapshots['vector'],'base_survivors':snapshots['component']}
   host_common={**host,'events':[x for x in host['events'] if x!='E']}
   assert host_common==projection,(ctor,case,host_common,projection)
   comparisons.append({'ctor':ctor,'variant':case['variant'],'position':case['position'],'manager_present':case['manager_present'],'native_raw_trace':case['trace'],'host_raw_events':host['events'],'native_common':projection,'host_common':host_common,'matches':True})
 result={'comparisons':comparisons,'host_stdout':r.stdout,'stderr':r.stderr,'scope':'Named normal-path cleanup/observer projection only; singleton preparation and independent service ensure remain separate boundaries. No exception, full layout, ARM ABI or hardware claim.'}
 if a.out:pathlib.Path(a.out).write_text(json.dumps(result,indent=2)+'\n')
 print('PASS: 30 host direct-variant cases; 30 independently ranged native destructor cases; 60 explicit common-projection comparisons including intermediate survivor identities/order and actual cleanup/base entry.')
if __name__=='__main__':main()
