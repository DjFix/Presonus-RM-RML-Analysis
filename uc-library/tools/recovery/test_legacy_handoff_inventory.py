import unittest
from legacy_handoff_inventory import identities, references


class LegacySchemas(unittest.TestCase):
    def test_filename_hash_maps_preserve_expected_hash(self):
        value={'files':{'validation/proof.json':'c'*64,'other.json':'not-a-hash'}}
        self.assertEqual(references(value),[('validation/proof.json','c'*64)])

    def test_exact_hash_and_name_required_with_historical_key(self):
        value={'originals':[{'ELF_sha256':'a'*64,'mangled':'_Z1fv'},{'mangled':'_Z1gv'}]}
        self.assertEqual(identities(value),{('a'*64,'_Z1fv')})

    def test_aggregate_paths_and_hash_bound_links_are_preserved(self):
        value={'handoffs':['candidate/HANDOFF-1.json'],'proof':{'path':'proof.json','sha256':'b'*64}}
        self.assertEqual(set(references(value)),{('candidate/HANDOFF-1.json',None),('proof.json','b'*64)})


if __name__=='__main__':unittest.main()
