"""Pure guard regressions: no build/archive, SQL, native or assembly execution."""
import copy
import pathlib
import sys
import unittest
sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import assemble_final22 as m


def completion():
    labels = ['configure','capture','build','inventory','archive-bindings','tests','seal','install','local-symbol-role','local-symbol-mixer-role','local-symbol-provider-manifest','role-audit','installed-audit']
    rows = [dict(label=name,returncode=0,argv=[name])for name in labels]
    for row in rows:
        if row['label']=='tests':row['argv']=['ctest','--test-dir','build','--output-on-failure','--parallel','4']
        if row['label']=='local-symbol-role':row['argv']+=['--force-fresh-role','--barrier-released']
        if row['label']=='local-symbol-mixer-role':row['argv']+=['--barrier-released']
    return dict(passed=True,platform='linux',test_suites=2114,producer={'path':'uc-library/tools/recovery/validate_linux_integration.py'},commands=rows)


def entry():
    return dict(exact_entry_reviewed=True,declaration_reviewed=True,source_port_reviewed=True,behavior_reviewed=True,route_reviewed=True,handoff_note_scope_reviewed=True,
                actual_intersection_reviewed=True,actual_intersection_domain='Actual same receiver and bounded domain.',native_equivalence_claimed=False,
                handoff_note_scope_review='Exact per-entry notes reviewed; cross-target notes remain historical context.',limitations=['Bounded domain; no original ARM ABI claim.'],classification='ready',pending_reasons=[],declaration_uncertainties=[],native_behavior_differences=[],typed_receiver_and_argument_provenance='Actual receiver',
                actual_lifecycle_or_behavior_domain='Actual retained lifecycle',evidence=[{'path':'evidence'}],native_expected={'path':'original'},native_expected_provenance={'path':'range'},route={'kind':'checked_canonical_replay'})


class FreshFullTests(unittest.TestCase):
    def test_exact_fresh2114(self):self.assertEqual(len(m.require_fresh_completion(completion())),13)
    def test_old2107_rejected(self):
        d=completion();d['test_suites']=2107
        with self.assertRaises(AssertionError):m.require_fresh_completion(d)
    def test_inherited_union_rejected_even_when2114(self):
        for key in ('mode','test_union','phase_chain','test_result_mode'):
            d=completion();d[key]={}
            with self.subTest(key=key),self.assertRaises(AssertionError):m.require_fresh_completion(d)
    def test_each_local_role_mandatory(self):
        for label in ('local-symbol-role','local-symbol-mixer-role','local-symbol-provider-manifest'):
            d=completion();d['commands']=[x for x in d['commands']if x['label']!=label]
            with self.subTest(label=label),self.assertRaises(AssertionError):m.require_fresh_completion(d)
    def test_upgrade_reuse_not_accepted(self):
        d=completion();next(x for x in d['commands']if x['label']=='local-symbol-role')['argv'].remove('--force-fresh-role')
        with self.assertRaises(AssertionError):m.require_fresh_completion(d)
    def test_filtered_ctest_rejected(self):
        for flag in ('-R','-Rfamily','--tests-regex=family','--rerun-failed'):
            d=completion();next(x for x in d['commands']if x['label']=='tests')['argv'].append(flag)
            with self.subTest(flag=flag),self.assertRaises(AssertionError):m.require_fresh_completion(d)
    def test_failed_phase_or_reordered_roles_rejected(self):
        d=completion();d['commands'][6]['returncode']=1
        with self.assertRaises(AssertionError):m.require_fresh_completion(d)
        d=completion();d['commands'][5],d['commands'][8]=d['commands'][8],d['commands'][5]
        with self.assertRaises(AssertionError):m.require_fresh_completion(d)


class ClassificationTests(unittest.TestCase):
    def test_unreviewed_handoff_note_scope_rejected(self):
        d=entry();d['handoff_note_scope_reviewed']=False
        with self.assertRaises(AssertionError):m.validate_entry(d)

    def test_explicit_ready(self):self.assertEqual(m.validate_entry(entry()),'ready')
    def test_behavior_only_pending_is_supported(self):
        d=entry();d.update(classification='pending',pending_reasons=['behavior_mismatch'],native_behavior_differences=['Native queue reports true; portable failure returns false.'],behavior_mismatch_review='Preserve explicit bounded discrepancy, pending behavior.')
        self.assertEqual(m.validate_entry(d),'pending');self.assertEqual(d['declaration_uncertainties'],[])
    def test_constructor_tagged_listener_cannot_be_ready(self):
        d=entry();d['mangled']='_ZN8Presonus2UC20NetworkClientManagerC1Ev'
        with self.assertRaises(AssertionError):m.validate_entry(d)
        d.update(classification='pending',pending_reasons=['behavior_mismatch'],native_behavior_differences=['Tagged local listener differs from original default initialization.'],behavior_mismatch_review='Known provider mismatch',provider_initialization_review='Original default route unavailable; local queue only.')
        self.assertEqual(m.validate_entry(d),'pending')
    def test_constructor_cannot_be_return_pending(self):
        d=entry();d.update(mangled='_ZN8Presonus2UC20NetworkClientManagerC2Ev',classification='pending',pending_reasons=['return_type_unresolved'],declaration_uncertainties=['wrong category'])
        with self.assertRaises(AssertionError):m.validate_entry(d)
    def test_return_pending_remains_separate(self):
        d=entry();d.update(classification='pending',pending_reasons=['return_type_unresolved'],declaration_uncertainties=['Original return not established.'])
        self.assertEqual(m.validate_entry(d),'pending')
    def test_behavior_mismatch_cannot_hide_as_return(self):
        d=entry();d.update(classification='pending',pending_reasons=['behavior_mismatch'],declaration_uncertainties=['unknown return'])
        with self.assertRaises(AssertionError):m.validate_entry(d)
    def test_unknown_declaration_cannot_be_ready(self):
        d=entry();d['declaration_uncertainties']=['unknown original return']
        with self.assertRaises(AssertionError):m.validate_entry(d)
    def test_adaptation_requires_review_for_ready(self):
        d=entry();d['native_behavior_differences']=['Explicit source-port adaptation']
        with self.assertRaises(AssertionError):m.validate_entry(d)
        d['bounded_adaptation_reviewed']=True;self.assertEqual(m.validate_entry(d),'ready')
    def test_no_inferred_review_or_empty_intersection(self):
        d=entry();d['actual_intersection_reviewed']=False
        with self.assertRaises(AssertionError):m.validate_entry(d)


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.source='uc-library/src/Presonus/UC/NetworkClientManager.cpp'
        self.prod='temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UC/NetworkClientManager.cpp.o'
        self.obs='temp/core-upstream/root-integration-01/CMakeFiles/network_lifecycle10_observation.dir/src/Presonus/UC/NetworkClientManager.cpp.o'
        self.p={'objects':[dict(source=self.source,object={'path':self.prod})],'link':None}
        self.o={'objects':[dict(source=self.source,object={'path':self.obs})],'link':{'argv':['c++','CMakeFiles/network_lifecycle10_observation.dir/src/Presonus/UC/NetworkClientManager.cpp.o','-o','replay']}}
    def test_separate_production_and_observation(self):
        self.assertEqual(m.validate_network_pair(self.source,self.p,self.o),dict(canonical_production_executed=False,instrumented_observation_executed=True))
    def test_production_cannot_be_labelled_observed(self):
        self.o['objects'][0]['object']['path']=self.prod
        with self.assertRaises(AssertionError):m.validate_network_pair(self.source,self.p,self.o)
    def test_symbol_presence_without_actual_object_link_rejected(self):
        self.o['link']['argv']=['c++','-o','replay']
        with self.assertRaises(AssertionError):m.validate_network_pair(self.source,self.p,self.o)
    def test_canonical_object_direct_link_forbidden(self):
        self.o['link']['argv'].append(self.prod)
        with self.assertRaises(AssertionError):m.validate_network_pair(self.source,self.p,self.o)


class SupplementaryStorageTests(unittest.TestCase):
    def setUp(self):
        self.exe=m.BUILD/'storage_findlocal02_replay'
        self.blocks={'storage7_findlocal':{'argv':['python','--executable',str(self.exe)]},
                     'storage7_providers':{'argv':['python','--executable',str(m.BUILD/'storage_remaining602_replay')]}}
    def test_findlocal_retains_separate_real_provider_route(self):
        primary,extra=m.test_executable_routes(self.exe,self.blocks,'storage7')
        self.assertEqual(primary,['storage7_findlocal']);self.assertEqual(extra,{'storage7_providers':m.BUILD/'storage_remaining602_replay'})
    def test_provider_cannot_stand_in_for_original_entry(self):
        del self.blocks['storage7_findlocal']
        with self.assertRaises(AssertionError):m.test_executable_routes(self.exe,self.blocks,'storage7')
    def test_arbitrary_supplement_name_forbidden(self):
        self.blocks['unrelated']=self.blocks.pop('storage7_providers')
        with self.assertRaises(AssertionError):m.test_executable_routes(self.exe,self.blocks,'storage7')
    def test_wrong_provider_binary_forbidden(self):
        self.blocks['storage7_providers']['argv'][-1]=str(m.BUILD/'fake_provider')
        with self.assertRaises(AssertionError):m.test_executable_routes(self.exe,self.blocks,'storage7')
    def test_network_cannot_use_storage_supplement(self):
        with self.assertRaises(AssertionError):m.test_executable_routes(self.exe,self.blocks,'network10')


class InstalledCoreOrderingTests(unittest.TestCase):
    def setUp(self):
        self.a={'installed_core_bindings':[{'installed_path':'a','source_path':'source/a','sha256':'aaa'},{'installed_path':'b','source_path':'source/b','sha256':'bbb'}],'link':{'argv':['first','second']},'objects':[{'path':'one'},{'path':'two'}]}
    def test_only_installed_row_order_is_ignored(self):
        b=copy.deepcopy(self.a);b['installed_core_bindings'].reverse()
        self.assertTrue(m.canonical_payload_equal(self.a,b))
    def test_duplicate_installed_path_rejected(self):
        b=copy.deepcopy(self.a);b['installed_core_bindings'].append(b['installed_core_bindings'][0])
        with self.assertRaises(AssertionError):m.canonical_payload_equal(self.a,b)
    def test_changed_header_bytes_rejected(self):
        b=copy.deepcopy(self.a);b['installed_core_bindings'][0]['sha256']='changed'
        self.assertFalse(m.canonical_payload_equal(self.a,b))
    def test_link_argv_order_stays_exact(self):
        b=copy.deepcopy(self.a);b['link']['argv'].reverse()
        self.assertFalse(m.canonical_payload_equal(self.a,b))
    def test_object_order_stays_exact(self):
        b=copy.deepcopy(self.a);b['objects'].reverse()
        self.assertFalse(m.canonical_payload_equal(self.a,b))


if __name__=='__main__':unittest.main()
