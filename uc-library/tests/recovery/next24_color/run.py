import argparse,hashlib,importlib.util,json,os,shlex,subprocess,sys,tempfile
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--lifecycle',type=Path,required=True);p.add_argument('--drawing',type=Path,required=True);p.add_argument('--out-root',type=Path,required=True);a=p.parse_args();r=Path.cwd().resolve();here=Path(__file__).resolve().parent;b=json.loads((here/'BINDINGS.json').read_text())
 for name,digest in b['inputs'].items():assert sha(r/name)==digest,name
 out=a.out_root.resolve();assert out.is_relative_to(r/'temp/test-work');out.mkdir(parents=True,exist_ok=True);w=Path(tempfile.mkdtemp(prefix='color-',dir=out));env=dict(os.environ,**{k:str(w) for k in ['TMPDIR','TMP','TEMP','PRESONUS_TEST_WORK']})
 build=r/'temp/core-upstream/root-integration-01';commands=json.loads((build/'compile_commands.json').read_text());receipts=[]
 for exe,driver,symbols in [(a.lifecycle,'Replay.cpp',b['symbols']),(a.drawing,'DrawingReplay.cpp',['_ZN11ColorButton4drawERKN4Core8Portable9DrawEventE'])]:
  exe=exe.resolve();assert exe.parent==build and exe.is_file();entries=[x for x in commands if Path(x['file']).resolve()==here/driver];assert len(entries)==1;entry=entries[0];flags=entry.get('arguments') or shlex.split(entry['command']);effective=[x for x in flags if x.startswith(('-DNDEBUG','-UNDEBUG'))];assert effective and effective[-1]=='-UNDEBUG',effective
  obj=Path(flags[flags.index('-o')+1]);obj=obj if obj.is_absolute() else Path(entry['directory'])/obj;assert obj.is_file();defined={x.split()[-1] for x in subprocess.check_output(['nm','--defined-only',str(exe)],text=True).splitlines() if x.split()};relocations=subprocess.check_output(['objdump','-dr',str(obj)],text=True)
  for symbol in symbols:assert symbol in defined and symbol in relocations,symbol
  linkmap=build/'canonical-link-provenance'/(exe.name+'.map');assert linkmap.is_file();receipts.append({'executable':str(exe),'sha256':sha(exe),'object_sha256':sha(obj),'map_sha256':sha(linkmap),'effective_assertion_flags':effective,'compile_entry':entry})
 native=json.loads((here/'native_observations.json').read_text());elf=r/b['elf'];assert sha(elf)==b['elf_sha256'];raw=elf.read_bytes();assert len(native['cases'])==20
 for case in native['cases']:
  span=case['range'];assert hashlib.sha256(raw[span['file_offset']:span['file_offset']+span['size']]).hexdigest()==span['range_sha256']
 result=subprocess.run([str(a.lifecycle.resolve())],cwd=r,env=env,text=True,capture_output=True,timeout=60);(w/'lifecycle.log').write_text(result.stdout+result.stderr);assert result.returncode==0 and result.stdout.startswith('30 provider lifetime cases passed'),result
 source=r/'uc-library/tests/recovery/cycle20_g01_s20/check.py';sys.path.insert(0,str(source.parent));spec=importlib.util.spec_from_file_location('drawcheck',source);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);fixture=json.loads((source.parent/'fixtures.json').read_text())
 for provider in [False,True]:
  def run(argv,stdin=None):
   command=[str(x) for x in argv]+(['provider-image'] if provider else []);result=subprocess.run(command,cwd=r,env=env,input=stdin,text=True,capture_output=True,timeout=60);(w/('drawing-provider.log' if provider else 'drawing-borrowed.log')).write_text(result.stdout+result.stderr);assert result.returncode==0;return result.stdout
  module.run=run;module.verify_output(a.drawing.resolve(),fixture)
 (w/'receipt.json').write_text(json.dumps({'bindings_sha256':sha(here/'BINDINGS.json'),'native_cases':20,'host_lifetime_cases':30,'drawing_cases_per_mode':len(fixture['cases']),'drawing_modes':2,'actual_assertion_flags':receipts,'runtime_work':str(w),'historical_provenance':b['historical_provenance'],'limitations':b['limitations']},indent=2)+'\n');print('PASS ColorButton canonical lifecycle and both drawing modes',w/'receipt.json')
if __name__=='__main__':main()
