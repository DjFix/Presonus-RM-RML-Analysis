import json,pathlib,subprocess,sys
f=json.loads(pathlib.Path(sys.argv[2]).read_text());count=0
for row in f['cases']:
 children=(0,2,1)[(0,0x55,0xa5).index(row['fill'])];p=subprocess.run([sys.argv[1],str(row['extra_count']),str(row['alias_count']),str(children)],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE);assert p.returncode==0,(row['extra_count'],row['alias_count'],children,p.returncode,p.stdout,p.stderr);actual=json.loads(p.stdout);expected=[]
 for event in row['target_events']:
  if event['kind']=='extra_vector_provider_entry':
   if row['extra_count']:expected.append('extra_storage_release')
  elif event['kind']=='alias_vector_provider_entry':
   if row['alias_count']:expected.append('alias_storage_release')
  elif event['kind']=='Component_provider_entry':expected+=['Component_provider_entry','Component_provider_return']
  else:raise ValueError(event)
 expected.append('preset_composition_storage_release')
 assert actual['events']==expected,(row,actual,expected)
 assert actual['scene_self_frees']==0 and actual['preset_composition_frees']==1 and actual['extra_count']==row['extra_count']and actual['alias_count']==actual['alias_objects_freed']==row['alias_count']and actual['children']==children and actual['borrowed_survive'],actual
 count+=1
print(count,'exact ScenesD1 cases: real extra/base vector then CCL ownership cleanup; no self free; explicit composed Presets storage release')
