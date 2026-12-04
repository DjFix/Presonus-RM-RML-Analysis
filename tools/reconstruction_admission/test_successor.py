import ast,copy,hashlib,json,pathlib,tempfile,unittest
P=pathlib.Path(__file__).parent/'assemble_mixer_local5.py'
ns=dict(read=lambda p:json.loads(p.read_text()),json=json)
tree=ast.parse(P.read_text());exec(compile(ast.Module(body=[x for x in tree.body if isinstance(x,ast.FunctionDef)and x.name in ('mixer_provider','completion_commands')],type_ignores=[]),str(P),'exec'),ns)
class SuccessorTests(unittest.TestCase):
 def setUp(self):
  root=next(p for p in P.resolve().parents if(p/'uc-library/tools/recovery/canonical_compile_bindings.py').is_file());self.tmp=tempfile.TemporaryDirectory(dir=root/'temp/recovery-work');self.addCleanup(self.tmp.cleanup);self.r=pathlib.Path(self.tmp.name);self.u=self.r/'bundle';self.m=self.u/'successor';self.old=self.u/'original';self.m.mkdir(parents=True);self.old.mkdir();self.ledger=self.r/'ledger';self.rows=[dict(label=str(i))for i in range(8)];self.ledger.write_text(json.dumps(self.rows,indent=2)+'\n');self.prefix=self.r/'prefix';self.prefix.write_text(json.dumps(self.rows[:6],indent=2)+'\n');self.original=dict(passed=True,producer={'path':'historical'},roles=[{'actual':True}],bindings={'ledger':self.sha(self.prefix)});(self.old/'RESULT.json').write_text(json.dumps(self.original));self.meta=dict(original_result=self.ref(self.old/'RESULT.json'),current_actual_ledger=self.ref(self.ledger),recovered_prefix=self.ref(self.prefix),actual_prefix_length=6,method='exact prefix serialization',new_execution_claimed=False,original_producer_identity_retained=True,reason='frozen ledger')
 def sha(self,p):return hashlib.sha256(p.read_bytes()).hexdigest()
 def ref(self,p):return dict(path=str(p.relative_to(self.r)),sha256=self.sha(p))
 def bind(self,p,expected=None):
  p=pathlib.Path(p);p=p if p.is_absolute()else self.r/p
  assert expected is None or self.sha(p)==expected
  return p
 def call(self,change=None):
  result=dict(self.original);result['bindings']={'prefix':self.sha(self.prefix)};result['metadata_successor']=self.meta
  if change:change(result)
  p=self.m/'RESULT.json';p.write_text(json.dumps(result));(self.u/'FINITE-LOCAL-PROVIDERS.json').write_text(json.dumps(dict(version=1,scope='explicit-disjoint-local-providers',providers=dict(mixer_local5=dict(bundle=str(self.m.relative_to(self.r)),receipt=self.ref(p))))))
  return ns['mixer_provider'](self.r,self.u,self.bind)
 def test_valid(self):self.assertEqual(self.call()[:2],(self.m,self.old))
 def test_role_changes_rejected(self):
  with self.assertRaises(AssertionError):self.call(lambda r:r.update(roles=[]))
 def test_fake_execution_rejected(self):
  self.meta['new_execution_claimed']=True
  with self.assertRaises(AssertionError):self.call()
 def test_changed_prefix_rejected(self):
  self.prefix.write_text(json.dumps(self.rows[:5],indent=2)+'\n');self.meta['recovered_prefix']=self.ref(self.prefix)
  with self.assertRaises(AssertionError):self.call()
 def test_bad_original_hash_rejected(self):
  self.meta['original_result']['sha256']='0'*64
  with self.assertRaises(AssertionError):self.call()
if __name__=='__main__':unittest.main()
