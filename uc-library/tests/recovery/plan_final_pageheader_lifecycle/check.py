import json,pathlib,subprocess,sys
f=json.loads(pathlib.Path(sys.argv[2]).read_text());count=0
for row in f['cases']:
 variant='D0'if row['mangled'].endswith('D0Ev')else'D1';children=(0,1,2)[(0,0x55,0xa5).index(row['fill'])];p=subprocess.run([sys.argv[1],variant,str(row['alias_count']),str(children)],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE);assert p.returncode==0,(row['mangled'],row['alias_count'],children,p.returncode,p.stdout,p.stderr);actual=json.loads(p.stdout);expected=[]
 for event in row['target_events']:
  if event['kind']=='alias_vector_provider_entry':
   if row['alias_count']:expected.append('alias_storage_release')
  elif event['kind']=='Component_provider_entry':expected.append('Component_provider_entry');expected+=['parameter_storage_release']if row['alias_count']else[];expected.append('Component_provider_return')
  elif event['kind']=='original_deleting_destructor_delete_call':expected.append('subject_delete')
  else:raise ValueError(event)
 assert actual['events']==expected,(row,actual,expected)
 assert actual['alias_count']==actual['alias_objects_freed']==row['alias_count']and actual['children']==children and actual['subject_frees']==int(variant=='D0')and actual['borrowed_survive'],actual
 count+=1
print(count,'exact PageHeader source-port lifecycle cases: production addAlias storage release before real CCL cleanup, exact self-free distinction')
