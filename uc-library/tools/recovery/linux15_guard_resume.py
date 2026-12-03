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
            require(change['kind'] == 'operator' and name in ('tools/recovery/linux15_guard_resume.py', 'tools/recovery/test_linux15_guard_resume.py', 'tools/seal_integration.py', 'tools/recovery/existing_compatibility/refresh_existing.py', 'tools/recovery/capture_current_linkmap_contract.py', 'tools/recovery/local_symbol_evidence/prepare_upgrade_task.py'), 'Unapproved operator scope')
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
        require(all(rerun[n]['number'] == list(new).index(n)+1 for n in affected), 'Retry number/name mismatch')
    return {'passed': True, 'test_suites': len(new), 'failure_names': sorted(failed), 'rerun_names': sorted(affected), 'affected_names': sorted(full_affected), 'selection': selected, 'files': current_files, 'effective_snapshot': effective, 'original_labels': labels, 'build': str(build), 'current_inventory': review['current_inventory']}




def detailed_scope(log, names, registered):
    rows=re.findall(r'^(\d+)/(\d+) Testing: (\S+)\s*$',log.read_text(),re.MULTILINE)
    require(len(rows)==len(names) and {n for _,_,n in rows}==set(names),'Detailed LastTest scope mismatch')
    require(all(int(total)==len(registered) and int(number)==list(registered).index(name)+1 for number,total,name in rows),'Detailed LastTest number/name mismatch')


def verify_partial_retry(root, review, current):
    """One finite continuation after an actual partially failed scoped retry."""
    partial = review['partial_retry']
    prior = load(root, partial['approved_review'])
    require(prior.get('approved_by') and 'partial_retry' not in prior and 'retry_commands' not in prior, 'Only one continuation after an approved first retry')
    preflight = load(root, partial['preflight'])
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
    failed={n for n,r in actual.items() if not r['passed']}
    require(failed and failed==set(partial['failures']),'Unlisted partial failure')
    if review['expected_suites']==2078:
        require(len(prior['rerun_names'])==52 and len(failed)==3,'This continuation is only the actual52/49pass/3fail run')
    prior_files=dict(load(root,prior['original_inputs'])['files'])
    for row in prior['source_changes']:prior_files[row['path']]=row['current_sha256']
    transitions={r['path']:r for r in partial['source_changes']}
    require(len(transitions)==len(partial['source_changes']),'Duplicate continuation source delta')
    producer=partial['operator']
    require(sha(path(root,producer['path']))==producer['sha256']==prior_files['tools/recovery/linux15_guard_resume.py'],'Prior scoped operator bytes not preserved')
    launcher=load(root,partial['launcher'])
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
            require(name in ('tools/recovery/linux15_guard_resume.py','tools/recovery/test_linux15_guard_resume.py','tools/seal_integration.py'),'Partial operator scope expanded')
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
    prior=load(root,tail['approved_review'])
    require(prior.get('approved_by') and 'partial_retry' in prior and 'tail_continuation' not in prior,'One tail continuation after approved partial union only')
    executed=load(root,tail['executed_review'])
    require({k:v for k,v in executed.items() if k not in ('retry_commands','retry_tests')}==prior,'Original executed subject review changed')
    require(review['retry_commands']==executed['retry_commands'] and review['retry_tests']==executed['retry_tests'],'Tail changed actual final test receipts')
    preflight=load(root,tail['preflight'])
    require(preflight.get('passed') is True and preflight['approved_review_sha256']==tail['approved_review']['sha256'],'Prior continuation preflight mismatch')
    archived=load(root,tail['commands'])
    require([c['label'] for c in archived]==['inventory','archive-bindings','tests'] and all(c['returncode']==0 for c in archived),'Actual successful final3 phase prefix required')
    tests=load(root,executed['retry_commands'])
    require(tests==[archived[-1]],'Final actual command differs from preserved prefix')
    current=json.loads(path(root,tail['evidence']).joinpath('commands.json').read_text())
    require(current[:len(archived)]==archived,'Original actual command prefix changed')
    require(sha(path(root,tail['operator']['path']))==tail['operator']['sha256'],'Initial operator06 archive stale')
    old_rows={r['path']:r for r in prior['source_changes']}
    require(old_rows['tools/recovery/linux15_guard_resume.py']['current_sha256']==tail['operator']['sha256'],'Initial test producer relabelled')
    launcher=load(root,tail['launcher'])
    require(launcher['returncode']!=0 and launcher['argv'][launcher['argv'].index('--review-sha256')+1]==tail['approved_review']['sha256'],'Initial genuine post-test failure exit mismatch')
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

def expected_run_suites(review):
    count=review['expected_suites']
    require(count in (2078,2099),'Only reviewed2078 or exact2099 generation supported')
    if count==2099:
        require(review['original_commands']['path']=='evidence/recovery/2026-12-03/implementation-intake-linux16-retry03/commands.json','Wrong original2099 full-run identity')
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
    args = p.parse_args(); root = args.repository.resolve(); lib = root/'uc-library'
    review_ref = {'path': str(args.review.resolve().relative_to(root)), 'sha256': args.review_sha256}
    review = load(root, review_ref)
    expected_suites=expected_run_suites(review)
    require(args.continue_tail==('tail_continuation' in review),'Explicit reviewed tail mode required')
    executed_seed=review
    if args.continue_tail:
        prior_executed=load(root,review['tail_continuation']['executed_review'])
        executed_seed=dict(review,retry_commands=prior_executed['retry_commands'],retry_tests=prior_executed['retry_tests'])
    checked = verify_review(root, executed_seed, args.continue_tail)
    out = args.evidence.resolve()
    require(out.is_relative_to(root),'Project evidence required')
    if args.continue_tail:
        require(out==path(root,review['tail_continuation']['evidence']) and out.is_dir(),'Exact existing passed3 directory required')
        initial_commands=load(root,review['tail_continuation']['commands'])
        require(json.loads((out/'commands.json').read_text())==initial_commands and not (out/'tail-started07.json').exists(),'Existing commands changed/tail already started')
        with (out/'commands-before-tail07.json').open('xb') as stream:stream.write((out/'commands.json').read_bytes())
        with (out/'producer06-preserved.py').open('xb') as stream:stream.write(path(root,review['tail_continuation']['operator']['path']).read_bytes())
        with (out/'tail-started07.json').open('x') as stream:json.dump({'producer':file_ref(root,Path(__file__)),'approved_review':review_ref,'continued_from':review['tail_continuation']},stream,indent=2)
    else:
        require(not out.exists(),'New project evidence required');out.mkdir(parents=True);initial_commands=[]
    prefix = args.install_prefix.resolve(); require(prefix.is_relative_to(root/'temp') and not prefix.exists(), 'New project temp install prefix required')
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
    run('install',[cmake,'--install',build,'--prefix',prefix])
    run('local-symbol-role',[python,'-B',lib/'tools/recovery/prepare_upgrade_task_role.py','--repository',root,'--build',build,'--prefix',prefix,'--integration-evidence',out,'--prior-bundle',args.prior_local_symbol_bundle,'--policy',args.local_symbol_policy,'--out',args.local_symbol_output,'--barrier-released'])
    local=['--local-symbol-receipts',args.local_symbol_output]
    run('role-audit',[python,'-B',lib/'tools/recovery/audit_role_build_basic_activity.py',root,'--build',build,'--prefix',prefix]+local)
    run('installed-audit',[python,'-B',lib/'tools/audit_install.py','--library',lib,'--build',build,'--prefix',prefix,'--nm','/usr/bin/nm','--output',out/'installed-audit.json','--provider-sdk',build/'upstream-core/sdk']+local)
    verify_union(root,file_ref(root,out/'test-union.json')); require(sha(Path(__file__))==producer['sha256'],'Resume producer changed')
    require((lib/'validation/integration.json').read_bytes()==(lib/'validation/integration-linux.json').read_bytes(),'Seal copies differ')
    (out/'COMPLETED.json').write_text(json.dumps({'passed':True,'platform':'linux','test_suites':result['test_suites'],'producer':producer,'commands':commands,'test_union':file_ref(root,out/'test-union.json'),'test_result_mode':'bounded_failed_test_resume','continued_from':review.get('tail_continuation'),'readiness_admitted':False},indent=2)+'\n')


if __name__ == '__main__':
    main()
