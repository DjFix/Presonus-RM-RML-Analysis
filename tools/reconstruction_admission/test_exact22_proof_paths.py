"""Only actual admitted proof-pointer normalization; no DB or assembly."""
import pathlib,sys,unittest
R=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tools/reconstruction_admission'))
import append_exact22_observations as m
class ProofPaths(unittest.TestCase):
 def test_actual_absolute_pending_inside_root(self):
  p=R/'uc-library/validation/final22-admission-20261204-full02/new-pending.fragment.json'
  self.assertEqual(m.admitted_proof_reference(R,dict(validation=str(p),validation_sha256='digest')),dict(path=str(p.relative_to(R)),sha256='digest'))
 def test_relative_ready_inside_library(self):
  self.assertEqual(m.admitted_proof_reference(R,dict(validation='validation/proof.json',validation_sha256='digest')),dict(path='uc-library/validation/proof.json',sha256='digest'))
 def test_absolute_outside_root_rejected(self):
  with self.assertRaisesRegex(ValueError,'outside repository'):m.admitted_proof_reference(R,dict(validation='/tmp/proof.json',validation_sha256='digest'))
 def test_parent_escape_rejected(self):
  with self.assertRaisesRegex(ValueError,'Parent traversal'):m.admitted_proof_reference(R,dict(validation='../../proof.json',validation_sha256='digest'))
if __name__=='__main__':unittest.main()
