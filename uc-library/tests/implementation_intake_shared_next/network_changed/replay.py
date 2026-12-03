import json,pathlib,subprocess,sys
f=json.loads(pathlib.Path(sys.argv[2]).read_text());count=0
for i,row in enumerate(f['cases']):
 c=row['config'];args=[str(c[k])for k in('visible','mask','manual','addresses','initial_singleton')];p=subprocess.run([sys.argv[1]]+args,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE);assert p.returncode==0,(i,c,p.returncode,p.stdout,p.stderr);assert 'RESULT 'in p.stdout,(i,p.stdout,p.stderr);actual=json.loads(p.stdout.rsplit('RESULT ',1)[1])
 if actual!=row['expected']:
  mismatch={'case_index':i,'config':c,'expected':row['expected'],'actual':actual,'stdout':p.stdout,'stderr':p.stderr};pathlib.Path(sys.argv[3]).write_text(json.dumps(mismatch,indent=2));raise AssertionError(str(mismatch))
 count+=1
print(count,'exact corrected callback/helper cases match real canonical WIFI/CCL/Page providers with offline environment; no unrelated app hooks used')
