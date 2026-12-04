"""Finite rejection guards; no compiler/native/replay execution and no archive copies."""
import json,time,unittest
from pathlib import Path
from local_symbol_evidence.mixer_local_binding import EXACT,OWNER,verify
R=Path(__file__).resolve().parents[3]
class FiniteMixerLocalPolicy(unittest.TestCase):
 def attempt(self,target,names,bundle):
  return verify(R,R/'temp/core-upstream/root-integration-01',R/'temp/unused-negative-prefix',target,names,{'rm':{OWNER.removeprefix('uc-library/')}},None,bundle)
 def test_wrong_role(self):
  with self.assertRaises(AssertionError):self.attempt('presonus_cs18_components',EXACT,R/'temp/unused')
 def test_extra_identity(self):
  with self.assertRaises(AssertionError):self.attempt('presonus_uc',EXACT|{'unreviewed'},R/'temp/unused')
 def test_partial_identity_group(self):
  with self.assertRaises(AssertionError):self.attempt('presonus_uc',EXACT-{next(iter(EXACT))},R/'temp/unused')
 def test_uninstalled_proof_rejected(self):
  output=R/'temp/test-work/mixer-local5-negative'/str(time.time_ns());output.mkdir(parents=True)
  (output/'RESULT.json').write_text(json.dumps({'passed':True,'scope':'current-build-role-source-provider-probe-only-NOT-installed'}))
  with self.assertRaises(AssertionError):self.attempt('presonus_uc',EXACT,output)
if __name__=='__main__':unittest.main()
