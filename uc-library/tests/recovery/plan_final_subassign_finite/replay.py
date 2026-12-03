import json,pathlib,subprocess,sys
fixture=json.loads(pathlib.Path(sys.argv[2]).read_text());count=0
for i,row in enumerate(fixture['cases']):
 c=row['config'];args=[str(c[k])for k in('visible','mixer','subs','subcount','selected','items','offset','slots','sourcepattern')];p=subprocess.run([sys.argv[1]]+args,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE);assert p.returncode==0,(i,c,p.returncode,p.stdout,p.stderr);actual=json.loads(p.stdout)
 if actual!=row['expected']:
  mismatch={'case_index':i,'config':c,'expected':row['expected'],'actual':actual};pathlib.Path(sys.argv[3]).parent.mkdir(parents=True,exist_ok=True);pathlib.Path(sys.argv[3]).write_text(json.dumps(mismatch,indent=2));raise AssertionError(str(mismatch))
 count+=1
print(count,'direct exact SubAssign cases agree: full16 rows, actual CCL alias notification/null-clear order')
