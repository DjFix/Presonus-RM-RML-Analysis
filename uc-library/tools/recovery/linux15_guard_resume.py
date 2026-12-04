#!/usr/bin/env python3
"""Finite reviewed guard-only Linux15 CTest union; never invent a full pass run."""
import argparse
from collections import Counter
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import subprocess
import sys


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def path(root, name):
    p = (root / name).resolve()
    require(p.is_relative_to(root), 'Path escapes repository: ' + str(name))
    return p


def load(root, ref):
    p = path(root, ref['path'])
    require(sha(p) == ref['sha256'], 'Stale receipt: ' + str(p))
    return json.loads(p.read_text())


def file_ref(root, p):
    return {'path': str(p.resolve().relative_to(root)), 'sha256': sha(p)}


def inventory(document):
    rows = document['tests']
    result = {t['name']: {k: v for k, v in t.items() if k != 'backtrace'} for t in rows}
    require(len(result) == len(rows), 'Duplicate registered name')
    return result


def results(text, names):
    records = {}
    pattern = r'^\s*(\d+)/(\d+)\s+Test\s+#(\d+):\s+(\S+)\s+\.{2,}[ \t]*(Passed|\*\*\*\S+)'
    for match in re.finditer(pattern, text, re.MULTILINE):
        _, total, number, name, status = match.groups()
        require(name in names and name not in records, 'Unknown/duplicate result: ' + name)
        require(int(total) == len(names), 'Result total mismatch')
        records[name] = {'number': int(number), 'passed': status == 'Passed', 'status': status}
    require(set(records) == set(names), 'Missing actual test result')
    require(all(r['status'] in ('Passed', '***Failed') for r in records.values()), 'Skipped/timeout/not-run result')
    failed = {n for n, r in records.items() if not r['passed']}
    summary = re.findall(r'^(\d+)% tests passed(?:, (\d+) tests failed)? out of (\d+)\s*$', text, re.MULTILINE)
    require(len(summary) == 1 and int(summary[0][2]) == len(names), 'Terminal summary mismatch')
    percent,count,_=summary[0]
    require((bool(count) and int(count)==len(failed)) or (not count and percent=='100' and not failed), 'Terminal failed count missing/mismatch')
    require(failed or percent=='100','Non-100 success summary')
    require(0<=int(percent)<=100 and (not failed or (int(percent)<100 and abs(int(percent)-100*(len(names)-len(failed))/len(names))<1)), 'Contradictory CTest percentage')
    listed = set(re.findall(r'^\s*\d+\s+-\s+(\S+)\s+\(Failed\)(?:[ \t]+[^\r\n]*)?\s*$', text, re.MULTILINE))
    require(listed == failed, 'Terminal failure list mismatch')
    return records



def exact_test_artifacts(root, review, old):
    """Derive exact test objects/targets from actual compile rows and registered argv."""
    if not review.get('test_artifact_changes'):
        return {}, {}
    closure = load(root, review['test_target_closure'])
    table = load(root, closure['compile_commands'])
    captured = inventory(load(root, closure['inventory']))
    build = path(root, review['build'])
    allowed, consumers = {}, {}
    for record in closure['records']:
        source = path(root, record['source'])
        require(source.is_relative_to(root/'uc-library/tests/recovery') or source == root/'uc-library/candidates/rolling200_02_rack_panel/replay.cpp' or (review['expected_suites']==2099 and str(source.relative_to(root)) in FINITE2099_DRIVERS), 'Non-test source in artifact closure')
        original_rows = [row for row in table if path(root,row['file']) == source]
        def row_identity(row):
            return json.dumps({k:row.get(k) for k in ('directory','command','arguments','file')},sort_keys=True)
        require(original_rows and Counter(map(row_identity, original_rows)) == Counter(map(row_identity, record['compile_entries'])), 'Incomplete original source compile-row closure')
        names = {t['name'] for t in record['tests']}
        require(names and names <= set(old), 'Unknown test artifact consumer')
        for test in record['tests']:
            name = test['name']
            require({k:v for k,v in test.items() if k != 'backtrace'} == old[name] == captured[name], 'Closure test argv does not match original inventory')
        targets = set()
        for entry in record['compile_entries']:
            require(path(root,entry['file']) == source, 'Closure compile source mismatch')
            require(any(all(row.get(k)==entry.get(k) for k in ('directory','command','file')) for row in table), 'Closure compile row absent from original table')
            tokens = shlex.split(entry['command'])
            require(tokens.count('-o') == 1, 'No unique object output')
            obj = path(path(root,entry['directory']),tokens[tokens.index('-o')+1])
            require(obj.is_relative_to(build), 'Test object outside build')
            match = re.search(r'/CMakeFiles/([^/]+)\.dir/', str(obj))
            require(match, 'Unrecognized actual CMake test target')
            targets.add(match[1])
            objname = str(obj.relative_to(root)); allowed[objname] = record['source']; consumers[objname] = names
            link = Path(str(obj).split('.dir/',1)[0]+'.dir/link.txt')
            allowed[str(link.relative_to(root))] = record['source']; consumers[str(link.relative_to(root))] = names
        require(targets == set(record['targets']), 'Compiled target closure mismatch')
        for target in targets:
            exes = {str(path(root,token).relative_to(root)) for test in record['tests'] for token in test['command'] if token.startswith('/') and Path(token).name == target and path(root,token).is_relative_to(build)}
            require(len(exes)==1, 'No unique actual registered target executable')
            exe = next(iter(exes)); direct = {n for n,t in old.items() if str(root/exe) in t['command']}
            require(direct <= names, 'Missing registered test target consumer')
            for name in (exe,exe+'.map'):
                allowed[name] = record['source']; consumers[name] = names
            if review.get('expected_suites')==2099 and record['source'] in FINITE2099_DRIVERS:
                target_dir=build/'CMakeFiles'/(target+'.dir')
                require(target_dir.name.removesuffix('.dir') in FINITE2099_TARGETS,'Unexpected finite flag target')
                for leaf in ('flags.make','link.txt'):
                    config=str((target_dir/leaf).relative_to(root));allowed[config]=record['source'];consumers[config]=names
    return allowed, consumers


def verify_review(root, review, require_retry=False):
    """Re-read all pinned raw receipts and current files on every consumer call."""
    require(review['version'] == 1 and review.get('approved_by'), 'Explicit Root review required')
    if 'tail_continuation' in review:
        require(require_retry,'Tail verification must retain actual passed test receipts')
        verify_tail_continuation(root,review)
    if review.get('expected_suites') == 2107:
        expected_run_suites(review)
    old = inventory(load(root, review['original_inventory']))
    new = inventory(load(root, review['current_inventory']))
    require(len(old) == len(new) == review['expected_suites'] and list(old) == list(new), 'Inventory coverage/order changed')
    commands = load(root, review['original_commands'])
    labels = {c['label']: c for c in commands}
    require(len(labels) == len(commands), 'Duplicate original command label')
    require({'configure', 'capture', 'build', 'inventory', 'archive-bindings', 'tests'} <= set(labels), 'Original phases missing')
    require(all(c['returncode'] == 0 for c in commands if c['label'] != 'tests') and labels['tests']['returncode'] != 0, 'Original genuine failed full run required')
    configuration = load(root, review['configuration_commands'])
    require(configuration and all(c['returncode']==0 for c in configuration) and {'configure','inventory'} <= {c['label'] for c in configuration}, 'Reviewed actual reconfiguration/inventory receipts required')
    if review['expected_suites']==2107:
        require(len(configuration)==2 and {c['label'] for c in configuration}=={'configure','inventory'},'2107 reconfiguration cannot include build/test execution')
        configured={c['label']:c for c in configuration}
        require(configured['configure']['argv']==labels['configure']['argv'] and configured['inventory']['argv']==labels['inventory']['argv'],'2107 actual configuration argv changed')
    build = path(root, review['build'])
    lib = root / 'uc-library'
    jobs = str(labels['build']['argv'][-1])
    require('--build' in labels['build']['argv'] and path(root, labels['build']['argv'][labels['build']['argv'].index('--build')+1]) == build, 'Original build path mismatch')
    require(labels['tests']['argv'] == [str(lib/'.venv/bin/ctest'), '--test-dir', str(build), '--output-on-failure', '--parallel', jobs], 'Not original full CTest argv')
    for label in ('configure','build'):
        ref = review['original_logs'][label]
        require(path(root,ref['path']) == path(root,review['original_commands']['path']).parent/(label+'.log') and sha(path(root,ref['path'])) == ref['sha256'], 'Original raw phase log changed')
    original_log = path(root, review['original_tests']['path'])
    require(sha(original_log) == review['original_tests']['sha256'], 'Original raw log changed')
    actual = results(original_log.read_text(), old)
    require({r['number'] for r in actual.values()} == set(range(1, len(old)+1)), 'Original test numbers incomplete')
    require(all(actual[n]['number'] == i for i, n in enumerate(old, 1)), 'Original test number/name mismatch')
    failed = {n for n, r in actual.items() if not r['passed']}
    require(failed == set(review['failures']) and failed, 'Unlisted failure or inaccurate reviewed failure set')
    if review['expected_suites'] == 2107:
        detailed = review['original_last_test_log']
        require(path(root,detailed['path']) == path(root,review['original_commands']['path']).parent/'LastTest-preserved.log' and sha(path(root,detailed['path'])) == detailed['sha256'],'Original2107 detailed log missing/stale')
        detailed_results(path(root,detailed['path']),set(old),old,actual)
    require(set(review['failure_reviews']) == failed and all(review['failure_reviews'].values()), 'Exact failure reviews required')
    affected = set(failed)
    changes = {c['name']: c for c in review['argv_changes']}
    require(len(changes) == len(review['argv_changes']), 'Duplicate argv transition')
    for name in old:
        if name in changes:
            change = changes[name]
            require(change['before'] == old[name]['command'] and change['after'] == new[name]['command'], 'Reviewed argv mismatch')
            require({k:v for k,v in old[name].items() if k != 'command'} == {k:v for k,v in new[name].items() if k != 'command'}, 'Test properties changed')
            require(change.get('reason') and change.get('guard_review'), 'Missing argv semantic review')
            before, after = change['before'], change['after']
            if review['expected_suites']==2107 and name in FINITE2107_ARGV_SUFFIXES and after==before+FINITE2107_ARGV_SUFFIXES[name]:
                affected.add(name)
                continue
            require(len(before) == len(after), 'Argv structure changed')
            changed_indices = [i for i in range(len(before)) if before[i] != after[i]]
            require(changed_indices, 'Empty argv transition')
            for i in changed_indices:
                require(i > 0 and before[i-1] == after[i-1] and before[i-1] in ('--link-maps', '--archive-bindings', '--archive-bindings-sha256', '--source-transition', '--source-transition-sha256', '--canonical-transition', '--canonical-transition-sha', '--current-source-transition', '--current-source-transition-sha256', '--read-transition', '--read-transition-sha256'), 'Non-guard argv change')
            affected.add(name)
        else:
            require(old[name] == new[name], 'Changed passed/unreviewed test: ' + name)
    frozen = load(root, review['original_source_snapshot'])
    baseline = load(root, review['original_inputs'])
    require(baseline['test_suites'] == len(old), 'Baseline suite mismatch')
    effective = dict(frozen)
    changed_paths = set()
    for change in review['source_changes']:
        name = change['path']
        require(name not in changed_paths and change.get('reason') and change.get('guard_review'), 'Duplicate/unreviewed source transition')
        changed_paths.add(name)
        require(not name.startswith(('src/', 'include/')), 'Production source/body changes forbidden')
        predecessor = frozen.get(name)
        if name == 'candidates/rolling200_02_rack_panel/replay.cpp':
            predecessor = baseline['files'].get(name)
            require(predecessor is not None, 'Exact rack fixture missing original captured input')
        require(predecessor == change['previous_sha256'], 'Transition does not bind frozen source')
        require(sha(path(lib, name)) == change['current_sha256'], 'Stale current transition')
        if change['previous_sha256'] is not None:
            previous = path(root, change['archive'])
            require(sha(previous) == change['previous_sha256'], 'Historical source archive stale')
        if change['kind'] == 'guard':
            require(change['previous_sha256'] is not None, 'Guard addition forbidden')
            text = previous.read_text()
            for sub in change['substitutions']:
                before, after = sub['before'], sub['after']
                require(before != after and '\n' not in before+after and 0 < len(before) <= 512 and 0 < len(after) <= 512, 'Invalid guard substitution')
                require(sub['kind'] in ('sha256', 'path'), 'Only guard SHA/path values may change')
                if sub['kind'] == 'sha256':
                    require(re.fullmatch('[0-9a-f]{64}', before) and re.fullmatch('[0-9a-f]{64}', after), 'Invalid SHA guard')
                else:
                    require('/' in before and '/' in after and not any(x in before+after for x in ('\n', ';', '(', ')')), 'Invalid guard path')
                require(text.count(before) == sub['count'] and sub['count'] > 0, 'Guard substitution count mismatch')
                text = text.replace(before, after)
            require(text.encode() == path(lib, name).read_bytes(), 'Guard transition changes code/body')
        elif change['kind'] == 'test-flags':
            require(review['expected_suites']==2099 and name==FINITE2099_FLAG_FILE,'Only exact2099 panel assertion flag file')
            require(set(change['targets'])==FINITE2099_TARGETS and set(change['source_paths'])==FINITE2099_DRIVERS,'Exact finite three driver/target scope required')
            require(change.get('unchanged_assertions_review') and change.get('compile_closure_review') and change.get('native_oracle_review'),'Assertion/native/compile review required')
            for oracle,expected in change['native_oracle_files'].items():require(sha(path(root,oracle))==expected,'Native oracle changed')
            require(verify_finite_flag_text(previous.read_text(),change)==path(lib,name).read_text(),'Flag transition changes more than reviewed assertion options')
        elif change['kind'] == 'test-adapter':
            require((name.startswith('tests/recovery/') or name == 'candidates/rolling200_02_rack_panel/replay.cpp') and Path(name).suffix in ('.py','.cpp','.hpp','.h'), 'Test-only adapter path required')
            require(change['previous_sha256'] is not None and change['consumers'], 'Existing test and affected consumers required')
            require(change.get('unchanged_assertions_review') and change.get('compile_closure_review'), 'Test adapter assertion/compile closure review missing')
            require(change.get('native_oracle_files') and change.get('native_oracle_review'), 'Independent unchanged native oracle bindings/review required')
            for oracle, expected in change['native_oracle_files'].items():
                require(oracle not in changed_paths and sha(path(root, oracle)) == expected, 'Native oracle changed')
        else:
            require(change['kind'] == 'operator' and (name in ('tools/recovery/linux15_guard_resume.py', 'tools/recovery/test_linux15_guard_resume.py', 'tools/seal_integration.py', 'tools/recovery/existing_compatibility/refresh_existing.py', 'tools/recovery/capture_current_linkmap_contract.py', 'tools/recovery/local_symbol_evidence/prepare_upgrade_task.py') or (review['expected_suites']==2107 and (name=='tools/recovery/assemble_next24.py' or name in FINITE2107_GUARD_OPERATORS))), 'Unapproved operator scope')
            if review['expected_suites']==2107 and name in FINITE2107_GUARD_OPERATORS:
                finite2107_guard_operator(root,change)
            if name == 'tools/recovery/capture_current_linkmap_contract.py':
                require(change['current_sha256']=='66483f19c7d3aa253fbef00586263e772151ff78a65f2c283e30d1f8ff8de2b0', 'Unreviewed capture-tool revision')
        require(isinstance(change['consumers'], list) and change.get('consumer_closure_review'), 'Missing complete changed-input consumer closure')
        affected.update(change['consumers'])
        if name != 'candidates/rolling200_02_rack_panel/replay.cpp':
            effective[name] = change['current_sha256']
    for change in review['source_changes']:
        if change['kind'] == 'test-adapter':
            require(all(str(path(root,n).relative_to(lib)) not in changed_paths for n in change['native_oracle_files'] if path(root,n).is_relative_to(lib)), 'Oracle included in source transitions')
    for change in review['external_guard_changes']:
        load(root, change['before']); load(root, change['after'])
        require(change.get('guard_review') and change.get('consumer_closure_review'), 'External guard review/consumer closure missing')
        affected.update(change['consumers'])
    require(affected <= set(new) and affected == set(review['rerun_names']), 'Incomplete/extra affected whitelist')
    if review['expected_suites'] == 2107:
        finite2107_runtime_shared_inputs(root,review,affected)
    sys.path.insert(0, str(lib/'tools/recovery'))
    import integration_preflight
    integration_preflight.verify_snapshot(lib, effective)
    # Preserve every captured input, permitting only the exact reviewed source deltas.
    current_files = dict(baseline['files'])
    for name in changed_paths:
        require(name in effective or name == 'candidates/rolling200_02_rack_panel/replay.cpp', 'Invalid source delta')
        current_files[name] = next(c['current_sha256'] for c in review['source_changes'] if c['path']==name)
    for name, expected in current_files.items():
        require(sha(path(lib, name)) == expected, 'Stale source/input: ' + name)
    artifacts = load(root, review['original_artifacts'])
    require(artifacts.get('files') and artifacts.get('compile_files') and artifacts.get('coverage_review'), 'Frozen artifact and compile/link manifest required')
    if review['expected_suites'] == 2107:
        finite2107_artifact_closure(root,review,artifacts)
    for test in new.values():
        argv = test['command']
        for i, token in enumerate(argv[:-1]):
            if token == '--exe':
                require(str(path(root, argv[i+1]).relative_to(root)) in artifacts['files'], 'Executable missing frozen artifact closure')
    exact_artifacts, exact_consumers = exact_test_artifacts(root,review,old)
    artifact_changes = {c['path']: c for c in review.get('test_artifact_changes', [])}
    require(len(artifact_changes) == len(review.get('test_artifact_changes', [])), 'Duplicate test artifact delta')
    adapter_paths = {c['path'] for c in review['source_changes'] if c['kind'] in ('test-adapter','test-flags')}
    for change in review['source_changes']:
        if change['kind']=='test-flags':adapter_paths.update(n.removeprefix('uc-library/') for n in change['source_paths'])
    for name, change in artifact_changes.items():
        require(change.get('compile_closure_review') and change.get('consumers') and change.get('source_paths') and set(change['source_paths']) <= adapter_paths, 'Missing exact test artifact/source closure')
        require(set(change['consumers']) <= affected, 'Test artifact consumer outside retry whitelist')
        require(not name.endswith(('.a','.so')) and path(root,name).is_relative_to(build), 'Production/archive artifact change forbidden')
        require(name in exact_artifacts or name == str((build/'compile_commands.json').relative_to(root)), 'Artifact absent from exact inventory/compile-derived test closure')
        if name in exact_artifacts:
            require(exact_artifacts[name].removeprefix('uc-library/') in change['source_paths'] and exact_consumers[name] <= set(change['consumers']), 'Unlisted actual test target source/consumer')
        if name.endswith('/compile_commands.json'):
            before = load(root,change['previous_manifest'])
            after = json.loads(path(root,name).read_text())
            def production_rows(rows):
                return [r for r in rows if not path(root,r['file']).is_relative_to(lib/'tests') and path(root,r['file']) != lib/'candidates/rolling200_02_rack_panel/replay.cpp']
            require(production_rows(before)==production_rows(after), 'Production compile closure changed')
        require(sha(path(root,name))==change['current_sha256'], 'Stale current test artifact')
    for group in ('files', 'compile_files'):
        for name, expected in artifacts[group].items():
            if name in artifact_changes:
                require(expected == artifact_changes[name]['previous_sha256'], 'Test artifact predecessor mismatch')
            else:
                require(sha(path(root, name)) == expected, 'Compiled artifact/configuration changed: ' + name)
    require(set(artifact_changes) <= set(artifacts['files']) | set(artifacts['compile_files']), 'Unbound test artifact change')
    full_affected=set(affected); partial_passes=set()
    if 'partial_retry' in review:
        affected,partial_passes=verify_partial_retry(root,review,{'files':current_files,'affected_names':sorted(full_affected),'original_labels':labels})
    selected = [{'name': n, 'run': 'retry' if n in affected else ('partial_retry' if n in partial_passes else 'original'), 'command': new[n]['command']} for n in new]
    if require_retry:
        retry = load(root, review['retry_commands'])
        require(len(retry) == 1 and retry[0]['label'] == 'tests' and retry[0]['returncode'] == 0, 'Actual retry command/pass missing')
        expected = [str(lib/'.venv/bin/ctest'), '--test-dir', str(build), '--output-on-failure', '--parallel', jobs, '--no-tests=error', '-R', '^('+'|'.join(re.escape(n) for n in sorted(affected))+')$']
        require(retry[0]['argv'] == expected, 'Retry command is not exact reviewed whitelist')
        retrylog = path(root, review['retry_tests']['path'])
        require(sha(retrylog) == review['retry_tests']['sha256'], 'Retry raw log changed')
        if 'partial_retry' in review:
            detailed=retry[0]['last_test_log']
            require(path(root,detailed['path']).parent==retrylog.parent and sha(path(root,detailed['path']))==detailed['sha256'],'Final detailed LastTest log missing/stale')
            detailed_scope(path(root,detailed['path']),affected,new)
        rerun = results(retrylog.read_text(), affected)
        require(all(r['passed'] for r in rerun.values()), 'Retry failure')
        if review['expected_suites'] == 2107:
            detailed = retry[0]['last_test_log']
            require(path(root,detailed['path']).parent == retrylog.parent and sha(path(root,detailed['path'])) == detailed['sha256'],'Retry2107 detailed log missing/stale')
            detailed_results(path(root,detailed['path']),affected,new,rerun)
        require(all(rerun[n]['number'] == list(new).index(n)+1 for n in affected), 'Retry number/name mismatch')
    return {'passed': True, 'test_suites': len(new), 'failure_names': sorted(failed), 'rerun_names': sorted(affected), 'affected_names': sorted(full_affected), 'selection': selected, 'files': current_files, 'effective_snapshot': effective, 'original_labels': labels, 'build': str(build), 'current_inventory': review['current_inventory']}




def detailed_scope(log, names, registered):
    rows=re.findall(r'^(\d+)/(\d+) Testing: (\S+)\s*$',log.read_text(),re.MULTILINE)
    require(len(rows)==len(names) and {n for _,_,n in rows}==set(names),'Detailed LastTest scope mismatch')
    require(all(int(total)==len(registered) and int(number)==list(registered).index(name)+1 for number,total,name in rows),'Detailed LastTest number/name mismatch')


FINITE2107_OPERATOR_APPROVALS = [{'path': 'evidence/recovery/2026-12-04/next24-failed-replays-source/root-page-application/APPLIED.json', 'sha256': 'b9badb21099b6920cda6e44451db7e7792ad00d4207b28ed538ed5624c63eed7'}, {'path': 'evidence/recovery/2026-12-04/next24-system-provider-successors/root-application/APPLIED.json', 'sha256': 'fa9db3e883c64dc78d20bae93ba6745384e2a66b8232dca647602c55193e9735'}, {'path': 'evidence/recovery/2026-12-04/next24-failed-replays-source/root-cmake-application/APPLIED.json', 'sha256': '32b5cf33cacc3dc655f2c4f9a45b9b92eb07d07b5db92bb9598561f6651ae3fd'}, {'path': 'evidence/recovery/2026-12-04/next24-gambit-provider-successor/APPLIED.json', 'sha256': '6a72dd48fccaf99b094d8d802b0a750ae752a1e146d80d1292d59b05e2ea0722'}]

def finite2107_guard_operator(root, change):
    """Only exact Root-approved guard-tool bytes/consumers; never arbitrary test bodies."""
    name=change['path'];require(name in FINITE2107_GUARD_OPERATORS,'Unlisted2107 guard operator')
    exact=FINITE2107_GUARD_OPERATORS[name]
    require(all(change[key]==exact[key] for key in ('previous_sha256','current_sha256')),'Wrong2107 guard operator predecessor/successor')
    require(set(change['consumers'])==set(exact['consumers']),'Incomplete2107 guard operator consumer closure')
    require(change.get('unchanged_assertions_review') and change.get('native_oracle_review') and (change.get('native_oracle_files') or name.endswith('.cmake')),'Guard operator assertion/native preservation review missing')
    for native,digest in change['native_oracle_files'].items():require(sha(path(root,native))==digest,'Guard operator native/fixture input changed')
    require(change['operator_approval'] in FINITE2107_OPERATOR_APPROVALS,'Guard operator needs exact actual Root approval')
    approval=load(root,change['operator_approval'])
    require(approval.get('reviewer','').lower().lstrip('/')=='root','Guard operator needs actual Root approval')
    rows=[]
    for row in approval.get('changes',approval.get('patches',[])):
        candidate=row.get('path',row.get('destination','')).removeprefix('uc-library/')
        if candidate==name:
            previous=row.get('predecessor_sha256') if 'predecessor_sha256' in row else (row['predecessor']['sha256'] if row['predecessor'] else None)
            current=row.get('successor_sha256') if 'successor_sha256' in row else row['proposal']['sha256']
            rows.append((previous,current))
    require(rows==[(exact['previous_sha256'],exact['current_sha256'])],'Root guard operator approval differs')
    return True


def finite2107_runtime_shared_inputs(root, review, affected):
    """Original launch policy bounds actual shared inputs, including transient updater body."""
    policy=load(root,review['original_runtime_policy']);launch=load(root,review['original_launch_argv'])
    require(launch.count('--local-symbol-policy')==1 and path(root,launch[launch.index('--local-symbol-policy')+1])==path(root,review['original_runtime_policy']['path']),'Original2107 runtime policy not launch-bound')
    original={name:digest for name,digest in policy['bindings'].items() if '.so' in Path(name).name}
    require(original,'Original2107 runtime shared policy empty')
    for name,digest in original.items():
        actual=Path(name);actual=actual if actual.is_absolute() else root/actual
        require(actual.is_file() and sha(actual)==digest,'Original2107 runtime shared input changed: '+name)
    observed=load(root,review['runtime_shared_inputs'])
    require(observed['version']==1 and observed['kind']=='scoped_runtime_shared_inputs' and observed['baseline_policy']==review['original_runtime_policy'] and observed['launch_argv']==review['original_launch_argv'],'Scoped runtime original policy/launch mismatch')
    require(not observed['unmatched_policy_paths'] and observed['runtime_shared_inputs'],'Unmatched/empty runtime policy paths')
    consumers=set(observed['consumers']);require(consumers and consumers<=affected,'Runtime shared consumers missing retry closure')
    seen=set();union=set()
    for row in observed['runtime_shared_inputs']:
        name=row['path'];actual=Path(name);actual=actual if actual.is_absolute() else root/actual
        require(name not in seen and row['consumers'] and set(row['consumers'])<=consumers,'Duplicate/unreviewed runtime shared input consumer')
        seen.add(name);union.update(row['consumers'])
        require(row['baseline_policy']==review['original_runtime_policy'] and row['baseline_matches_current'] is True and row['baseline_field_paths'],'Runtime shared baseline provenance absent')
        for fields in row['baseline_field_paths']:
            require(len(fields)==2 and fields[0] in ('bindings','reuse_bindings'),'Unreviewed runtime baseline field')
            value=policy
            for field in fields:value=value[field]
            recorded=Path(fields[1]);recorded=recorded if recorded.is_absolute() else root/recorded
            require(value==row['sha256'] and recorded.resolve()==actual.resolve(),'Runtime shared baseline path/hash mismatch')
        require(actual.is_file() and sha(actual)==row['sha256'],'Scoped runtime shared input stale: '+name)
    require(union==consumers,'Incomplete runtime shared consumer closure')
    return {'launch_bound_shared_inputs':len(original),'scoped_resolved_shared_inputs':len(seen),'scoped_rerun_consumers':sorted(consumers),'full2107_runtime_census_claimed':False}


def finite2107_artifact_closure(root, review, artifacts):
    """Derive unchanged compiled closure from frozen table/providers; no arbitrary manifest subset."""
    provenance=load(root,artifacts['filesystem_provenance'])
    require(provenance['Root_approval']==review['artifact_persistence_approval'],'Artifact persistence approval mismatch')
    approval=load(root,review['artifact_persistence_approval'])
    require(approval['reviewer']=='root' and 'filesystem' in approval['artifact_provenance'] and approval['required_checks'],'Root filesystem persistence scope absent')
    phase=next(row for row in load(root,review['original_commands']) if row['label']=='tests')
    start_ns=int(datetime.datetime.fromisoformat(phase['start_utc']).timestamp()*1e9)
    require(provenance['original_tests_start_ns']==start_ns and set(provenance['files'])==set(artifacts['files']),'Artifact persistence scope/start mismatch')
    known={}
    def recorded(value):
        if isinstance(value,dict):
            name=value.get('path');digest=value.get('sha256',value.get('actual_sha256'))
            if isinstance(name,str) and isinstance(digest,str):
                candidate=Path(name);candidate=candidate if candidate.is_absolute() else root/candidate
                if candidate.is_relative_to(root):known[str(candidate.relative_to(root))]=digest
            for child in value.values():recorded(child)
        elif isinstance(value,list):
            for child in value:recorded(child)
    for reference in provenance['known_original_receipts']:recorded(load(root,reference))
    for name,digest in artifacts['files'].items():
        row=provenance['files'][name];require(row['sha256']==digest,'Artifact provenance digest mismatch')
        if row['mode']=='independently_recorded_preconfiguration_digest':
            require(known.get(name)==digest,'Missing independent artifact digest receipt')
        else:
            require(row['mode']=='filesystem_persistence_not_execution_recorded_digest','Unknown artifact provenance mode')
            state=path(root,name).stat();actual=dict(dev=state.st_dev,ino=state.st_ino,size=state.st_size,mtime_ns=state.st_mtime_ns,ctime_ns=state.st_ctime_ns)
            require(row['stat']==actual and actual['ctime_ns']<=start_ns,'Artifact inode/ctime changed after original tests: '+name)
    preconfiguration=load(root,artifacts['preconfiguration_provenance'])
    build=path(root,review['build'])
    table_path=str((build/'compile_commands.json').relative_to(root))
    require(preconfiguration['compile_table']=={'path':table_path,'sha256':artifacts['compile_files'].get(table_path)},'Preconfiguration compile table provenance differs')
    require(table_path in artifacts['compile_files'],'Original2107 compile table missing artifact closure')
    require(sha(path(root,table_path))==artifacts['compile_files'][table_path],'Original2107 compile table changed')
    table=json.loads(path(root,table_path).read_text());require(table,'Original2107 compile table empty')
    objects=set()
    for row in table:
        tokens=row.get('arguments') or shlex.split(row['command'])
        require(tokens.count('-o')==1,'Original2107 compile output missing/ambiguous')
        obj=path(path(root,row['directory']),tokens[tokens.index('-o')+1])
        require(obj.is_relative_to(build),'Original2107 object outside build')
        objects.add(str(obj.relative_to(root)))
    require(objects <= set(artifacts['files']),'Original2107 compiled object closure incomplete')
    roles={str((build/name).relative_to(root)) for name in ('libpresonus_cs18_components.a','libpresonus_rm_components.a','libpresonus_uc.a')}
    require(roles <= set(artifacts['files']),'Original2107 role/archive closure incomplete')
    providers=load(root,review['original_archive_bindings'])
    require(providers['passed'] is True and not providers['errors'] and providers['files'],'Original2107 archive/provider baseline invalid')
    for record in providers['files']:
        name=str(path(root,record['path']).relative_to(root))
        require(artifacts['files'].get(name)==record['actual_sha256'],'Original2107 archive/provider omitted or changed')
    return {'compiled_objects':len(objects),'required_role_archives':sorted(roles),'provider_files':len(providers['files'])}


def detailed_results(log, names, registered, statuses):
    """Finite2107 raw LastTest blocks: exact names/numbers/argv/result, no aggregate inference."""
    detailed_scope(log,names,registered)
    blocks = [block for block in re.split(r'(?m)(?=^\d+/\d+ Testing: )',log.read_text()) if re.match(r'^\d+/\d+ Testing: ',block)]
    require(len(blocks)==len(names),'Detailed per-test block coverage mismatch')
    for block in blocks:
        name=re.match(r'^\d+/\d+ Testing: (\S+)\s*$',block.splitlines()[0]).group(1)
        commands=re.findall(r'^Command: (.*?)(?=^Directory: |^Test (?:Passed|Failed)[.]$)',block,re.MULTILINE|re.DOTALL)
        require(len(commands)==1 and shlex.split(commands[0].rstrip('\r\n'))==registered[name]['command'],'Detailed per-test command mismatch')
        footer=block.rsplit('<end of output>',1)[-1]
        markers=re.findall(r'^Test (Passed[.]|Failed[.]|Pass Reason:|Fail Reason:)$',footer,re.MULTILINE)
        require(len(markers)==1 and markers[0].startswith('Pass') == statuses[name]['passed'],'Detailed per-test status mismatch')
    return True


def verify_partial_retry(root, review, current):
    """One finite continuation after an actual partially failed scoped retry."""
    partial = review['partial_retry']
    prior = load(root, partial['approved_review'])
    require(prior.get('approved_by') and 'partial_retry' not in prior and 'retry_commands' not in prior, 'Only one continuation after an approved first retry')
    preflight = load(root, partial['preflight'])
    if review['expected_suites']==2107:
        finite2107_partial_identity(partial)
        frozen=load(root,prior['original_source_snapshot'])
        for row in prior['source_changes']:
            if row['path']!='candidates/rolling200_02_rack_panel/replay.cpp':frozen[row['path']]=row['current_sha256']
        require(preflight.get('passed') is True and preflight['frozen_sources']==frozen and len(prior['rerun_names'])==32,'Exact2107 actual first32 configuration/preflight mismatch')
    else:
        require(preflight.get('passed') is True and preflight['approved_review_sha256'] == partial['approved_review']['sha256'] and preflight['suites'] == review['expected_suites'] and preflight['reruns'] == len(prior['rerun_names']), 'Prior successful actual preflight mismatch')
    for key in ('expected_suites','build','original_inventory','original_commands','original_tests','original_source_snapshot','original_inputs','original_artifacts'):
        require(prior[key] == review[key], 'Continuation changed original provenance: '+key)
    require(prior.get('test_artifact_changes',[]) == review.get('test_artifact_changes',[]), 'Partial continuation cannot change compiled artifacts')
    commands = load(root, partial['commands'])
    labels = {c['label']:c for c in commands}
    require(len(labels)==len(commands) and set(labels)=={'inventory','archive-bindings','tests'} and labels['tests']['returncode'] != 0 and all(c['returncode']==0 for c in commands if c['label']!='tests'), 'Actual failed first retry phases required')
    build=path(root,review['build']);jobs=current['original_labels']['build']['argv'][-1]
    command=lambda names:[str(root/'uc-library/.venv/bin/ctest'),'--test-dir',str(build),'--output-on-failure','--parallel',jobs,'--no-tests=error','-R','^('+'|'.join(re.escape(n) for n in sorted(names))+')$']
    require(labels['tests']['argv']==command(prior['rerun_names']), 'Prior scoped retry argv mismatch')
    log=path(root,partial['tests']['path']);require(sha(log)==partial['tests']['sha256'],'Prior scoped raw log changed')
    detailed=partial['last_test_log']
    require(path(root,detailed['path']).parent==path(root,partial['commands']['path']).parent and sha(path(root,detailed['path']))==detailed['sha256'],'Prior scoped detailed LastTest log missing/stale')
    actual=results(log.read_text(),prior['rerun_names'])
    old=inventory(load(root,prior['current_inventory']));new=inventory(load(root,review['current_inventory']))
    require(all(actual[n]['number']==list(old).index(n)+1 for n in actual),'Prior scoped number/name mismatch')
    detailed_scope(path(root,detailed['path']),prior['rerun_names'],old)
    if review['expected_suites']==2107:detailed_results(path(root,detailed['path']),set(prior['rerun_names']),old,actual)
    failed={n for n,r in actual.items() if not r['passed']}
    require(failed and failed==set(partial['failures']),'Unlisted partial failure')
    if review['expected_suites']==2107:
        require(failed==FINITE2107_PARTIAL_FAILURES and len(actual)==32 and sum(row['passed'] for row in actual.values())==30,'Only actual32/30passed/2Gambitfailed continuation allowed')
    if review['expected_suites']==2078:
        require(len(prior['rerun_names'])==52 and len(failed)==3,'This continuation is only the actual52/49pass/3fail run')
    prior_files=dict(load(root,prior['original_inputs'])['files'])
    for row in prior['source_changes']:prior_files[row['path']]=row['current_sha256']
    if review['expected_suites']==2107:
        require(FINITE2107_GAMBIT_PATHS<=set(row['path'] for row in partial['source_changes']),'Both exact Gambit guard changes are required before retry')
        for evidence in partial['gambit_guard_evidence'].values():load(root,evidence)
        bindings=load(root,partial['gambit_guard_evidence']['UNCHANGED-BODY-NATIVE-FIXTURES.json'])
        for binding in bindings['bindings']:require(sha(path(root,binding['path']))==binding['sha256'],'Gambit body/native/fixture input changed')
        scoped=dict(review,runtime_shared_inputs=partial['gambit_guard_evidence']['RUNTIME-SHARED-INPUTS.json'])
        finite2107_runtime_shared_inputs(root,scoped,FINITE2107_PARTIAL_FAILURES)
    transitions={r['path']:r for r in partial['source_changes']}
    require(len(transitions)==len(partial['source_changes']),'Duplicate continuation source delta')
    producer=partial['operator']
    require(sha(path(root,producer['path']))==producer['sha256']==prior_files['tools/recovery/linux15_guard_resume.py'],'Prior scoped operator bytes not preserved')
    launcher=load(root,partial['launcher'])
    if review['expected_suites']==2107:
        argv=load(root,partial['launcher_argv'])
        require(launcher['returncode']==1 and argv[argv.index('--review-sha256')+1]==partial['approved_review']['sha256'] and path(root,argv[argv.index('--review')+1])==path(root,partial['approved_review']['path']),'Exact2107 prior launcher exit/argv mismatch')
    else:
        require(launcher['returncode']!=0 and launcher['argv'][launcher['argv'].index('--review-sha256')+1]==partial['approved_review']['sha256'] and path(root,launcher['argv'][launcher['argv'].index('--review')+1])==path(root,partial['approved_review']['path']),'Prior genuine operator exit/review mismatch')
    changed={n for n in set(prior_files)|set(current['files']) if prior_files.get(n)!=current['files'].get(n)}
    require(changed==set(transitions),'Unlisted continuation source/input delta')
    affected=set(failed)
    for name,row in transitions.items():
        require(row.get('guard_review') and row.get('consumer_closure_review') and row['previous_sha256']==prior_files.get(name) and row['current_sha256']==current['files'].get(name),'Continuation source review/hash mismatch')
        require(row['kind'] in ('guard','operator'),'Only guard/operator changes after partial retry; no test/production body changes')
        before=path(root,row['archive']);require(sha(before)==row['previous_sha256'],'Partial source predecessor archive stale')
        if row['kind']=='guard':
            require(not name.startswith(('src/','include/')),'Production change after partial retry')
            text=before.read_text()
            for sub in row['substitutions']:
                a,b=sub['before'],sub['after']
                require(sub['kind'] in ('sha256','path') and a!=b and '\n' not in a+b and 0<len(a)<=512 and 0<len(b)<=512,'Invalid partial guard substitution')
                if sub['kind']=='sha256':require(re.fullmatch('[0-9a-f]{64}',a) and re.fullmatch('[0-9a-f]{64}',b),'Invalid partial SHA substitution')
                else:require('/' in a and '/' in b and not any(x in a+b for x in (';', '(', ')')),'Invalid partial guard path')
                require(sub['count']>0 and text.count(a)==sub['count'],'Partial guard substitution count')
                text=text.replace(a,b)
            require(text.encode()==path(root/'uc-library',name).read_bytes(),'Partial guard modifies body')
        else:
            require(name in ('tools/recovery/linux15_guard_resume.py','tools/recovery/test_linux15_guard_resume.py','tools/seal_integration.py') or (review['expected_suites']==2107 and (name=='tools/recovery/assemble_next24.py' or name in FINITE2107_GAMBIT_PATHS)),'Partial operator scope expanded')
            if review['expected_suites']==2107 and name in FINITE2107_GAMBIT_PATHS:finite2107_guard_operator(root,row)
        affected.update(row['consumers'])
    for name in old:
        if old[name]!=new[name]:affected.add(name)
    token=lambda ref:(ref['path'],ref['sha256'])
    old_guards={token(r['after']) for r in prior['external_guard_changes']}
    new_guards={token(r['after']) for r in review['external_guard_changes']}
    additions=set();removals=set()
    for row in partial['guard_changes']:
        load(root,row['before']);load(root,row['after'])
        require(row.get('guard_review') and row.get('consumer_closure_review'),'Partial external guard review missing')
        removals.add(token(row['before']));additions.add(token(row['after']));affected.update(row['consumers'])
    require(additions==new_guards-old_guards and removals==old_guards-new_guards,'Unlisted partial external guard transition')
    require(affected==set(partial['final_rerun_names']) and affected<=set(new),'Incomplete/extra final retry whitelist')
    require(set(prior['rerun_names'])|affected==set(current['affected_names']),'Original/partial/final affected coverage mismatch')
    require(all(actual[n]['passed'] and old[n]==new[n] for n in set(prior['rerun_names'])-affected),'Changed/failed prior pass reused')
    return affected, set(prior['rerun_names'])-affected



def verify_tail_continuation(root, review):
    """Reuse the already successful final3; permit only reviewed operator/unit changes."""
    tail=review['tail_continuation']
    finite=review.get('expected_suites')==2107
    if finite: finite2107_tail_identity(tail)
    if finite:
        for ref in FINITE2107_TAIL_REFS.values():load(root,ref)
        historical_union=load(root,tail['test-union.json'])
        require(historical_union['producer']['sha256']==tail['operator']['sha256'] and historical_union['approved_review']==tail['approved_review'] and historical_union['review']==tail['executed_review'],'Historical passed union producer/reviews changed')
    prior=load(root,tail['approved_review'])
    require(prior.get('approved_by') and 'partial_retry' in prior and 'tail_continuation' not in prior,'One tail continuation after approved partial union only')
    executed=load(root,tail['executed_review'])
    require({k:v for k,v in executed.items() if k not in ('retry_commands','retry_tests')}==prior,'Original executed subject review changed')
    require(review['retry_commands']==executed['retry_commands'] and review['retry_tests']==executed['retry_tests'],'Tail changed actual final test receipts')
    preflight=load(root,tail['preflight'])
    require(preflight.get('passed') is True and (finite or preflight['approved_review_sha256']==tail['approved_review']['sha256']),'Prior continuation preflight mismatch')
    archived=load(root,tail['commands'])
    require([c['label'] for c in archived]==(['inventory','archive-bindings','tests','seal','install','local-symbol-role'] if finite else ['inventory','archive-bindings','tests']) and all(c['returncode']==0 for c in (archived[:-1] if finite else archived)) and (not finite or archived[-1]['returncode']!=0),'Actual successful final tests/seal/install prefix required')
    tests=load(root,executed['retry_commands'])
    require(tests==[archived[2] if finite else archived[-1]],'Final actual command differs from preserved prefix')
    current=json.loads(path(root,tail['evidence']).joinpath('commands.json').read_text())
    require(current[:len(archived)]==archived,'Original actual command prefix changed')
    require(sha(path(root,tail['operator']['path']))==tail['operator']['sha256'],'Initial operator06 archive stale')
    old_rows={r['path']:r for r in prior['source_changes']}
    require(old_rows['tools/recovery/linux15_guard_resume.py']['current_sha256']==tail['operator']['sha256'],'Initial test producer relabelled')
    launcher=load(root,tail['launcher'])
    require(launcher['returncode']!=0 and (load(root,tail['launcher_argv']) if finite else launcher['argv'])[(load(root,tail['launcher_argv']) if finite else launcher['argv']).index('--review-sha256')+1]==tail['approved_review']['sha256'],'Initial genuine post-test failure exit mismatch')
    normalized=json.loads(json.dumps({k:v for k,v in review.items() if k not in ('tail_continuation','retry_commands','retry_tests')}))
    changes={r['path']:r for r in tail['source_changes']}
    require(set(changes)=={'tools/recovery/linux15_guard_resume.py','tools/recovery/test_linux15_guard_resume.py'},'Only exact operator/unit successors permitted after passed3')
    for section in ('source_changes',):
        for row in normalized[section]:
            name=row['path']
            if name in changes:
                delta=changes[name]
                require(delta.get('guard_review') and delta.get('consumer_closure_review') and not delta['consumers'],'Tail operator review/exclusion missing')
                require(delta['previous_sha256']==old_rows[name]['current_sha256'] and delta['current_sha256']==row['current_sha256'],'Tail operator transition mismatch')
                require(sha(path(root,delta['archive']))==delta['previous_sha256'] and sha(path(root/'uc-library',name))==delta['current_sha256'],'Tail operator bytes stale')
                row['current_sha256']=old_rows[name]['current_sha256'];row['guard_review']=old_rows[name]['guard_review']
    old_partial={r['path']:r for r in prior['partial_retry']['source_changes']}
    for row in normalized['partial_retry']['source_changes']:
        if row['path'] in changes:
            require(row['current_sha256']==changes[row['path']]['current_sha256'],'Tail partial ledger mismatch')
            row['current_sha256']=old_partial[row['path']]['current_sha256'];row['guard_review']=old_partial[row['path']]['guard_review']
    require(normalized==prior,'Tail changed tests/production/artifacts/guards or subject inputs')
    if finite:
        verify_tail_policy(root,review,tail)
        verify_preserved_install(root,tail)
    return tail


# Exact historical executed producer identity only; never waives current source freshness.
HISTORICAL_RESUME_PRODUCERS = {'d40b5e08cf02d07c1a652e959b24c711e97c75adc732b672d780f77bba212ace': {'path': 'evidence/recovery/2026-12-03/implementation-intake-plan-final/work/next-integrated-selection01/bounded-resume03-proposal/predecessors/resume2099.py', 'sha256': 'd40b5e08cf02d07c1a652e959b24c711e97c75adc732b672d780f77bba212ace'}}
FINITE2099_FLAG_FILE = 'cmake/tests/ImplementationIntakeNext47Panel.cmake'
FINITE2099_DRIVERS = frozenset('uc-library/tests/implementation_intake_shared_next/'+name+'/Replay.cpp' for name in ('panel_front_wrappers','panel_scene_c2','panel_diagnostics'))
FINITE2099_TARGETS = frozenset(('PlanFinalPanelFrontWrappersReplay','PlanFinalPanelSceneC2Replay','PlanFinalPanelDiagnosticsReplay'))

def verify_finite_flag_text(text,change):
    require(len(change['substitutions'])==3,'Exactly three flag statements required')
    edited=set()
    for sub in change['substitutions']:
        before,after=sub['before'],sub['after']
        require(sub['count']==1 and text.count(before)==1 and '\n' not in before+after,'Exact flag statement substitution required')
        matches=[target for target in FINITE2099_TARGETS if before.startswith('target_compile_options('+target+' PRIVATE ')]
        require(len(matches)==1 and matches[0] not in edited,'Wrong/duplicate finite flag target')
        require(after.replace(' -UNDEBUG','',1)==before,'Only explicit -UNDEBUG insertion allowed')
        edited.add(matches[0]);text=text.replace(before,after)
    require(edited==FINITE2099_TARGETS,'Incomplete finite assertion target set')
    return text

FINITE2107_COMMANDS = 'evidence/recovery/2026-12-04/local5-next24-linux02/commands.json'
FINITE2107_REFS = {'original_inventory': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02/inventory.log', 'sha256': 'f463cb9a6cb5f1fd50594b8654feb62bce285303c70138f1152155ae97629ce9'}, 'original_source_snapshot': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02/source-snapshot.json', 'sha256': '746fb4693c72fddd0d5d69e716302a8247d7932cbfbf1ed20a66ac7350a2ea54'}, 'original_inputs': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02/inputs.json', 'sha256': '13abcec14755c2f5f0a263e956612dc8ea298c5c7bbb2454fd1e42f361a36782'}, 'original_archive_bindings': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02/archive-bindings.json', 'sha256': '4532a343d5c0f0023417cfe93e88ca218043ddeed039090d8b5d80bdfd532db4'}, 'original_runtime_policy': {'path': 'evidence/recovery/2026-12-04/next24-resume/compile-contract-repair/UPGRADER-POLICY-SUCCESSOR.json', 'sha256': '2e9b9baa958529bc84df472e14d78661bb6f684461d2a9ed6581b057bfc016a2'}, 'original_launch_argv': {'path': 'evidence/recovery/2026-12-04/local5-next24-launch02/ARGV.json', 'sha256': '86b8a838e9b3046f93037591bdc71e7becca2ddd1a3f79a9df513f079c9fdcbe'}, 'original_commands': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02/commands.json', 'sha256': 'e6f58638627376f2b082794619b3044caf9dfc930d103233b41ea6cd06e72329'}, 'original_tests': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02/tests.log', 'sha256': 'd89ed530e398ab07b33b735a8eb7684ba90fcc7f9f1230ef4b41705479aea8fa'}, 'original_last_test_log': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02/LastTest-preserved.log', 'sha256': '0a77144aeac4627e66d5e05e9f069bbff1af8e1cd8cb94b71ceec2f374aeaa58'}, 'original_mixer_local5_policy': {'path': 'uc-library/tools/recovery/local_symbol_evidence/mixer_local5_policy.json', 'sha256': '6f065d448596375a71487f85c7f13257fd77fd14d2ec619c11c3f1372c80dc82'}}

FINITE2107_GUARD_OPERATORS = {'tests/recovery/cycle20_g03_s12/check.py': {'previous_sha256': '671ee1b4b8fa51c96f77843a765cca9734b78bab2cc46ddc955389bc81d9cf93', 'current_sha256': '3e2072f7e8c2e8d02d4221dfa7097d89fa90be1836cd602bd07a6269d8e723ec', 'consumers': ['cycle20_g03_s12_replay']}, 'tests/recovery/cycle20_g03_s13/check.py': {'previous_sha256': '6dc4091f8858ed17a2d697ca7eb6991df27e7610ec26b9d97159fac99a388bfd', 'current_sha256': '81e80ddeb59e0df5867d6c80f8d20c92522e4d192cd4ffee9abd88aba81e18bd', 'consumers': ['cycle20_g03_s13_replay']}, 'tests/recovery/cycle20_g03_s19/check.py': {'previous_sha256': 'ce2e2653911d4af95513b0a8f6fa19b2ece99729d90a0db53a766e75f6f7fa01', 'current_sha256': 'f16af3fd30309e61be27315b89fe1663fb999b03e6b71b25f85d3d47b961194c', 'consumers': ['cycle20_g03_s19_replay']}, 'tests/recovery/trial10x2_wolverine_d2/check.py': {'previous_sha256': '757b82bbd8544d1db0ecf63eb75c7c40d59cc2761d2277913be4b497eb85bf93', 'current_sha256': 'cbd918e989e798ca8a22f8f0a1be0f300a32ffcd9938bf7af7041f27336181e0', 'consumers': ['trial10x2_wolverine_d2']}, 'tests/recovery/trial10x2_wolverine_d0/check.py': {'previous_sha256': '757b82bbd8544d1db0ecf63eb75c7c40d59cc2761d2277913be4b497eb85bf93', 'current_sha256': 'cbd918e989e798ca8a22f8f0a1be0f300a32ffcd9938bf7af7041f27336181e0', 'consumers': ['trial10x2_wolverine_d0']}, 'tests/recovery/trial10x2_lcd_01/check.py': {'previous_sha256': 'a3ca736532ba26d623437d84317ccdd8467fc6afb70ab2d4838bce6b48b24586', 'current_sha256': '7eb27132818776a6bb501ad8e38027e787a185c9f017b1b0bc0ec754523e738b', 'consumers': ['trial10x2_lcd_01']}, 'tests/recovery/trial10x2_global_c1/check.py': {'previous_sha256': '68242c11e9638f4738b3906779a73160a7e8612b9b2a4244216969b7429b14c4', 'current_sha256': 'df1492164a760cf9274c2fc11bf1830aaaeb2f85007509e329b528d0129df9d9', 'consumers': ['trial10x2_global_c1']}, 'tests/recovery/trial10x2_global_c2/check.py': {'previous_sha256': '68242c11e9638f4738b3906779a73160a7e8612b9b2a4244216969b7429b14c4', 'current_sha256': 'df1492164a760cf9274c2fc11bf1830aaaeb2f85007509e329b528d0129df9d9', 'consumers': ['trial10x2_global_c2']}, 'tests/recovery/rolling10_next100_surface_firmware_c1/check_current104_static.py': {'previous_sha256': '250882bf62f1a770aa2325c8744e37a948cf0ad348c8e8ad4a8c827fcec04c4c', 'current_sha256': '4f0198ace17ff7c952aae1d9c23c4fa320686fd1211bf35fa479738f4baa0a13', 'consumers': ['rolling10_next100_surface_firmware_c1_replay']}, 'tools/recovery/reviewed_system_provider_successor.py': {'previous_sha256': None, 'current_sha256': 'b334d792b5da2f05ada39e00c757321dee5a1747481ed2dd1149dc8838799105', 'consumers': ['trial10x2_global_c1', 'trial10x2_global_c2', 'trial10x2_lcd_01', 'trial10x2_wolverine_d0', 'trial10x2_wolverine_d2']}, 'cmake/tests/Control10x20Replays.cmake': {'previous_sha256': '9e1df89e8aaab9b5dc0326402a36eb03c727b3894ce2c1628e71f88483bb174a', 'current_sha256': 'f18a984b121416f6c4531272cfea152e15d48541a4606f1dc85f38ea7fea8e3f', 'consumers': ['cycle20_g01_r06', 'cycle20_g01_r10', 'cycle20_g01_s13', 'cycle20_g01_s14', 'cycle20_g01_s15', 'cycle20_g01_s16', 'cycle20_g01_s17', 'cycle20_g01_s18', 'cycle20_g01_s19', 'cycle20_g03_s12_replay', 'cycle20_g03_s13_replay', 'cycle20_g03_s19_replay']}, 'cmake/tests/PhaseBFinalReplays.cmake': {'previous_sha256': '78265540ffc178ebcf63bd600d1e2cdbeaa6a965ae304b301de04088f0b3f3c8', 'current_sha256': 'a91617c598b71cd5f968628740cd703abaccd1b9ae5d390594bd03275d5149c2', 'consumers': ['rolling10_next100_frontpanel_fader_replay', 'rolling10_next100_frontpanel_meter_led_replay', 'rolling10_next100_frontpanel_meter_switch_replay', 'rolling10_next100_panel_copy_predicate_replay', 'rolling10_next100_panel_init_replay']}, 'cmake/tests/Trial10x2Replays.cmake': {'previous_sha256': '9b17ec26c1f62ad2caac639759dbb89886c0fd1ab58df9659741199a5114ea04', 'current_sha256': 'b9c1f45c3484d40499c52f9cc340b6c9ee34cf2e6901b78a8b1c891f8eba786a', 'consumers': ['trial10x2_gambit_d0', 'trial10x2_gambit_d1']}, 'cmake/tests/NextFlowMainLCDReplays.cmake': {'previous_sha256': '613f313b9681922c100e369b512ca976a00e27b262a97aa4b1e859c8107c2798', 'current_sha256': '763686eca65016316a844dc29c305a505a1000dd8ff8551ee7fbd28e29bcb279', 'consumers': ['rolling10_next100_mainlcd_c1_replay', 'rolling10_next100_mainlcd_c2_replay']}, 'cmake/tests/ComponentLifecycleReplays.cmake': {'previous_sha256': '636d4e1b8ebcb2f2db44ecc83136965a6932afad75267e22ca9de6b9851f4ba8', 'current_sha256': 'b291d9cfe46bc9c911e950905b1e341ab8bb83d517a2d5dcfa2a2f049729d492', 'consumers': ['rolling10_reserve25_names_01', 'rolling10_reserve25_names_02']}, 'cmake/tests/CurrentPackage67.cmake': {'previous_sha256': 'c900cb7c230ede3bdd6a0be54710538c726bf3d2cdae9d38b0384421b2f4b923', 'current_sha256': '74abea8558aff8782665d27e497acfcbcefb417cfefd6665d7b0f059ab788d38', 'consumers': ['current_connection18_family_replay', 'current_sl49_family_replay']}, 'tests/recovery/trial10x2_gambit_d1/check.py': {'previous_sha256': 'e05ee18ac95a3e687e62e17926f2a50cf0feb28848d57b5377981f5b925ce307', 'current_sha256': 'f062e8ab5b4b33e15a7620a0a1c94a68ec198199d74ed723dd78a9cc7b37e551', 'consumers': ['trial10x2_gambit_d1']}, 'tests/recovery/trial10x2_gambit_d0/check.py': {'previous_sha256': 'e05ee18ac95a3e687e62e17926f2a50cf0feb28848d57b5377981f5b925ce307', 'current_sha256': 'f062e8ab5b4b33e15a7620a0a1c94a68ec198199d74ed723dd78a9cc7b37e551', 'consumers': ['trial10x2_gambit_d0']}}
FINITE2107_ARGV_SUFFIXES = {'cycle20_g03_s12_replay': ['--current-source-transition', '/home/rs/projects/opencs/ai-line-analysis/evidence/recovery/2026-12-04/next24-failed-replays-source/page-guards/manifests/cycle20_g03_s12.json', '--current-source-transition-sha256', '198dde16c328a5292ee3d883e3208db616f8f660fe44fbc34879f6ca53df4aba'], 'cycle20_g03_s13_replay': ['--current-source-transition', '/home/rs/projects/opencs/ai-line-analysis/evidence/recovery/2026-12-04/next24-failed-replays-source/page-guards/manifests/cycle20_g03_s13.json', '--current-source-transition-sha256', '77a548bc4dfa551c4809f3d75a0faaee3b5ab00f8ae7f1aa7dd98b3ea127d7fe'], 'cycle20_g03_s19_replay': ['--current-source-transition', '/home/rs/projects/opencs/ai-line-analysis/evidence/recovery/2026-12-04/next24-failed-replays-source/page-guards/manifests/cycle20_g03_s19.json', '--current-source-transition-sha256', '56dcd601be056512c1188c94c48349fae5e1364fa4e8835ef077cfe22197c8d6']}

FINITE2107_PARTIAL_REFS = {'approved_review': {'path': 'evidence/recovery/2026-12-04/next24-retry-contract/root-promotion/REVIEW02.json', 'sha256': 'c8362f4e76f297741e839a12f5a5b34911a46ba96126b9a4178d1202b675b37b'}, 'commands': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry01/commands.json', 'sha256': '9c3e60c465e74938828a6dcdacacb7650dc70c5466c13b940bac0b5be2005f33'}, 'tests': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry01/tests.log', 'sha256': '5485133042b79be625ff4a5cfcfb2e4a5f5800c66cbde9eae753dfc1a597c71c'}, 'last_test_log': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry01/LastTest-preserved.log', 'sha256': 'cc07f291b70ca90f0ae5e363e685e0bb19353a76da553c28037ea47e142ce090'}, 'preflight': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry01/preflight.json', 'sha256': 'a48787d624ee9bb3e1029de141939a88dbf7013730cf17cefff48b5ef2983fad'}, 'launcher': {'path': 'evidence/recovery/2026-12-04/next24-retry-contract/root-promotion/TERMINAL02.json', 'sha256': '4bbdd17d301bdb1cb8be4863772a9951a884b22554ba80d2e3837922f96849e7'}, 'launcher_argv': {'path': 'evidence/recovery/2026-12-04/next24-retry-contract/root-promotion/ARGV02.json', 'sha256': '10db160743a67e12d65e1b384d67e3085efde51ff908b364d61363c5a7ec0b1f'}, 'operator': {'path': 'evidence/recovery/2026-12-04/next24-retry-contract/partial02/predecessors/linux15_guard_resume.py', 'sha256': '300cb4b48d3c48df767424c37612e351cf86a378ab70dba85d3cc1d536f96dfb'}}
FINITE2107_PARTIAL_FAILURES = frozenset(['trial10x2_gambit_d0', 'trial10x2_gambit_d1'])

FINITE2107_GAMBIT_EVIDENCE = {'PATCHES.json': {'path': 'evidence/recovery/2026-12-04/next24-gambit-provider-successor/PATCHES.json', 'sha256': '03062e44e9f318c89dd38211da52aa3be1890c0dc7f6b0aead55186e46d976f5'}, 'DIRECT-SYSTEM-SUCCESSOR.json': {'path': 'evidence/recovery/2026-12-04/next24-gambit-provider-successor/DIRECT-SYSTEM-SUCCESSOR.json', 'sha256': '290c3c708803d8eca6a0df776851fd82e14cd703abbe5a928ece155b8813473e'}, 'RUNTIME-SHARED-INPUTS.json': {'path': 'evidence/recovery/2026-12-04/next24-gambit-provider-successor/RUNTIME-SHARED-INPUTS.json', 'sha256': '6903411b1d2c96a9e2c2c995489828ab167d9eb40c10948ad198e7e257ed3193'}, 'UNCHANGED-BODY-NATIVE-FIXTURES.json': {'path': 'evidence/recovery/2026-12-04/next24-gambit-provider-successor/UNCHANGED-BODY-NATIVE-FIXTURES.json', 'sha256': 'b8b70381df08edbc7fcdd34ed8244ae3a48a7016a341fcabeec721a9b56ea362'}, 'ALL-INDEPENDENT-GUARDS.json': {'path': 'evidence/recovery/2026-12-04/next24-gambit-provider-successor/ALL-INDEPENDENT-GUARDS.json', 'sha256': '997bdbd323d9f74126c170000f4d4b95eb45fc07508e6959a4208b2914db6313'}, 'LATE-GUARD-PREFLIGHT.json': {'path': 'evidence/recovery/2026-12-04/next24-gambit-provider-successor/LATE-GUARD-PREFLIGHT.json', 'sha256': 'e483d6a6a201dbb2eda8c99a8e141a41f2dcc382960da1b9b164f9a963e8f46c'}, 'APPLIED.json': {'path': 'evidence/recovery/2026-12-04/next24-gambit-provider-successor/APPLIED.json', 'sha256': '6a72dd48fccaf99b094d8d802b0a750ae752a1e146d80d1292d59b05e2ea0722'}}
FINITE2107_GAMBIT_PATHS = frozenset(['tests/recovery/trial10x2_gambit_d1/check.py', 'tests/recovery/trial10x2_gambit_d0/check.py'])

def finite2107_partial_identity(partial):
    require(all(partial.get(key)==value for key,value in FINITE2107_PARTIAL_REFS.items()),'Wrong exact2107 failed32 retry receipt identity')
    require(set(partial['failures'])==set(partial['final_rerun_names'])==FINITE2107_PARTIAL_FAILURES,'Exact2107 continuation must rerun only both Gambit failures')
    require(partial.get('gambit_guard_evidence')==FINITE2107_GAMBIT_EVIDENCE,'Exact2107 continuation lacks reviewed complete Gambit guard evidence')


# Finite third-run completion; actual tests/install remain historical receipts.
FINITE2107_TAIL_REFS = {'commands': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry02/commands.json', 'sha256': '14d8df4a5730ecb260b7edb2395090e3de9ebfc006372e52b480eba3322ff604'}, 'executed_review': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry02/executed-review.json', 'sha256': '7c5a4eb526e4fee96898816cbd286496fefbd9676f1772f6ba59359184d95801'}, 'test-union.json': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry02/test-union.json', 'sha256': '1d1b894dec58ca675817fbd71c8d6d1b8956d29967794dbe86b3890b52ece29e'}, 'validation.json': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry02/validation.json', 'sha256': 'b7314219523ebac85197e9bb59b1bbaf03584d528835f1425524796dea8b0c3a'}, 'source-snapshot.json': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry02/source-snapshot.json', 'sha256': 'ab11968ab5a63626903822ef83525c5f0095af54a877cd74abc8215caaf9f81b'}, 'inputs.json': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry02/inputs.json', 'sha256': '736105f72788c384becdbe199bf4f0741b5b892e9f96ed0c5c4e13e85f778f40'}, 'preflight': {'path': 'evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry02/preflight.json', 'sha256': 'cf05e899e7bc50c948efb4bcb23214c6770b5d37cf0ac4b07d6b8b4c6539e7d3'}, 'approved_review': {'path': 'evidence/recovery/2026-12-04/next24-retry-contract/partial02/root-promotion/REVIEW.json', 'sha256': '109b071e48a4535c03a5bfddc46c0ea634b0cd63718d00d4c2aaaca4f76e1145'}, 'launcher': {'path': 'evidence/recovery/2026-12-04/next24-retry-contract/partial02/root-promotion/TERMINAL.json', 'sha256': '50cde7b403d4e91f6a85f76ce4239799e636928d95ed90d9a589140ee77221b9'}, 'launcher_argv': {'path': 'evidence/recovery/2026-12-04/next24-retry-contract/partial02/root-promotion/ARGV.json', 'sha256': 'd9ccebbe7f5e0d21423f70f83ae1597f8ddc289a71fedb2da890416f4655d5fc'}}

def finite2107_tail_identity(tail):
    require(all(tail.get(k)==v for k,v in FINITE2107_TAIL_REFS.items()),'Wrong exact2107 passed2 tail receipt identity')
    require(tail.get('evidence')=='evidence/recovery/2026-12-04/local5-next24-linux02-bounded-retry02','Wrong exact2107 historical evidence')
    require(tail.get('operator',{}).get('sha256')=='26c987f1148e9c79d4a7eef18cf37fd8783e230af7a1cb386a7ed4d01ecaf506','Wrong executed partial producer')

def verify_tail_policy(root,review,tail):
    old=load(root,review['original_runtime_policy']);new=load(root,tail['role_policy_successor'])
    normalized=json.loads(json.dumps(new))
    names={'uc-library/tools/recovery/linux15_guard_resume.py','uc-library/tools/recovery/test_linux15_guard_resume.py'}
    require(all(n in old['bindings'] for n in names),'Missing original policy tooling bindings')
    for n in names:
        require(new['bindings'][n]==sha(path(root,n)),'Tail role policy tooling stale')
        normalized['bindings'][n]=old['bindings'][n]
    require(normalized==old,'Role policy changed beyond exact runner/unit binding successors')
    for n,digest in new['bindings'].items():require(sha(root/n)==digest,'Remaining role policy binding stale: '+n)

def verify_preserved_install(root,tail):
    receipt=load(root,tail['installed_prefix_snapshot'])
    prefix=path(root,receipt['prefix'])
    require(str(prefix.relative_to(root))=='temp/core-upstream/local5-next24-install-20261204-02','Wrong preserved prefix')
    actual={str(p.relative_to(prefix)):sha(p) for p in prefix.rglob('*') if p.is_file()}
    require(actual==receipt['files'],'Installed prefix changed; no tail reuse')
    commands=load(root,tail['commands'])
    require(commands[4]['label']=='install' and commands[4]['returncode']==0 and commands[4]['argv'][-1]==str(prefix),'Preserved actual install receipt mismatch')
    for name in ('libpresonus_uc.a','libpresonus_cs18_components.a','libpresonus_rm_components.a'):
        require(sha(prefix/'lib'/name)==sha(path(root,'temp/core-upstream/root-integration-01')/name),'Installed production archive differs from build')
    return prefix

def verify_tail_phase_receipts(root,tail,out,commands):
    provenance=json.loads((out/'phase-provenance.json').read_text())
    inherited=['inventory','archive-bindings','tests','install']
    fresh=['seal','local-symbol-role','local-symbol-mixer-role','local-symbol-provider-manifest','role-audit','installed-audit']
    require(provenance=={'historical_commands':tail['commands'],'inherited_labels':inherited,'new_execution_labels':fresh},'Tail phase provenance mismatch')
    old=load(root,tail['commands'])
    require(commands[:4]==[c for c in old if c['label'] in inherited],'Historical phase argv/timestamps/status changed')
    require([c['label'] for c in commands[4:]]==fresh and all(c['returncode']==0 for c in commands),'Missing/duplicate/failed fresh tail phase')
    for name in ('inventory.log','archive-bindings.json','archive-bindings.log'):
        require((out/name).read_bytes()==(path(root,tail['evidence'])/name).read_bytes(),'Copied historical log differs')
    verify_preserved_install(root,tail)


def expected_run_suites(review):
    count=review['expected_suites']
    require(count in (2078,2099,2107),'Only reviewed2078, exact2099 or exact2107 generation supported')
    if count==2099:
        require(review['original_commands']['path']=='evidence/recovery/2026-12-03/implementation-intake-linux16-retry03/commands.json','Wrong original2099 full-run identity')
    if count==2107:
        require(review['original_commands']['path']==FINITE2107_COMMANDS,'Wrong original2107 full-run identity')
        require(all(review[key]==value for key,value in FINITE2107_REFS.items()),'Wrong original2107 frozen input identity')
        if 'tail_continuation' in review: finite2107_tail_identity(review['tail_continuation'])
        if 'partial_retry' in review:finite2107_partial_identity(review['partial_retry'])
        require(not review.get('test_artifact_changes'),'2107 guard-only retry cannot change compiled artifacts')
        require(all(row['kind'] in ('guard','operator') for row in review['source_changes']),'2107 production/test-body/flag changes require full fresh run')
    return count

def verify_recorded_producer(root,producer):
    require(producer['path']=='uc-library/tools/recovery/linux15_guard_resume.py','Unexpected union producer identity')
    current=path(root,producer['path'])
    if current.is_file() and sha(current)==producer['sha256']:
        return {'mode':'current','recorded':producer,'actual':producer}
    archived=HISTORICAL_RESUME_PRODUCERS.get(producer['sha256'])
    require(archived is not None,'Unknown historical union producer hash')
    require(sha(path(root,archived['path']))==archived['sha256']==producer['sha256'],'Archived historical union producer changed')
    return {'mode':'historical_identity_only','recorded':producer,'actual':archived,'current_freshness_waived':False}

def verify_union(root, ref):
    union = load(root, ref)
    verify_recorded_producer(root,union['producer'])
    review = load(root, union['review'])
    approved = load(root, union['approved_review'])
    require({k:v for k,v in review.items() if k not in ('retry_commands','retry_tests')} == approved, 'Executed review differs from Root approval')
    checked = verify_review(root, review, True)
    require(union['result'] == checked, 'Union result changed')
    require(union.get('mode') == 'bounded_failed_test_resume', 'Wrong union mode')
    return checked


def verified_build_receipt(root, evidence, commands):
    labels = {c['label']:c for c in commands}
    integration = json.loads((evidence/'validation.json').read_text())
    if integration.get('test_result_mode') == 'bounded_failed_test_resume':
        checked = verify_union(root,integration['test_union'])
        require(integration['files'] == checked['files'], 'Role hook integration/union inputs differ')
        return checked['original_labels']['build']
    return labels['build']


def finite2107_role_options(root,review,args):
    if review['expected_suites']!=2107:
        require(args.mixer_local5_policy is None,'Finite local5 policy only belongs to exact2107 successor')
        return
    require(args.mixer_local5_policy is not None,'Exact2107 installed tail requires finite local5 policy')
    require(file_ref(root,args.mixer_local5_policy.resolve())==review['original_mixer_local5_policy'],'Exact2107 local5 policy differs from original launch')
    require(file_ref(root,args.local_symbol_policy.resolve())==review.get('tail_continuation',{}).get('role_policy_successor',review['original_runtime_policy']),'Exact2107 UpgradeTask policy differs from original launch')
    launch=load(root,review['original_launch_argv'])
    prior=path(root,launch[launch.index('--prior-local-symbol-bundle')+1])
    require(args.prior_local_symbol_bundle.resolve()==prior,'Exact2107 UpgradeTask prior bundle differs')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--continue-tail', action='store_true', help='Only seal/install/role tail after saved successful final3')
    p.add_argument('--repository', type=Path, required=True)
    p.add_argument('--review', type=Path, required=True)
    p.add_argument('--review-sha256', required=True)
    p.add_argument('--evidence', type=Path, required=True)
    p.add_argument('--install-prefix', type=Path, required=True)
    p.add_argument('--local-symbol-policy', type=Path, required=True)
    p.add_argument('--prior-local-symbol-bundle', type=Path, required=True)
    p.add_argument('--local-symbol-output', type=Path, required=True)
    p.add_argument('--mixer-local5-policy',type=Path,help='Exact2107 requires the original launch02 finite local5 installed-role policy')
    args = p.parse_args(); root = args.repository.resolve(); lib = root/'uc-library'
    review_ref = {'path': str(args.review.resolve().relative_to(root)), 'sha256': args.review_sha256}
    review = load(root, review_ref)
    expected_suites=expected_run_suites(review)
    finite2107_role_options(root,review,args)
    require(args.continue_tail==('tail_continuation' in review),'Explicit reviewed tail mode required')
    executed_seed=review
    if args.continue_tail:
        prior_executed=load(root,review['tail_continuation']['executed_review'])
        executed_seed=dict(review,retry_commands=prior_executed['retry_commands'],retry_tests=prior_executed['retry_tests'])
    checked = verify_review(root, executed_seed, args.continue_tail)
    out = args.evidence.resolve()
    require(out.is_relative_to(root),'Project evidence required')
    finite_tail=args.continue_tail and expected_suites==2107
    if finite_tail:
        require(not out.exists(),'New tail evidence required');out.mkdir(parents=True)
        inherited=load(root,review['tail_continuation']['commands'])
        initial_commands=[dict(c) for c in inherited if c['label'] in ('inventory','archive-bindings','tests','install')]
        (out/'phase-provenance.json').write_text(json.dumps({'historical_commands':review['tail_continuation']['commands'],'inherited_labels':[c['label'] for c in initial_commands],'new_execution_labels':['seal','local-symbol-role','local-symbol-mixer-role','local-symbol-provider-manifest','role-audit','installed-audit']},indent=2)+'\n')
        historical=path(root,review['tail_continuation']['evidence'])
        for name in ('inventory.log','archive-bindings.json','archive-bindings.log'):
            shutil.copyfile(historical/name,out/name)
    elif args.continue_tail:
        require(out==path(root,review['tail_continuation']['evidence']) and out.is_dir(),'Exact existing passed3 directory required')
        initial_commands=load(root,review['tail_continuation']['commands'])
        require(json.loads((out/'commands.json').read_text())==initial_commands and not (out/'tail-started07.json').exists(),'Existing commands changed/tail already started')
        with (out/'commands-before-tail07.json').open('xb') as stream:stream.write((out/'commands.json').read_bytes())
        with (out/'producer06-preserved.py').open('xb') as stream:stream.write(path(root,review['tail_continuation']['operator']['path']).read_bytes())
        with (out/'tail-started07.json').open('x') as stream:json.dump({'producer':file_ref(root,Path(__file__)),'approved_review':review_ref,'continued_from':review['tail_continuation']},stream,indent=2)
    else:
        require(not out.exists(),'New project evidence required');out.mkdir(parents=True);initial_commands=[]
    prefix = args.install_prefix.resolve()
    if finite_tail:require(prefix==verify_preserved_install(root,review['tail_continuation']),'Preserved install prefix required')
    else:require(prefix.is_relative_to(root/'temp') and not prefix.exists(), 'New project temp install prefix required')
    scratch=out/'tmp'; scratch.mkdir(exist_ok=args.continue_tail)
    commands=list(initial_commands); producer=file_ref(root, Path(__file__)); build=Path(checked['build']); python=lib/'.venv/bin/python'; cmake=lib/'.venv/bin/cmake'
    def run(label, argv):
        argv=list(map(str,argv)); started=datetime.datetime.now(datetime.timezone.utc).isoformat()
        with (out/(label+'.log')).open('x') as log:
            result=subprocess.run(argv,cwd=root,env=dict(os.environ,TMPDIR=str(scratch)),stdout=log,stderr=subprocess.STDOUT,check=False)
        commands.append({'label':label,'argv':argv,'start_utc':started,'end_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'returncode':result.returncode})
        if label=='tests':
            last=build/'Testing/Temporary/LastTest.log'
            if last.is_file():
                destination=out/'LastTest-preserved.log';require(not destination.exists(),'Detailed log destination already exists')
                shutil.copyfile(last,destination);commands[-1]['last_test_log']=file_ref(root,destination)
            else:
                commands[-1]['last_test_log_missing']=True
        (out/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
        if label=='tests':require('last_test_log' in commands[-1],'Actual detailed CTest LastTest log missing; exit preserved')
        require(result.returncode == 0, label+' failed; preserved')
    import integration_preflight
    if args.continue_tail:
        report=integration_preflight.inspect_configuration(lib,build,checked['effective_snapshot'],[])
        with (out/'preflight-tail07.json').open('x') as stream:json.dump(report,stream,indent=2)
        executed=executed_seed
        with (out/'executed-review-tail07.json').open('x') as stream:json.dump(executed,stream,indent=2)
        executed_path=out/'executed-review-tail07.json'
        result=verify_review(root,executed,True)
    else:
        report=integration_preflight.inspect_configuration(lib,build,checked['effective_snapshot'],[])
        (out/'preflight.json').write_text(json.dumps(report,indent=2)+'\n')
        run('inventory',[lib/'.venv/bin/ctest','--test-dir',build,'--show-only=json-v1'])
        require(inventory(json.loads((out/'inventory.log').read_text())) == inventory(load(root,review['current_inventory'])), 'Live registration changed')
        run('archive-bindings',[python,'-B',lib/'tools/recovery/integration_preflight.py','archive-bindings','--repository',root,'--build',build,'--inventory',out/'inventory.log','--output',out/'archive-bindings.json'])
        regex='^('+'|'.join(re.escape(n) for n in sorted(checked['rerun_names']))+')$'
        run('tests',[lib/'.venv/bin/ctest','--test-dir',build,'--output-on-failure','--parallel',checked['original_labels']['build']['argv'][-1],'--no-tests=error','-R',regex])
        retry=[c for c in commands if c['label']=='tests']; (out/'retry-command.json').write_text(json.dumps(retry,indent=2)+'\n')
        executed=dict(review,retry_commands=file_ref(root,out/'retry-command.json'),retry_tests=file_ref(root,out/'tests.log'))
        (out/'executed-review.json').write_text(json.dumps(executed,indent=2)+'\n')
        result=verify_review(root,executed,True)
        executed_path=out/'executed-review.json'
    union={'producer':producer,'mode':'bounded_failed_test_resume','approved_review':review_ref,'review':file_ref(root,executed_path),'result':result}
    if args.continue_tail:
        union['continued_from']=review['tail_continuation']
    require(not (out/'test-union.json').exists(),'Union proof already exists')
    (out/'test-union.json').write_text(json.dumps(union,indent=2)+'\n')
    (out/'source-snapshot.json').write_text(json.dumps(result['effective_snapshot'],indent=2)+'\n')
    (out/'inputs.json').write_text(json.dumps({'test_suites':result['test_suites'],'files':result['files']},indent=2)+'\n')
    for name in ('integration.json','integration-linux.json'):
        shutil.copyfile(lib/'validation'/name,out/('prior-'+name))
    run('seal',[python,'-B',lib/'tools/seal_integration.py','--library',lib,'--repository',root,'--evidence',out,'--platform','linux','--baseline',out/'inputs.json','--test-union',out/'test-union.json','--output',lib/'validation/integration.json'])
    shutil.copyfile(lib/'validation/integration.json',lib/'validation/integration-linux.json')
    if not finite_tail:run('install',[cmake,'--install',build,'--prefix',prefix])
    run('local-symbol-role',[python,'-B',lib/'tools/recovery/prepare_upgrade_task_role.py','--repository',root,'--build',build,'--prefix',prefix,'--integration-evidence',out,'--prior-bundle',args.prior_local_symbol_bundle,'--policy',args.local_symbol_policy,'--out',args.local_symbol_output,'--barrier-released']+(['--force-fresh-role'] if args.mixer_local5_policy else []))
    if args.mixer_local5_policy:
        mixer_out=args.local_symbol_output.resolve()/'mixer-local5'
        run('local-symbol-mixer-role',[python,'-B',lib/'tools/recovery/prepare_mixer_local5_role.py','--build',build,'--prefix',prefix,'--integration-evidence',out,'--policy',args.mixer_local5_policy.resolve(),'--out',mixer_out,'--barrier-released'])
        run('local-symbol-provider-manifest',[python,'-B',lib/'tools/recovery/prepare_finite_local_manifest.py','--repository',root,'--build',build,'--prefix',prefix,'--upgrade-bundle',args.local_symbol_output.resolve(),'--mixer-bundle',mixer_out,'--out',args.local_symbol_output.resolve()])
    local=['--local-symbol-receipts',args.local_symbol_output]
    run('role-audit',[python,'-B',lib/'tools/recovery/audit_role_build_basic_activity.py',root,'--build',build,'--prefix',prefix]+local)
    run('installed-audit',[python,'-B',lib/'tools/audit_install.py','--library',lib,'--build',build,'--prefix',prefix,'--nm','/usr/bin/nm','--output',out/'installed-audit.json','--provider-sdk',build/'upstream-core/sdk']+local)
    if finite_tail:verify_tail_phase_receipts(root,review['tail_continuation'],out,commands)
    verify_union(root,file_ref(root,out/'test-union.json')); require(sha(Path(__file__))==producer['sha256'],'Resume producer changed')
    require((lib/'validation/integration.json').read_bytes()==(lib/'validation/integration-linux.json').read_bytes(),'Seal copies differ')
    (out/'COMPLETED.json').write_text(json.dumps({'passed':True,'platform':'linux','test_suites':result['test_suites'],'producer':producer,'commands':commands,'test_union':file_ref(root,out/'test-union.json'),'test_result_mode':'bounded_failed_test_resume','continued_from':review.get('tail_continuation'),'readiness_admitted':False},indent=2)+'\n')


if __name__ == '__main__':
    main()
