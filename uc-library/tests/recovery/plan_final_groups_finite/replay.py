import json,pathlib,subprocess,sys
f=json.loads(pathlib.Path(sys.argv[2]).read_text());count=0
for i,row in enumerate(f['cases']):
 c=row['config'];args=[c[k] for k in ('kind','group','selected','mixer','slave','mapping','mode','active','automatic','pattern')];p=subprocess.run([sys.argv[1]]+list(map(str,args)),text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE);assert p.returncode==0,(i,c,p.returncode,p.stdout,p.stderr);actual=json.loads(p.stdout)
 if actual!=row['expected']:
  mismatch={'case_index':i,'config':c,'actual':actual,'expected':row['expected'],'differences':{k:[row['expected'][k],actual.get(k)]for k in row['expected'] if row['expected'][k]!=actual.get(k)}}
  pathlib.Path(sys.argv[3]).parent.mkdir(parents=True,exist_ok=True);pathlib.Path(sys.argv[3]).write_text(json.dumps(mismatch,indent=2));raise AssertionError(str(mismatch))
 count+=1
print(count,'direct groups portable/native cases agree')
