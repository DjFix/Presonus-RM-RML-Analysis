#!/usr/bin/env python3
"""Seal fresh portable compatibility evidence; never execute tests or admit records.

Requires completed maintained validate_linux_integration.py evidence on final inputs.
Old native observations remain historical. Output must be NEW and library-local.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


def require(value, message):
    if not value:
        raise ValueError(message)


def read_selected_records(adapter, library, expected, guard):
    """Materialize SQLite rows, then close before any file work or subprocess."""
    selected = {'ready': [], 'pending': []}
    copy_memo = {}
    with adapter.snapshot(library) as current:
        require(current.guard == guard, 'Registry generation changed; refresh reviewed audit/plan')
        for status in selected:
            for entry in current.iter_records(status):
                key = (entry['original_elf_sha256'], entry['mangled'])
                if key in expected:
                    selected[status].append(copy.deepcopy(entry, copy_memo))
    require({(entry['original_elf_sha256'], entry['mangled'])
             for entries in selected.values() for entry in entries} == set(expected),
            'Reviewed originals missing from current registry')
    return selected


def project_current_sources(entry, projections, digest, lib_path, owned, transitions, formatted):
    """Project each shared immutable prior source map once; never mutate it."""
    prior = entry['sources']; token = id(prior)
    if token in projections:
        original, sources, changes = projections[token]
        require(original is prior, 'Shared source projection identity changed')
        return sources, changes
    sources = {}; changes = []
    for name, prior_sha in prior.items():
        current_sha = digest(lib_path(name)); sources[name] = current_sha
        if current_sha != prior_sha:
            require(name in owned or (name in transitions and transitions[name]['previous_sha256'] == prior_sha and transitions[name]['current_sha256'] == current_sha), 'Unreviewed dependency drift: ' + name)
            changes.append({'path': name, 'previous_sha256': prior_sha, 'current_sha256': current_sha})
        if Path(name).suffix in ('.cpp', '.hpp', '.h'):
            require(formatted.get(name) == current_sha, 'Source missing current format binding: ' + name)
    projections[token] = (prior, sources, changes)
    return sources, changes


def require_current_guard(adapter, library, guard):
    """Reject a concurrent registry change without retaining a reader for file work."""
    with adapter.snapshot(library) as current:
        require(current.guard == guard, 'Registry changed during evidence processing')


def verified_union_passes(checked):
    """Use only the complete selection returned by successful verify_union."""
    require(checked.get('passed') is True, 'Union verification failed')
    selection = checked['selection']
    names = {row['name'] for row in selection}
    require(len(names) == len(selection) == checked['test_suites'], 'Union selection incomplete/duplicate')
    return names


def resolve_prior_proof(root, library, reference):
    """Existing registry proof references are library-relative, repository-bounded."""
    resolved = (Path(library) / reference).resolve()
    require(resolved.is_relative_to(Path(root).resolve()), 'Prior proof outside repository: ' + str(reference))
    return resolved


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--local-symbol-receipts', type=Path)
    p.add_argument('--installed-prefix', type=Path, required=True)
    p.add_argument('--repository', type=Path, required=True)
    p.add_argument('--audit', type=Path, required=True)
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--review', type=Path, required=True, help='Root-reviewed exact audit/plan hashes, total/status/group counts and registry guard')
    p.add_argument('--integration-evidence', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--transitions', type=Path, help='Explicit non-owned changes: JSON list of path,previous_sha256,current_sha256,archive (library-relative path; repository-relative archive)')
    a = p.parse_args()
    if not __debug__:
        raise RuntimeError("Compatibility refresh requires active validation assertions")
    root = a.repository.resolve(); lib = root/'uc-library'
    sys.path[:0] = [str(lib/'tools'), str(lib/'tools/registry'), str(lib/'tools/recovery')]
    from merge_readiness import ValidationCache, repository_sources_match, proof_covers
    from source_map_fragments import compact_document
    import adapter
    import integration_preflight
    cache = ValidationCache()
    def digest(path):
        return cache.sha(Path(path))
    def read(path):
        return cache.read_json(Path(path))
    def repo_path(path):
        path = Path(path)
        path = (root/path).resolve() if not path.is_absolute() else path.resolve()
        require(path.is_relative_to(root), 'Path outside repository: '+str(path))
        return path
    def lib_path(path):
        path = (lib/path).resolve()
        require(path.is_relative_to(lib), 'Path outside library: '+str(path))
        return path
    evidence = repo_path(a.integration_evidence)
    out = repo_path(a.output)
    require(out.is_relative_to(lib/'validation') and not out.exists(), 'Output must be new under uc-library/validation/')
    audit_path, plan_path = repo_path(a.audit), repo_path(a.plan)
    audit, plan = read(audit_path), read(plan_path)
    expected = {(r['original_elf_sha256'],r['mangled']):r for r in audit['records']}
    review_path=repo_path(a.review); review=read(review_path)
    for producer in review.get('producer_bindings',[]):require(digest(repo_path(producer['path']))==producer['sha256'],'Reviewed producer changed')
    for item in review.get('input_bindings',[]):require(digest(repo_path(item['path']))==item['sha256'],'Reviewed preserved input changed')
    require(digest(audit_path)==review['audit_sha256'] and digest(plan_path)==review['plan_sha256'], 'Reviewed audit/plan bytes changed')
    require(review['registry_guard']==audit['registry_guard'], 'Reviewed registry generation differs')
    require(set(review['expected_statuses'])=={'ready','pending'} and sum(review['expected_statuses'].values())==review['expected_total'], 'Invalid reviewed status counts')
    require(len(expected)==len(audit['records'])==review['expected_total'], 'Reviewed exact identity count differs')
    require({status:sum(r['status']==status for r in audit['records']) for status in ('ready','pending')}==review['expected_statuses'], 'Reviewed audit classifications differ')
    require(len(plan['groups'])==review['expected_groups'] and not plan['unmapped'], 'Reviewed test group coverage differs')
    require(plan['registry_guard']==audit['registry_guard'], 'Audit/plan generation mismatch')
    owned = set(audit['owned_production_files'])
    transitions = {}
    if a.transitions:
        for change in read(repo_path(a.transitions)):
            name = change['path']; require(name not in transitions, 'Duplicate transition')
            require(digest(repo_path(change['archive']))==change['previous_sha256'], 'Historical transition archive mismatch')
            require(digest(lib_path(name))==change['current_sha256'], 'Transition current hash mismatch')
            transitions[name] = change
    completed = read(evidence/'COMPLETED.json')
    require(completed.get('passed') is True and completed.get('platform')=='linux', 'Fresh Linux completion missing')
    union_mode = completed.get('test_result_mode') == 'bounded_failed_test_resume'
    # Reviewed metadata-only successor support; old failed phases remain real.
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from reviewed_phase_chain import completion_commands, inherited_phase_provenance
    phase_inputs = {}
    def phase_bind(path, expected=None):
        path = repo_path(path); actual = digest(path)
        require(expected is None or actual == expected, 'Phase-chain input hash mismatch')
        phase_inputs[str(path.relative_to(root))] = actual
        return path
    effective_commands = completion_commands(root, evidence, completed, phase_bind)
    phase_labels = {row['label']:row for row in effective_commands}
    require(len(phase_labels) == len(effective_commands), 'Duplicate completion labels')
    inherited_phases = inherited_phase_provenance(root, evidence, completed, phase_labels, phase_bind)
    if union_mode:
        from linux15_guard_resume import verify_union, inventory as resume_inventory
        if completed.get('mode') != 'reviewed_phase_chain_successor':
            require(completed['producer']['path']=='uc-library/tools/recovery/linux15_guard_resume.py', 'Unexpected resume producer')
        union_checked = verify_union(root, completed['test_union'])
        passed = verified_union_passes(union_checked)
        require(union_checked['test_suites']==completed['test_suites'], 'Union completion count mismatch')
        require(digest(root/completed['producer']['path'])==completed['producer']['sha256'], 'Resume producer changed')
        commands = effective_commands
        require(commands==completed['commands'] and all(c['returncode']==0 for c in commands), 'Resume command failure/mismatch')
        require({'inventory','archive-bindings','tests','seal','install','local-symbol-role','role-audit','installed-audit'} <= {c['label'] for c in commands}, 'Missing resume phases')
        labels = union_checked['original_labels']
        build = repo_path(union_checked['build'])
    else:
        require(completed['producer']['path']=='uc-library/tools/recovery/validate_linux_integration.py', 'Unexpected integration producer')
        require(digest(root/completed['producer']['path'])==completed['producer']['sha256'], 'Integration producer changed')
        commands = read(evidence/'commands.json')
        require(commands==completed['commands'] and all(c['returncode']==0 for c in commands), 'Integration command failure/mismatch')
        labels = {c['label']:c for c in commands}
        require({'configure','capture','build','inventory','tests','seal','install','role-audit','installed-audit'} <= set(labels), 'Missing required integration phases')
        build = repo_path(labels['build']['argv'][labels['build']['argv'].index('--build')+1])
        require(build.is_relative_to(root/'temp'), 'Build outside project temp')
        require(labels['tests']['argv']==[str(lib/'.venv/bin/ctest'),'--test-dir',str(build),'--output-on-failure','--parallel',str(labels['build']['argv'][-1])], 'Unexpected full-suite invocation')
    frozen = read(evidence/'source-snapshot.json')
    integration_preflight.verify_snapshot(lib, frozen)
    if union_mode:
        require(frozen==union_checked['effective_snapshot'], 'Resume snapshot/union mismatch')
    integration = read(lib/'validation/integration.json'); fmt = read(lib/'validation/formatting.json')
    require(integration==read(lib/'validation/integration-linux.json'), 'Linux compatibility proof mismatch')
    require(integration.get('platform')=='linux' and integration.get('ctest_passed') is True and fmt.get('format_check_passed') is True, 'Global gates failed')
    require(integration['test_suites']==completed['test_suites'], 'Suite count mismatch')
    if union_mode:
        require(integration['files']==union_checked['files'], 'Integration input set/union mismatch')
        require(integration.get('test_result_mode')=='bounded_failed_test_resume' and integration.get('test_union')==completed['test_union'], 'Integration union mismatch')
        union_doc = read(repo_path(completed['test_union']['path']))
        union_review = read(repo_path(union_doc['review']['path']))
        require(repo_path(integration['test_log'])==repo_path(union_review['original_tests']['path']), 'Original raw full log provenance mismatch')
    else:
        require(repo_path(integration['test_log'])==(evidence/'tests.log').resolve(), 'Integration test log is from another run')
    require(digest(repo_path(integration['test_log']))==integration['test_log_sha256'], 'Test log hash mismatch')
    for name, sha in integration['files'].items():
        require(digest(lib_path(name))==sha, 'Stale integration file: '+name)
    inventory = read(evidence/'inventory.log')['tests']; test_by_name = {t['name']:t for t in inventory}
    require(len(test_by_name)==len(inventory)==completed['test_suites'], 'Inventory mismatch')
    if union_mode:
        require(resume_inventory({'tests':inventory})==resume_inventory(read(repo_path(union_checked['current_inventory']['path']))), 'Current inventory/union argv coverage mismatch')
    else:
        passed = set(re.findall(r'Test\s+#\d+:\s+(\S+)\s+\.{2,}\s+Passed', (evidence/'tests.log').read_text()))
        require(set(test_by_name)<=passed, 'Full canonical test pass missing')
    role = json.loads((evidence/'role-audit.log').read_text().splitlines()[-1])
    require(role.get('passed') is True, 'Role audit failed')
    require(digest(lib_path(role['proof']))==role['sha256'], 'Role proof hash mismatch')
    roleproof = read(lib_path(role['proof']))
    require(roleproof.get('integration_sha256')==digest(lib/'validation/integration.json'), 'Role audit binds another integration')
    require(roleproof.get('compile_commands_sha256')==digest(build/'compile_commands.json'), 'Role compile commands changed')
    require(roleproof.get('production_cpp_compiled_once') is True and roleproof.get('relocated_role_consumers_passed') is True, 'Role/compile-once gates missing')
    installed = read(evidence/'installed-audit.json')
    require(all(installed.get(k) is True for k in ('header_set_matches','compiled_mangles_matched','provider_sdk_matches')), 'Installed-role gates missing')
    supplemental={}
    for item in review.get('supplemental_reproofs',[]):
        proofpath=repo_path(item['path']); proof=read(proofpath)
        require(proof.get('integration',{}).get('sha256')==digest(lib/'validation/integration.json'),'Supplemental reproof stale integration')
        producer=repo_path(item['producer'])
        if item['kind']=='bounded_native_reproof':
            require(proof.get('passed') is True,'Supplemental native reproof failed')
            require(proof.get('producer',{}).get('path')==item['producer'] and proof['producer']['sha256']==digest(producer),'Supplemental native producer mismatch')
            key=(proof['original_elf_sha256'],proof['mangled'])
        elif item['kind']=='worker_pending_proof':
            require(proof.get('cpp_differential_passed') is True and proof.get('mangling_namespace_checked') is True,'Supplemental source-port proof failed')
            require(proof.get('producer_sha256')==digest(producer),'Supplemental worker producer mismatch')
            pending=proof['proposed_readiness']['pending'];require(len(pending)==1 and not proof['proposed_readiness']['ready'],'Supplemental scope differs')
            row=pending[0];key=(row['original_elf_sha256'],row['mangled'])
            require(row.get('portable_ready') is False and row.get('cpp_compiled') is True and row.get('mangling_namespace_checked') is True,'Supplemental pending flags invalid')
        else:raise ValueError('Unreviewed supplemental proof type')
        require(key==(item['original_elf_sha256'],item['mangled']) and key in expected,'Supplemental reproof outside preserved scope')
        for name,h in proof['sources'].items():require(digest(lib_path(name))==h,'Supplemental source changed')
        require(repository_sources_match(lib,proof,cache),'Supplemental provider source changed')
        for name,h in proof.get('binary_bindings',{}).items():require(digest(repo_path(name))==h,'Supplemental binary changed')
        supplemental[key]={'path':str(proofpath.relative_to(lib)),'sha256':digest(proofpath),'scope':'Fresh bounded reproof; preserved prior classification/domain, no declaration/ABI/hardware promotion'}
    bindings = {}; coverage = {}
    for group in plan['groups']:
        name = group['test_name']; require(name in passed and name in test_by_name, 'Mapped replay missing: '+name)
        actual = test_by_name[name]
        require(actual['command']==group['recorded_current_canonical_argv'], 'Replay argv changed; review fresh mapping: '+name)
        bindings[name] = actual
        for item in group['identities']:
            coverage.setdefault((item['original_elf_sha256'],item['mangled']), []).append(name)
    require(set(expected)==set(coverage), 'Identity test coverage differs from reviewed exact cohort')
    # Canonical tools remain imports for unchanged global gates; local visibility MUST win.
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import visibility
    require(Path(visibility.__file__).resolve()==Path(__file__).with_name('visibility.py').resolve(),'Wrong visibility producer imported')
    archives,native_cache,visibility_audit=visibility.audit_visibility(root,lib,expected,build,digest,read,repo_path(a.installed_prefix),a.local_symbol_receipts)
    rows = {'ready':[], 'pending':[]}; functions = {'ready':[], 'pending':[]}; source_projections = {}
    selected = read_selected_records(adapter, lib, expected, audit['registry_guard'])
    for status in ('ready','pending'):
        for entry in selected[status]:
            key = (entry['original_elf_sha256'],entry['mangled'])
            old = expected[key]; require(old['status']==status, 'Prior classification changed')
            for field,value in old['proofs'].items():
                require(entry.get(field)==value, 'Prior proof binding changed')
            previous = {}
            for field in ('validation','behavior_validation'):
                if entry.get(field):
                    require(digest(resolve_prior_proof(root, lib, entry[field]))==entry[field+'_sha256'], 'Prior proof bytes changed')
                    previous[field] = {'path':entry[field], 'sha256':entry[field+'_sha256']}
            if status=='ready':
                require(entry.get('portable_ready') is True and proof_covers(read(resolve_prior_proof(root, lib, entry['validation'])),entry), 'Prior ready proof scope invalid')
            require(repository_sources_match(lib,entry,cache), 'Pinned provider dependency changed')
            sources, changes = project_current_sources(entry, source_projections, digest, lib_path, owned, transitions, fmt['files'])
            native=copy.deepcopy(native_cache[key])
            row=dict(entry); domain=entry.get('domain') or entry.get('validation_domain'); require(isinstance(domain,str) and domain.strip(),'Prior bounded domain absent')
            row.update(sources=sources, previous_validation=previous.get('validation'), previous_behavior_validation=previous.get('behavior_validation'))
            if key in supplemental:row['supplemental_current_reproof']=supplemental[key]
            functions[status].append({'original_elf_sha256':key[0],'mangled':key[1],'prior_domain':domain,'prior_evidence':previous,'sources':sources,'repository_sources':entry.get('repository_sources',{}),'changes':changes,'canonical_tests':coverage[key],'native_range_verification':native,'classification_change':False})
            rows[status].append(row)
    require({status:len(rows[status]) for status in ('ready','pending')}==review['expected_statuses'],'Reviewed prior classification preservation failed')
    integration_preflight.verify_snapshot(lib,frozen); cache.unchanged()
    common={'version':1,'passed':True,'cpp_compiled':True,'compiled_mangled_names_matched':True,'mangling_namespace_checked':True,'active_source_replay_passed':True,'classification_change':False,'new_native_execution_claimed':False,'native_behavior_credit_added':False,'new_reconstructed_elf_identities':0,'hardware_verified':False,'original_arm_abi_verified':False,'scope':'Fresh current portable regression compatibility only; prior native/provider domains, declaration uncertainties and classifications retained without new native execution credit.','producer':{'path':str(Path(__file__).resolve().relative_to(root)),'sha256':digest(Path(__file__))},'canonical_integration_sha256':digest(lib/'validation/integration.json'),'formatting_sha256':digest(lib/'validation/formatting.json'),'formatter_version':fmt['formatter'],'full_linux_completion':{'path':str((evidence/'COMPLETED.json').relative_to(root)),'sha256':digest(evidence/'COMPLETED.json')},'canonical_tests':bindings,'archives':archives,'archive_visibility_audit':visibility_audit,'visibility_checker':{'path':str(Path(__file__).with_name('visibility.py').resolve().relative_to(root)),'sha256':digest(Path(__file__).with_name('visibility.py'))},'input_review_sha256':digest(review_path),'input_audit_sha256':digest(audit_path),'input_plan_sha256':digest(plan_path),'registry_guard':audit['registry_guard'],'replay_evidence':{**{str((evidence/n).relative_to(root)):digest(evidence/n) for n in ('inventory.log','commands.json','installed-audit.json','role-audit.log')},str(repo_path(integration['test_log']).relative_to(root)):digest(repo_path(integration['test_log']))},'completion_mode':completed.get('mode'),'effective_completion_commands':effective_commands,'phase_chain_inputs':phase_inputs,'inherited_phase_provenance':inherited_phases,'test_union':completed.get('test_union'),'owned_change_scope':sorted(owned),'explicit_transition_manifest':({'path':str(repo_path(a.transitions).relative_to(root)),'sha256':digest(repo_path(a.transitions))} if a.transitions else None)}
    cache.unchanged()
    require_current_guard(adapter, lib, audit['registry_guard'])
    out.mkdir(parents=True,exist_ok=False)
    for status in ('ready','pending'):
        proof=dict(common, portable_ready=status=='ready', functions=functions[status])
        if status=='ready':proof['cpp_differential_passed']=True
        proofpath=out/(status+'-compatibility-proof.json'); proofpath.write_text(json.dumps(compact_document(proof),separators=(',',':'))+'\n'); proofsha=hashlib.sha256(proofpath.read_bytes()).hexdigest()
        for row in rows[status]:row.update(validation=str(proofpath.relative_to(lib)),validation_sha256=proofsha)
        (out/(status+'.fragment.json')).write_text(json.dumps(compact_document({'kind':'reviewed-cohort-existing-portable-compatibility','classification_change':False,'functions':rows[status]}),separators=(',',':'))+'\n')
    cache.unchanged(); integration_preflight.verify_snapshot(lib,frozen)
    receipt={'passed':True,'registry_guard':audit['registry_guard'],'ready':len(rows['ready']),'pending':len(rows['pending']),'readiness_admitted':False,'files':{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in out.iterdir() if x.is_file()}}
    (out/'COMPLETED.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'output':str(out),'ready':len(rows['ready']),'pending':len(rows['pending']),'readiness_admitted':False,'native_execution_claimed':False}))

if __name__=='__main__':
    main()
