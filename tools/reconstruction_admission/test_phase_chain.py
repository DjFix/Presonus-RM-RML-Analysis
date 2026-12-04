import importlib.util,json,pathlib,tempfile,hashlib,copy,unittest
P=pathlib.Path(__file__).parent/'reviewed_phase_chain.py';spec=importlib.util.spec_from_file_location('chain',P);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ChainTests(unittest.TestCase):
 def setUp(self):
  root=next(p for p in P.resolve().parents if(p/'uc-library/tools/recovery/canonical_compile_bindings.py').is_file());self.t=tempfile.TemporaryDirectory(dir=root/'temp/recovery-work');self.addCleanup(self.t.cleanup);self.r=pathlib.Path(self.t.name);self.e=self.r/'new';self.e.mkdir();self.old=self.r/'old';self.old.mkdir();self.rows=[dict(label=k,returncode=0)for k in ['inventory','archive-bindings','tests','install','seal','local-symbol-role','local-symbol-mixer-role']]+[dict(label='local-symbol-provider-manifest',returncode=1)];self.orig=self.put(self.old/'commands',self.rows);self.rem=[dict(label=k,returncode=0,argv=[k],start_utc='2026-12-04T00:00:00+00:00',end_utc='2026-12-04T00:00:01+00:00')for k in ['local-symbol-provider-manifest','role-audit','installed-audit']];self.remaining=self.put(self.e/'commands.json',self.rem);self.exe=self.put(self.r/'executor',{});self.chain=dict(original_commands=self.orig,successful_prefix_count=7,remaining_commands=self.remaining,failed_phase_preserved=self.orig);self.logs={}
  for x in self.rem:self.logs[x['label']]=self.put(self.e/(x['label']+'.log'),{'actual':x['label']})
  self.copies={}
  for k in ['inventory.log','archive-bindings.json','archive-bindings.log','source-snapshot.json','validation.json','test-union.json','phase-provenance.json']:self.copies[k]=dict(source=self.put(self.old/k,{}),copy=self.put(self.e/k,{}))
  self.review=dict(approved=True,executor=self.exe,phase_chain=copy.deepcopy(self.chain),phase_logs=self.logs,copy_provenance=self.copies)
 def ref(self,p):return dict(path=str(p.relative_to(self.r)),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
 def put(self,p,v):p.write_text(json.dumps(v));return self.ref(p)
 def call(self):
  ref=self.put(self.r/'review',self.review);chain=dict(self.chain,root_review=ref);done=dict(mode='reviewed_phase_chain_successor',producer=self.exe,phase_chain=chain,commands=self.rows[:7]+self.rem)
  def bind(p,expected=None):
   p=pathlib.Path(p);p=p if p.is_absolute()else self.r/p
   assert expected is None or hashlib.sha256(p.read_bytes()).hexdigest()==expected
   return p
  return m.completion_commands(self.r,self.e,done,bind)
 def test_valid(self):self.assertEqual(len(self.call()),10)
 def test_unapproved_rejected(self):
  self.review['approved']=False
  with self.assertRaises(AssertionError):self.call()
 def test_fake_executor_rejected(self):
  self.review['executor']={'path':'other','sha256':'0'*64}
  with self.assertRaises(AssertionError):self.call()
 def test_missing_raw_log_rejected(self):
  del self.review['phase_logs']['role-audit']
  with self.assertRaises(KeyError):self.call()
 def test_missing_copy_provenance_rejected(self):
  del self.review['copy_provenance']['phase-provenance.json']
  with self.assertRaises(AssertionError):self.call()
if __name__=='__main__':unittest.main()
