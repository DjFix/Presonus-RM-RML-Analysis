"""Exact aggregate custody tests; immutable JSON only, no reconstruction/replay."""
import copy,hashlib,json,pathlib,sys,unittest
sys.dont_write_bytecode=True
R=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tools/reconstruction_admission'))
import assemble_final22 as m
class CustodyTests(unittest.TestCase):
 def setUp(self):
  p=R/'evidence/recovery/2026-12-04/final15-proof-plan01/PLAN22-03-AGGREGATE-CUSTODY.json';plan=json.loads(p.read_text());self.family=next(x for x in plan['shared_handoffs'].values()if'aggregate_acceptance_custody'in x);self.custody=copy.deepcopy(self.family['aggregate_acceptance_custody']);self.data={}
  def readref(ref):
   p=R/ref['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==ref['sha256'];return json.loads(p.read_text())
  for ref in [self.family['handoff'],self.family['local_acceptance'],self.custody['aggregate_handoff'],self.custody['aggregate_proof'],self.custody['relocation_provenance']]+[x['preserved_ref']for x in self.custody['members']]:self.data[ref['path']]=readref(ref)
  self.child=self.data[self.family['handoff']['path']];self.acceptance=self.data[self.family['local_acceptance']['path']]
 def run_custody(self):return m.validate_aggregate_custody(self.family['handoff'],self.child,self.acceptance,self.custody,lambda ref:self.data[ref['path']])
 def test_actual_six_child_hashes_targets_and_check_contracts(self):
  result=self.run_custody();self.assertTrue(result['aggregate_acceptance_only']);self.assertFalse(result['new_acceptance_execution_claimed'])
 def test_different_acceptance_aggregate_digest_rejected(self):
  self.acceptance['handoff_sha256']='0'*64
  with self.assertRaises(AssertionError):self.run_custody()
 def test_missing_child_custody_rejected(self):
  self.custody['members'].pop()
  with self.assertRaises(AssertionError):self.run_custody()
 def test_changed_preserved_child_digest_rejected(self):
  self.custody['members'][0]['preserved_ref']['sha256']='0'*64
  with self.assertRaises(AssertionError):self.run_custody()
 def test_boolean_cannot_substitute_target_coverage(self):
  member=self.custody['members'][-1];child=self.data[member['preserved_ref']['path']];child['originals']=copy.deepcopy(self.child['originals'])
  with self.assertRaises(AssertionError):self.run_custody()
 def test_boolean_cannot_substitute_exact_child_checks(self):
  child=self.data[self.custody['members'][-1]['preserved_ref']['path']];child['checks']=[]
  with self.assertRaises(AssertionError):self.run_custody()
 def test_foreign_unbound_child_rejected(self):
  self.family['handoff']['path']='unlisted-child.json'
  with self.assertRaises(AssertionError):self.run_custody()
 def test_bad_original_relocation_mapping_rejected(self):
  row=self.data[self.custody['relocation_provenance']['path']];target=self.custody['members'][0]['provenance_snapshot'];next(x for x in row if x['snapshot']==target)['source']='/unrelated/HANDOFF.json'
  with self.assertRaises(AssertionError):self.run_custody()
 def test_duplicate_original_member_ref_rejected(self):
  self.custody['members'][1]['original_ref']=copy.deepcopy(self.custody['members'][0]['original_ref'])
  with self.assertRaises(AssertionError):self.run_custody()
if __name__=='__main__':unittest.main()
