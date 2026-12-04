"""Replay relocated native-bounded next10 families using canonical executables."""
import argparse,hashlib,json,os,pathlib,subprocess,tempfile,shlex

def main():
 p=argparse.ArgumentParser();p.add_argument('--exe',type=pathlib.Path,required=True);p.add_argument('--family',choices=['fx-owned','master-owned','permissions','fx-recall','panel-registrar','control-registrar'],required=True);p.add_argument('--out-root',type=pathlib.Path,required=True);a=p.parse_args()
 root=pathlib.Path.cwd().resolve();here=pathlib.Path(__file__).resolve().parent
 manifest=json.loads((here/'BINDINGS.json').read_text());family=manifest['families'][a.family]
 for name,digest in family['inputs'].items():
  path=root/name;assert path.is_file(),path;assert hashlib.sha256(path.read_bytes()).hexdigest()==digest,path
 exe=a.exe.resolve();assert exe.is_file();table=root/'temp/core-upstream/root-integration-01/compile_commands.json';driver=root/'uc-library/tests/recovery/next19_independent'/a.family/'Replay.cpp';matches=[row for row in json.loads(table.read_text()) if pathlib.Path(row['file']).resolve()==driver];assert len(matches)==1;compile_row=matches[0];flags=shlex.split(compile_row['command']);effective=[x for x in flags if x.startswith(('-DNDEBUG','-UNDEBUG'))];assert effective and effective[-1]=='-UNDEBUG',('C++ assertions disabled',driver,effective);names={row.split()[-1] for row in subprocess.check_output(['nm','--defined-only',str(exe)],text=True).splitlines() if row.split()}
 for target in family['symbols']:assert target in names,target
 out=a.out_root.resolve();assert out.is_relative_to(root/'temp/test-work');out.mkdir(parents=True,exist_ok=True);work=pathlib.Path(tempfile.mkdtemp(prefix=a.family+'-',dir=out));env=dict(os.environ,TMPDIR=str(work),TMP=str(work),TEMP=str(work),PRESONUS_TEST_WORK=str(work/'files'));commands=[]
 args={'fx-owned':[[]],'master-owned':[[]],'permissions':[[str(work/'persisted')]],'fx-recall':[['variants'],['init','0'],['init','1'],['init','3'],['init','5'],['initThrow','1']]}.get(a.family)
 if a.family in ['panel-registrar','control-registrar']:
  adapter=here/a.family/'replay_adapter.py';option='--fixtures-root' if a.family=='panel-registrar' else '--fixtures';fixture=here/a.family if a.family=='panel-registrar' else here/a.family/'NATIVE-SIX.json';args=[[str(adapter),'--executable',str(exe),option,str(fixture),'--out',str(work/'native-provider-replay.json')]]
 for i,argv in enumerate(args):
  actual=([str(root/'uc-library/.venv/bin/python'),'-B',*argv] if a.family in ['panel-registrar','control-registrar'] else [str(exe),*argv]);result=subprocess.run(actual,cwd=root,env=env,text=True,capture_output=True,timeout=60);(work/f'{i}.log').write_text(result.stdout+result.stderr);commands.append(dict(argv=actual,returncode=result.returncode));assert result.returncode==0,(actual,result.stdout,result.stderr)
 (work/'receipt.json').write_text(json.dumps(dict(family=a.family,assertions=dict(effective_NDEBUG_flags=effective,active=True,actual_compile_entry=compile_row),executable_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),bindings_sha256=hashlib.sha256((here/'BINDINGS.json').read_bytes()).hexdigest(),commands=commands,scope=family['domain'],historical_provenance=family['historical_provenance']),indent=2)+'\n');print('PASS',a.family,'proof',work/'receipt.json')
if __name__=='__main__':main()
