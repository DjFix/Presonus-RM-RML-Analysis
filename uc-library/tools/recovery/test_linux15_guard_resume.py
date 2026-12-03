#!/usr/bin/env python3
"""Small synthetic raw-receipt tests; no CTest/native/build execution."""
import copy
import hashlib
import importlib.util
import json
import os
import pathlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'uc-library/tools/registry/orm.py').exists())
TOOLS = Path(os.environ.get('PRESONUS_RESUME_TEST_TOOLS', ROOT/'uc-library/tools/recovery'))
sys.path.insert(0,str(ROOT/'uc-library/tools/recovery'))
import integration_preflight
spec=importlib.util.spec_from_file_location('resume_under_test',TOOLS/'linux15_guard_resume.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class ResumeTests(unittest.TestCase):
    def setUp(self):
        scratch=ROOT/'temp/test-work/linux15-resume-unit';scratch.mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=scratch);self.root=Path(self.tmp.name)
        self.lib=self.root/'uc-library';self.lib.mkdir();(self.lib/'CMakeLists.txt').write_text('project(unit)\n')
        (self.lib/'src').mkdir();(self.lib/'src/A.cpp').write_text('int a;\n')
        (self.lib/'tools/recovery').mkdir(parents=True)
        (self.lib/'tools/recovery/linux15_guard_resume.py').write_bytes((TOOLS/'linux15_guard_resume.py').read_bytes())
        self.build=self.root/'temp/build';self.build.mkdir(parents=True)
        self.put('artifact','frozen executable');self.put('compile','frozen commands')
        tests=[{'name':n,'command':['python','adapter.py','--link-maps',guard],'properties':[]} for n,guard in [('passed','old.json'),('failed','old.json')]]
        current=copy.deepcopy(tests);current[1]['command'][-1]='new.json'
        self.review={'version':1,'approved_by':'Root synthetic','expected_suites':2,'build':'temp/build','original_inventory':self.put('oldinv',{'tests':tests}),'current_inventory':self.put('newinv',{'tests':current}),'original_tests':self.put('oldlog','1/2 Test #1: passed .... Passed 0 sec\n2/2 Test #2: failed .... ***Failed 0 sec\n50% tests passed, 1 tests failed out of 2\n 2 - failed (Failed)\n'),'failures':['failed'],'argv_changes':[{'name':'failed','before':tests[1]['command'],'after':current[1]['command'],'reason':'guard successor','guard_review':'reviewed'}],'source_changes':[],'external_guard_changes':[],'rerun_names':['failed']}
        commands=[{'label':n,'argv':[],'returncode':0} for n in ['configure','capture','build','inventory','archive-bindings']]
        commands[2]['argv']=['cmake','--build',str(self.build),'--parallel','1']
        commands.append({'label':'tests','argv':[str(self.lib/'.venv/bin/ctest'),'--test-dir',str(self.build),'--output-on-failure','--parallel','1'],'returncode':8})
        self.review['original_commands']=self.put('commands',commands)
        self.review['original_logs']={'configure':self.put('configure.log','actual configure output'),'build':self.put('build.log','actual build output')}
        self.review['failure_reviews']={'failed':'reviewed synthetic guard failure'}
        self.review['configuration_commands']=self.put('configcommands',[{'label':'configure','returncode':0},{'label':'inventory','returncode':0}])
        frozen=integration_preflight.snapshot(self.lib)
        self.review['original_source_snapshot']=self.put('snapshot',frozen)
        self.review['original_inputs']=self.put('inputs',{'test_suites':2,'files':frozen})
        self.review['original_artifacts']=self.put('artifacts',{'coverage_review':'complete synthetic closure','files':{'artifact':m.sha(self.root/'artifact')},'compile_files':{'compile':m.sha(self.root/'compile')}})
        self.review['retry_commands']=self.put('retrycmd',[{'label':'tests','argv':[str(self.lib/'.venv/bin/ctest'),'--test-dir',str(self.build),'--output-on-failure','--parallel','1','--no-tests=error','-R','^(failed)$'],'returncode':0}])
        self.review['retry_tests']=self.put('retrylog','1/1 Test #2: failed .... Passed 0 sec\n100% tests passed, 0 tests failed out of 1\n')

    def tearDown(self): self.tmp.cleanup()

    def put(self,name,value):
        p=self.root/name;p.write_text(json.dumps(value) if not isinstance(value,str) else value)
        return {'path':name,'sha256':m.sha(p)}

    def test_positive_actual_union(self):
        result=m.verify_review(self.root,self.review,True)
        self.assertEqual([(r['name'],r['run']) for r in result['selection']],[('passed','original'),('failed','retry')])

    def test_actual_e15_trailing_label_failure_line(self):
        name='recovery_phantom_exact_destructors'
        raw='1/1 Test #2078: recovery_phantom_exact_destructors ....***Failed 0 sec\n0% tests passed, 1 tests failed out of 1\n\t2078 - recovery_phantom_exact_destructors (Failed)       lifecycle native panel phantom recovery\n'
        self.assertFalse(m.results(raw,{name})[name]['passed'])
        with self.assertRaisesRegex(ValueError,'failure list mismatch'):
            m.results(raw+' 2079 - unknown_extra_failure (Failed) injected\n',{name})

    def test_actual_test_target_closure_positional_and_named(self):
        source='uc-library/candidates/rolling200_02_rack_panel/replay.cpp'
        exe=str(self.build/'rack_panel_controls_replay')
        interpreter=self.lib/'.venv/bin/python';interpreter.parent.mkdir(parents=True)
        interpreter.symlink_to('/usr/bin/python3')
        tests=[{'name':'passed','command':[str(interpreter),'checker','--executable',exe],'properties':[]},{'name':'failed','command':[str(interpreter),'checker','replay',exe],'properties':[]}]
        old=m.inventory({'tests':tests})
        row={'directory':str(self.build),'file':str(self.root/source),'command':'c++ -o CMakeFiles/rack_panel_controls_replay.dir/candidates/rolling200_02_rack_panel/replay.cpp.o -c '+str(self.root/source)}
        closure={'compile_commands':self.put('table',[row]),'inventory':self.put('closureinv',{'tests':tests}),'records':[{'source':source,'compile_entries':[row],'targets':['rack_panel_controls_replay'],'tests':tests}]}
        review={'build':'temp/build','test_artifact_changes':[{'path':'placeholder'}],'test_target_closure':self.put('closure',closure)}
        allowed,consumers=m.exact_test_artifacts(self.root,review,old)
        second=dict(row,command=row['command'].replace('rack_panel_controls_replay.dir','OtherTarget.dir'))
        closure['compile_commands']=self.put('table',[row,second])
        review['test_target_closure']=self.put('closure',closure)
        with self.assertRaisesRegex(ValueError,'Incomplete original source compile-row closure'):m.exact_test_artifacts(self.root,review,old)
        closure['compile_commands']=self.put('table',[row])
        review['test_target_closure']=self.put('closure',closure)
        self.assertIn('temp/build/rack_panel_controls_replay',allowed)
        self.assertEqual(consumers['temp/build/rack_panel_controls_replay'],{'passed','failed'})
        closure['records'][0]['tests']=tests[1:]
        review['test_target_closure']=self.put('closure',closure)
        with self.assertRaisesRegex(ValueError,'Missing registered'):m.exact_test_artifacts(self.root,review,old)
        closure['records'][0]['tests']=tests
        review['test_target_closure']=self.put('closure',closure)
        (self.build/'rack_panel_controls_replay').symlink_to('/usr/bin/python3')
        with self.assertRaisesRegex(ValueError,'Path escapes repository'):m.exact_test_artifacts(self.root,review,old)

    def partial_fixture(self):
        review=copy.deepcopy(self.review)
        review['external_guard_changes']=[{'before':self.put('guard-before',{'v':1}),'after':self.put('guard-after',{'v':2}),'guard_review':'Root','consumer_closure_review':'both','consumers':['passed','failed']}]
        review['rerun_names']=['passed','failed']
        prior={k:v for k,v in review.items() if k not in ('retry_commands','retry_tests')}
        priorref=self.put('prior-approved',prior)
        argv=review['retry_commands'];cmd=json.loads((self.root/argv['path']).read_text())[0]
        cmd['returncode']=8;cmd['argv'][-1]='^(failed|passed)$'
        commands=[{'label':'inventory','returncode':0},{'label':'archive-bindings','returncode':0},cmd]
        partial={'approved_review':priorref,'preflight':self.put('prior-preflight',{'passed':True,'approved_review_sha256':priorref['sha256'],'suites':2,'reruns':2}),'commands':self.put('partial-commands',commands),'tests':review['original_tests'],'failures':['failed'],'source_changes':[],'guard_changes':[],'final_rerun_names':['failed'],'operator':m.file_ref(self.root,self.lib/'tools/recovery/linux15_guard_resume.py'),'launcher':self.put('prior-exit',{'returncode':1,'argv':['python','--review',str(self.root/priorref['path']),'--review-sha256',priorref['sha256']]})}
        partial['last_test_log']=self.put('LastTest-preserved.log','1/2 Testing: passed\n2/2 Testing: failed\n')
        retry=json.loads((self.root/review['retry_commands']['path']).read_text());retry[0]['last_test_log']=self.put('final-LastTest-preserved.log','2/2 Testing: failed\n')
        review['retry_commands']=self.put('retrycmd',retry)
        review['partial_retry']=partial
        return review

    def test_actual_partial_then_final_union(self):
        result=m.verify_review(self.root,self.partial_fixture(),True)
        self.assertEqual(result['rerun_names'],['failed'])
        self.assertEqual([(r['name'],r['run']) for r in result['selection']],[('passed','partial_retry'),('failed','retry')])

    def test_partial_union_sealer_three_actual_run_refs(self):
        review=self.partial_fixture();approved={k:v for k,v in review.items() if k not in ('retry_commands','retry_tests')}
        union={'producer':m.file_ref(self.root,self.lib/'tools/recovery/linux15_guard_resume.py'),'mode':'bounded_failed_test_resume','approved_review':self.put('partial-approved',approved),'review':self.put('partial-executed',review),'result':m.verify_review(self.root,review,True)}
        self.put('partial-union',union);evidence=self.root/'partial-seal';evidence.mkdir();output=self.root/'partial-seal.json'
        spec=importlib.util.spec_from_file_location('partial_sealer',TOOLS.parent/'seal_integration.py');seal=importlib.util.module_from_spec(spec);spec.loader.exec_module(seal)
        with patch.object(sys,'argv',['seal','--library',str(self.lib),'--repository',str(self.root),'--evidence',str(evidence),'--platform','linux','--baseline',str(self.root/'inputs'),'--test-union',str(self.root/'partial-union'),'--output',str(output)]):seal.main()
        report=json.loads(output.read_text());self.assertEqual(report['test_runs']['partial_retry']['commands'],review['partial_retry']['commands'])
        self.assertIn('final_last_test_log',report['test_runs'])
        self.assertEqual(report['test_log'],'oldlog')

    def test_partial_final_detail_tamper_rejected(self):
        review=self.partial_fixture();self.put('final-LastTest-preserved.log','tampered')
        with self.assertRaisesRegex(ValueError,'Final detailed'):m.verify_review(self.root,review,True)

    def test_partial_missing_pass_rejected(self):
        review=self.partial_fixture();review['partial_retry']['tests']=self.put('partial-missing','2/2 Test #2: failed ....***Failed 0 sec\\n50% tests passed, 1 tests failed out of 2\\n2 - failed (Failed)\\n')
        with self.assertRaisesRegex(ValueError,'Missing actual'):m.verify_review(self.root,review,True)

    def test_partial_unlisted_failure_rejected(self):
        review=self.partial_fixture();review['partial_retry']['failures']=[]
        with self.assertRaisesRegex(ValueError,'Unlisted partial failure'):m.verify_review(self.root,review,True)

    def test_partial_changed_passed_argv_requires_rerun(self):
        review=self.partial_fixture();new=json.loads((self.root/'newinv').read_text());before=new['tests'][0]['command'];after=list(before);after[-1]='third.json';new['tests'][0]['command']=after
        review['current_inventory']=self.put('changed-current',new)
        review['argv_changes'].append({'name':'passed','before':before,'after':after,'reason':'new guard','guard_review':'Root'})
        with self.assertRaisesRegex(ValueError,'final retry whitelist'):m.verify_review(self.root,review,False)

    def test_partial_unlisted_input_delta_rejected(self):
        review=self.partial_fixture();prior=json.loads((self.root/'prior-approved').read_text())
        prior['source_changes']=[{'path':'tools/recovery/linux15_guard_resume.py','current_sha256':'0'*64}]
        review['partial_retry']['approved_review']=self.put('prior-changed',prior)
        ref=review['partial_retry']['approved_review']
        review['partial_retry']['preflight']=self.put('other-preflight',{'passed':True,'approved_review_sha256':ref['sha256'],'suites':2,'reruns':2})
        review['partial_retry']['launcher']=self.put('other-exit',{'returncode':1,'argv':['python','--review',str(self.root/ref['path']),'--review-sha256',ref['sha256']]})
        with self.assertRaisesRegex(ValueError,'operator bytes|Unlisted continuation'):m.verify_review(self.root,review,False)

    def test_actual_three_success_summary_without_failed_clause(self):
        names={'plan_final_panel_input','current_sl49_family_replay','current_connection18_family_replay'}
        raw='1/3 Test #860: plan_final_panel_input .... Passed 0 sec\n2/3 Test #2000: current_sl49_family_replay .... Passed 67.52 sec\n3/3 Test #2001: current_connection18_family_replay .... Passed 80.44 sec\n100% tests passed out of 3\n'
        self.assertTrue(all(r['passed'] for r in m.results(raw,names).values()))
        with self.assertRaisesRegex(ValueError,'failed count|Non-100'):m.results(raw.replace('100%','99%'),names)
        failed=raw.replace('plan_final_panel_input .... Passed','plan_final_panel_input ....***Failed')+'860 - plan_final_panel_input (Failed)\n'
        with self.assertRaisesRegex(ValueError,'failed count'):m.results(failed,names)
        explicit=failed.replace('100% tests passed out of 3','100% tests passed, 1 tests failed out of 3')
        with self.assertRaisesRegex(ValueError,'Contradictory'):m.results(explicit,names)

    def test_tail_only_tooling_delta_and_subject_rejection(self):
        names=['tools/recovery/linux15_guard_resume.py','tools/recovery/test_linux15_guard_resume.py']
        (self.lib/names[1]).write_text('# unit07')
        previous=[self.put('operator06-archive','# operator06'),self.put('unit06-archive','# unit06')]
        rows=[{'path':name,'current_sha256':previous[i]['sha256'],'guard_review':'Root06'} for i,name in enumerate(names)]
        prior={'approved_by':'Root','source_changes':copy.deepcopy(rows),'partial_retry':{'source_changes':copy.deepcopy(rows)}}
        approved=self.put('tail-prior-approved',prior)
        executed=dict(prior,retry_commands=self.review['retry_commands'],retry_tests=self.review['retry_tests'])
        executedref=self.put('tail-prior-executed',executed)
        tests=json.loads((self.root/self.review['retry_commands']['path']).read_text())[0]
        commands=[{'label':'inventory','returncode':0},{'label':'archive-bindings','returncode':0},tests]
        evidence=self.root/'tail-evidence';evidence.mkdir();(evidence/'commands.json').write_text(json.dumps(commands))
        current=copy.deepcopy(executed);changes=[]
        for i,name in enumerate(names):
            current['source_changes'][i]['current_sha256']=m.sha(self.lib/name);current['source_changes'][i]['guard_review']='Root07'
            current['partial_retry']['source_changes'][i]['current_sha256']=m.sha(self.lib/name);current['partial_retry']['source_changes'][i]['guard_review']='Root07'
            changes.append({'path':name,'previous_sha256':previous[i]['sha256'],'current_sha256':m.sha(self.lib/name),'archive':previous[i]['path'],'guard_review':'Root07','consumer_closure_review':'no CTest consumer','consumers':[]})
        current['tail_continuation']={'approved_review':approved,'executed_review':executedref,'preflight':self.put('tail-prior-preflight',{'passed':True,'approved_review_sha256':approved['sha256']}),'commands':self.put('tail-prefix',commands),'evidence':'tail-evidence','operator':previous[0],'launcher':self.put('tail-old-exit',{'returncode':1,'argv':['python','--review-sha256',approved['sha256']]}),'source_changes':changes}
        self.assertEqual(m.verify_tail_continuation(self.root,current)['commands']['path'],'tail-prefix')
        current['test_artifact_changes']=[{'forbidden':'new test binary'}]
        with self.assertRaisesRegex(ValueError,'Tail changed tests/production/artifacts'):m.verify_tail_continuation(self.root,current)

    def test_missing_original_pass(self):
        self.review['original_tests']=self.put('oldlog','2/2 Test #2: failed .... ***Failed 0 sec\n50% tests passed, 1 tests failed out of 2\n2 - failed (Failed)\n')
        with self.assertRaisesRegex(ValueError,'Missing actual'):m.verify_review(self.root,self.review,True)

    def test_changed_passed_test(self):
        inv=json.loads((self.root/'newinv').read_text());inv['tests'][0]['command'][0]='other'
        self.review['current_inventory']=self.put('newinv',inv)
        with self.assertRaisesRegex(ValueError,'Changed passed'):m.verify_review(self.root,self.review,True)

    def test_stale_source(self):
        (self.lib/'src/A.cpp').write_text('int b;\n')
        with self.assertRaises(ValueError):m.verify_review(self.root,self.review,True)

    def test_unlisted_failure(self):
        self.review['failures']=[]
        with self.assertRaisesRegex(ValueError,'Unlisted failure'):m.verify_review(self.root,self.review,True)

    def test_missing_retry(self):
        self.review['retry_tests']=self.put('retrylog','100% tests passed, 0 tests failed out of 1\n')
        with self.assertRaisesRegex(ValueError,'Missing actual'):m.verify_review(self.root,self.review,True)

    def test_reviewed_guard_consumer_includes_passed(self):
        self.review['external_guard_changes']=[{'before':self.put('oldguard',{'v':1}),'after':self.put('newguard',{'v':2}),'guard_review':'reviewed guard semantics','consumer_closure_review':'both shared consumers','consumers':['passed','failed']}]
        with self.assertRaisesRegex(ValueError,'affected whitelist'):m.verify_review(self.root,self.review,True)

    def test_production_header_or_body_change_rejected(self):
        old=m.sha(self.lib/'src/A.cpp');arch=self.put('oldsrc','int a;\n')
        (self.lib/'src/A.cpp').write_text('int b;\n')
        self.review['source_changes']=[{'path':'src/A.cpp','previous_sha256':old,'current_sha256':m.sha(self.lib/'src/A.cpp'),'archive':arch['path'],'kind':'test-adapter','reason':'not lawful','guard_review':'root'}]
        with self.assertRaisesRegex(ValueError,'Production source'):m.verify_review(self.root,self.review,True)

    def test_exact_candidate_bound_by_original_inputs(self):
        name='candidates/rolling200_02_rack_panel/replay.cpp'
        source=self.lib/name;source.parent.mkdir(parents=True);source.write_text('old fixture')
        previous=m.sha(source);arch=self.put('candidate-before','old fixture');self.put('oracle','native original')
        frozen=integration_preflight.snapshot(self.lib);self.assertNotIn(name,frozen)
        self.review['original_inputs']=self.put('inputs',{'test_suites':2,'files':dict(frozen,**{name:previous})})
        source.write_text('reviewed fixture')
        self.review['source_changes']=[{'path':name,'kind':'test-adapter','previous_sha256':previous,'current_sha256':m.sha(source),'archive':arch['path'],'reason':'exact fixture','guard_review':'Root','unchanged_assertions_review':'Root preserved assertions','compile_closure_review':'synthetic exact fixture','native_oracle_review':'bound original','native_oracle_files':{'oracle':m.sha(self.root/'oracle')},'consumers':['failed'],'consumer_closure_review':'exact sole consumer'}]
        result=m.verify_review(self.root,self.review,True)
        self.assertNotIn(name,result['effective_snapshot'])
        self.assertEqual(result['files'][name],m.sha(source))
        self.put('inputs',{'test_suites':2,'files':frozen});self.review['original_inputs']=self.put('inputs',{'test_suites':2,'files':frozen})
        with self.assertRaisesRegex(ValueError,'Exact rack fixture missing'):m.verify_review(self.root,self.review,True)

    def test_reviewed_test_adapter(self):
        tests=self.lib/'tests/recovery';tests.mkdir(parents=True)
        source=tests/'adapter.py';source.write_text('assert True\nprint(1)\n')
        old=m.sha(source);arch=self.put('oldadapter',source.read_text());self.put('oracle','sealed independent native fixture')
        frozen=integration_preflight.snapshot(self.lib)
        self.review['original_source_snapshot']=self.put('snapshot',frozen)
        self.review['original_inputs']=self.put('inputs',{'test_suites':2,'files':frozen})
        source.write_text('assert True\nprint(2)\n')
        self.review['source_changes']=[{'path':'tests/recovery/adapter.py','kind':'test-adapter','previous_sha256':old,'current_sha256':m.sha(source),'archive':arch['path'],'reason':'output protocol only','guard_review':'Root exact body review','unchanged_assertions_review':'assert True unchanged','compile_closure_review':'interpreted only','native_oracle_review':'bound original native fixture','native_oracle_files':{'oracle':m.sha(self.root/'oracle')},'consumers':['failed'],'consumer_closure_review':'exact sole importer'}]
        self.assertTrue(m.verify_review(self.root,self.review,True)['passed'])
        self.put('oracle','changed oracle')
        with self.assertRaisesRegex(ValueError,'Native oracle changed'):m.verify_review(self.root,self.review,True)

    def test_union_sealer_keeps_genuine_failed_log(self):
        approved={k:v for k,v in self.review.items() if k not in ('retry_commands','retry_tests')}
        union={'producer':m.file_ref(self.root,self.lib/'tools/recovery/linux15_guard_resume.py'),'mode':'bounded_failed_test_resume','approved_review':self.put('approved',approved),'review':self.put('executed',self.review),'result':m.verify_review(self.root,self.review,True)}
        unionref=self.put('union',union)
        self.put('configure.log','actual configure output');self.put('build.log','actual build output')
        evidence=self.root/'resume';evidence.mkdir();output=self.root/'seal.json'
        spec=importlib.util.spec_from_file_location('seal_under_test',TOOLS.parent/'seal_integration.py');seal=importlib.util.module_from_spec(spec);spec.loader.exec_module(seal)
        with patch.object(sys,'argv',['seal','--library',str(self.lib),'--repository',str(self.root),'--evidence',str(evidence),'--platform','linux','--baseline',str(self.root/'inputs'),'--test-union',str(self.root/'union'),'--output',str(output)]):seal.main()
        report=json.loads(output.read_text())
        self.assertEqual(m.verified_build_receipt(self.root,evidence,[]),m.verify_union(self.root,unionref)['original_labels']['build'])
        self.assertTrue(report['ctest_passed']);self.assertEqual(report['test_log'],'oldlog')
        self.assertIn('***Failed',(self.root/report['test_log']).read_text())
        self.assertEqual(report['test_union'],unionref)
        broken=copy.deepcopy(union);broken['result']['test_suites']=3;ref=self.put('brokenunion',broken)
        with self.assertRaisesRegex(ValueError,'Union result changed'):m.verify_union(self.root,ref)

    def test_changed_artifact(self):
        self.put('artifact','changed executable')
        with self.assertRaisesRegex(ValueError,'Compiled artifact'):m.verify_review(self.root,self.review,True)



# Reviewed2099 evolution: exact producer provenance and finite assertion targets.
class EvolutionTests(unittest.TestCase):
 def test_only_exact2099_generation_and_preserved2078(self):
  self.assertEqual(m.expected_run_suites({'expected_suites':2078}),2078)
  self.assertEqual(m.expected_run_suites({'expected_suites':2099,'original_commands':{'path':'evidence/recovery/2026-12-03/implementation-intake-linux16-retry03/commands.json'}}),2099)
  for review in [{'expected_suites':2100},{'expected_suites':2099,'original_commands':{'path':'some-other-fullrun'}}]:
   with self.assertRaises(ValueError):m.expected_run_suites(review)
 def test_historical_identity_preserved_unknown_and_drift_rejected(self):
  base=ROOT/'temp/test-work/resume2099-identity';base.mkdir(parents=True,exist_ok=True)
  with tempfile.TemporaryDirectory(dir=base)as tmp:
   root=pathlib.Path(tmp);canonical=root/'uc-library/tools/recovery/linux15_guard_resume.py';canonical.parent.mkdir(parents=True);canonical.write_bytes(b'current executed producer')
   archive=root/'archive/old.py';archive.parent.mkdir();archive.write_bytes(b'old actually executed producer');h=m.sha(archive);producer={'path':'uc-library/tools/recovery/linux15_guard_resume.py','sha256':h}
   with patch.dict(m.HISTORICAL_RESUME_PRODUCERS,{h:{'path':'archive/old.py','sha256':h}},clear=True):
    result=m.verify_recorded_producer(root,producer);self.assertEqual(result['mode'],'historical_identity_only');self.assertFalse(result['current_freshness_waived']);self.assertEqual(result['recorded'],producer)
    archive.write_bytes(b'tampered')
    with self.assertRaisesRegex(ValueError,'Archived historical'):m.verify_recorded_producer(root,producer)
    with self.assertRaisesRegex(ValueError,'Unknown historical'):m.verify_recorded_producer(root,dict(producer,sha256='0'*64))
 def test_archived_producer_does_not_skip_current_source_freshness(self):
  producer={'path':'uc-library/tools/recovery/linux15_guard_resume.py','sha256':'a'*64};review={'version':1};union={'producer':producer,'review':{'path':'review','sha256':'b'*64},'approved_review':{'path':'approved','sha256':'c'*64},'result':{},'mode':'bounded_failed_test_resume'}
  def load(root,ref):return union if ref['path']=='union' else review
  with patch.object(m,'load',side_effect=load),patch.object(m,'verify_recorded_producer',return_value={'mode':'historical_identity_only'}),patch.object(m,'verify_review',side_effect=ValueError('stale current source'))as check:
   with self.assertRaisesRegex(ValueError,'stale current source'):m.verify_union(ROOT,{'path':'union','sha256':'d'*64})
   check.assert_called_once_with(ROOT,review,True)
 def test_exact_three_flag_insertions_only(self):
  lines=['target_compile_options('+t+' PRIVATE -O2 -MD)'for t in sorted(m.FINITE2099_TARGETS)];text='\n'.join(lines)+'\n';change={'substitutions':[{'before':line,'after':line.replace(' PRIVATE ',' PRIVATE -UNDEBUG ',1),'count':1}for line in lines]};out=m.verify_finite_flag_text(text,change);self.assertEqual(out.count('-UNDEBUG'),3)
  for mutate in ('extra-code','wrong-target','missing'):
   bad=copy.deepcopy(change)
   if mutate=='extra-code':bad['substitutions'][0]['after']+=' # weaken'
   elif mutate=='wrong-target':bad['substitutions'][0]['before']=lines[0].replace('Replay','Other')
   else:bad['substitutions'].pop()
   with self.subTest(mutate=mutate),self.assertRaises(ValueError):m.verify_finite_flag_text(text,bad)
 def test_finite_driver_closure_allows_only_actual_three_target_configs(self):
  base=ROOT/'temp/test-work/resume2099-closure';base.mkdir(parents=True,exist_ok=True)
  with tempfile.TemporaryDirectory(dir=base)as tmp:
   root=pathlib.Path(tmp);build=root/'temp/build';build.mkdir(parents=True);target='PlanFinalPanelFrontWrappersReplay';source='uc-library/tests/implementation_intake_shared_next/panel_front_wrappers/Replay.cpp';obj='temp/build/CMakeFiles/'+target+'.dir/driver.o';entry={'file':str(root/source),'directory':str(build),'command':'c++ -c '+str(root/source)+' -o '+str(root/obj)};test={'name':'actual-front','command':[str(build/target)],'properties':[]}
   def put(name,value):
    p=root/name;p.write_text(json.dumps(value));return{'path':name,'sha256':m.sha(p)}
   table=put('compile.json',[entry]);inv=put('inventory.json',{'tests':[test]});record={'source':source,'compile_entries':[entry],'tests':[test],'targets':[target]};closure=put('closure.json',{'compile_commands':table,'inventory':inv,'records':[record]});review={'expected_suites':2099,'build':'temp/build','test_artifact_changes':[{'path':obj}],'test_target_closure':closure}
   allowed,consumers=m.exact_test_artifacts(root,review,{'actual-front':test});self.assertIn('temp/build/CMakeFiles/'+target+'.dir/flags.make',allowed);self.assertEqual(consumers[obj],{'actual-front'})
   record['source']=source.replace('panel_front_wrappers','unrelated_driver');review['test_target_closure']=put('badclosure.json',{'compile_commands':table,'inventory':inv,'records':[record]})
   with self.assertRaisesRegex(ValueError,'Non-test source'):m.exact_test_artifacts(root,review,{'actual-front':test})

if __name__=='__main__':unittest.main()
