"""Assemble five reviewed Mixer destructor candidates after actual full integration or a verified complete test union.
No reconstruction, native execution, inferred classification or registry admission.
Maintained metadata-only admission tooling outside the frozen UC source capture.
--help is read-only; outputs bind this entrypoint and shared validator hashes.
"""
import argparse
import datetime
import hashlib
import io
import json
import re
import shlex
import sys
from pathlib import Path

if not __debug__:
    raise RuntimeError('Assembler requires active Python assertions')
R = next(p for p in Path(__file__).resolve().parents if (p/'uc-library/tools/recovery/canonical_compile_bindings.py').is_file())
L = R/'uc-library'
sys.dont_write_bytecode = True
sys.path.insert(0, str(L/'tools/recovery'))
import canonical_compile_bindings as canonical
from elftools.elf.elffile import ELFFile
from local_symbol_evidence.mixer_local_binding import EXACT, ELF, OWNER, NATIVE_GLOBAL, verify
from local_symbol_evidence.prepare_mixer_local5 import assertions_explicitly_enabled
from local_symbol_evidence.adapter import verify as finite_verify, EXACT as UPGRADE_EXACT
from source_map_fragments import compact_document
from reviewed_phase_chain import completion_commands, inherited_phase_provenance


def read(p):
    return json.loads(Path(p).read_text())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def review_entries(review, originals):
    assert review['reviewed'] is True and review['expected_suites'] > 0
    rows = {x['mangled']: x for x in review['records']}
    assert len(rows) == len(review['records']) == 5 and set(rows) == EXACT
    for n, row in rows.items():
        assert row['original_elf_sha256'] == ELF
        assert row['classification'] in ('ready', 'pending')
        assert row['exact_entry_reviewed'] is True and row['declaration_reviewed'] is True
        assert row['validation_domain'] and row['limitations']
        assert row['native_equivalence_claimed'] is False
        assert row['visibility_route'] == ('originalGLOBAL_to_portableLOCAL_source_port' if n in NATIVE_GLOBAL else 'originalLOCAL_to_portableLOCAL')
        assert row['typed_receiver_and_argument_provenance'] and row['lifecycle_review']
        assert row['review_evidence'], 'Root review must bind actual evidence, not only booleans'
        if row['classification'] == 'pending':
            assert row['declaration_uncertainties']
        else:
            assert not row['declaration_uncertainties'], 'Unresolved declaration cannot be silently promoted'
        assert originals[n]['original_binding'] == ('STB_GLOBAL' if n in NATIVE_GLOBAL else 'STB_LOCAL')
    return rows


def integration_runs(root, evidence, done, integration, review, labels, bind):
    """Use the maintained strict verifier; retain failed-run facts and actual phases."""
    if done.get('test_result_mode') != 'bounded_failed_test_resume':
        names = {x['name'] for x in read(evidence/'inventory.log')['tests']}
        passed = set(re.findall(r'Test\s+#\d+:\s+(\S+)\s+\.{2,}\s+Passed', bind(evidence/'tests.log').read_text()))
        assert names <= passed
        return {'full': dict(phase=labels['tests'], detail=evidence/'LastTest-preserved.log', log=evidence/'tests.log')}, {}, dict(mode='actual_successful_full_ctest', completion=review['integration_completion'])
    import linux15_guard_resume as resume
    assert review['expected_suites'] == 2107
    checked = resume.verify_union(root, done['test_union'])
    document = resume.load(root, done['test_union'])
    executed = resume.load(root, document['review'])
    assert resume.expected_run_suites(executed) == checked['test_suites'] == 2107
    assert integration['test_result_mode'] == 'bounded_failed_test_resume'
    assert integration['test_union'] == done['test_union'] and integration['files'] == checked['files']
    assert resume.inventory(resume.load(root, executed['current_inventory'])) == resume.inventory(read(evidence/'inventory.log'))
    def load(ref):
        path = bind(ref['path'], ref['sha256'])
        return read(path)
    original = {x['label']:x for x in load(executed['original_commands'])}
    retry = load(executed['retry_commands'])
    assert original['tests']['returncode'] != 0 and len(retry) == 1 and retry[0]['returncode'] == 0
    def run(phase, log, detail):
        return dict(phase=phase, log=bind(log['path'],log['sha256']), detail=bind(detail['path'],detail['sha256']))
    runs = {'original':run(original['tests'],executed['original_tests'],executed['original_last_test_log']),
            'retry':run(retry[0],executed['retry_tests'],retry[0]['last_test_log'])}
    if 'partial_retry' in executed:
        partial = executed['partial_retry']
        phases = [x for x in load(partial['commands']) if x['label']=='tests']
        assert len(phases)==1 and phases[0]['returncode'] != 0
        runs['partial_retry']=run(phases[0],partial['tests'],partial['last_test_log'])
    selected = {x['name']:x for x in checked['selection']}
    assert len(selected)==2107 and set(selected)==set(resume.inventory(read(evidence/'inventory.log')))
    # Bind exact path/sha256 references, including archived historical producers.
    # Historical source_changes/current_sha256 pairs are transition metadata, not
    # current producer claims; the maintained verifier checks that history.
    # The strict verifier interprets their provenance; binding does not relabel execution.
    def references(value):
        if isinstance(value,dict):
            if isinstance(value.get('path'),str) and isinstance(value.get('sha256'),str): bind(value['path'],value['sha256'])
            for item in value.values(): references(item)
        elif isinstance(value,list):
            for item in value: references(item)
    references(document); references(executed); bind(done['test_union']['path'],done['test_union']['sha256'])
    return runs,selected,dict(mode='verified_complete_test_union',completion=review['integration_completion'],test_union=done['test_union'],approved_review=document['approved_review'],executed_review=document['review'],scope='Actual selected passed blocks from original full run and bounded retries; failed runs remain failed.')


def captured_test(name, inventory, runs, selection, bind):
    assert name in inventory
    if selection: assert set(selection)==set(inventory)
    selected = selection[name] if selection else {'run':'full','command':inventory[name]['command']}
    assert selected['command']==inventory[name]['command']
    run = runs[selected['run']]
    text = bind(run['detail']).read_text()
    blocks = [x for x in re.split(r'(?m)(?=^\d+/\d+ Testing: )',text) if re.match(r'^\d+/\d+ Testing: '+re.escape(name)+r'\n',x)]
    assert len(blocks)==1 and 'Test Passed.' in blocks[0] and 'Test Failed.' not in blocks[0]
    argv=shlex.split(next(x[len('Command: '):] for x in blocks[0].splitlines() if x.startswith('Command: ')))
    assert argv==inventory[name]['command']
    bind(run['log'])
    return blocks[0],run['phase'],selected['run']






def mixer_provider(root, bundle, bind):
    manifest=read(bind(bundle/'FINITE-LOCAL-PROVIDERS.json'))
    assert manifest['version']==1 and manifest['scope']=='explicit-disjoint-local-providers'
    provider=manifest['providers']['mixer_local5'];m=(root/provider['bundle']).resolve()
    assert m.is_relative_to(bundle) and m!=bundle
    result_path=bind(provider['receipt']['path'],provider['receipt']['sha256'])
    assert result_path==m/'RESULT.json'
    result=read(result_path);actual=m
    if 'metadata_successor' in result:
        metadata=result['metadata_successor'];original_path=bind(metadata['original_result']['path'],metadata['original_result']['sha256']);original=read(original_path)
        ledger=read(bind(metadata['current_actual_ledger']['path'],metadata['current_actual_ledger']['sha256']))
        prefix_path=bind(metadata['recovered_prefix']['path'],metadata['recovered_prefix']['sha256']);prefix=read(prefix_path)
        count=metadata['actual_prefix_length'];assert count==6 and prefix==ledger[:count]
        assert prefix_path.read_text()==json.dumps(ledger[:count],indent=2)+'\n'
        assert metadata['new_execution_claimed'] is False and metadata['original_producer_identity_retained'] is True
        assert metadata['method'] and metadata['reason']
        old_bindings=dict(original['bindings']);key=metadata['current_actual_ledger']['path'];assert old_bindings.pop(key)==metadata['recovered_prefix']['sha256']
        expected=dict(original);expected['bindings']={**old_bindings,metadata['recovered_prefix']['path']:metadata['recovered_prefix']['sha256']};expected['metadata_successor']=metadata
        assert result==expected,'Only exact ledger binding relocation and explicit metadata allowed'
        actual=original_path.parent
        assert actual.is_relative_to(bundle) and actual!=m
    return m,actual,result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('integration-evidence', 'installed-prefix', 'local-role-bundle', 'entry-review', 'historical-handoff', 'output'):
        p.add_argument('--'+key, type=Path, required=True)
    p.add_argument('--build', type=Path, default=R/'temp/core-upstream/root-integration-01')
    a = p.parse_args()
    E, I, U, B, out = (x.resolve() for x in (a.integration_evidence, a.installed_prefix, a.local_role_bundle, a.build, a.output))
    assert E.is_relative_to(R/'evidence/recovery') and U.is_relative_to(R/'evidence/recovery')
    assert I.is_relative_to(R/'temp') and B.is_relative_to(R/'temp')
    assert out.is_relative_to(L/'validation') and not out.exists()
    inputs = {}
    def bind(path, expected=None):
        path = Path(path); path = path if path.is_absolute() else R/path
        path = path.resolve(); actual = sha(path)
        assert expected is None or actual == expected, str(path)
        inputs[str(path)] = actual
        return path
    def bound(ref):
        return bind(ref['path'], ref['sha256'])
    review = read(bind(a.entry_review)); handoff = read(bind(a.historical_handoff))
    assert sha(a.historical_handoff) == review['historical_handoff']['sha256']
    assert bound(review['historical_handoff']) == a.historical_handoff.resolve()
    assert handoff['reconstruction_handoff'] is False and handoff['readiness_admitted'] is False
    assert {x['mangled'] for x in handoff['originals']} == EXACT
    # Completion checked before any build object/archive access.
    done = read(bound(review['integration_completion']))
    assert bound(review['integration_completion']) == E/'COMPLETED.json'
    assert done['passed'] is True and done['platform'] == 'linux' and done['test_suites'] == review['expected_suites']
    union_mode = done.get('test_result_mode') == 'bounded_failed_test_resume'
    commands = completion_commands(R,E,done,bind); assert all(x['returncode'] == 0 for x in commands)
    labels = {x['label']: x for x in commands}; assert len(labels) == len(commands)
    assert {'inventory','archive-bindings','tests','seal','install','local-symbol-role','local-symbol-mixer-role','local-symbol-provider-manifest','role-audit','installed-audit'} <= set(labels)
    assert '--force-fresh-role' in labels['local-symbol-role']['argv']
    if done.get('mode') != 'reviewed_phase_chain_successor': assert bound(done['producer']) == L/'tools/recovery'/('linux15_guard_resume.py' if union_mode else 'validate_linux_integration.py')
    if not union_mode: assert {'configure','capture','build'} <= set(labels)
    assert Path(labels['install']['argv'][labels['install']['argv'].index('--prefix')+1]).resolve() == I
    integration = read(bind(L/'validation/integration.json'))
    assert integration == read(bind(L/'validation/integration-linux.json')) == read(bind(E/'validation.json'))
    assert integration['ctest_passed'] is True and integration['test_suites'] == review['expected_suites']
    if not union_mode: assert bind(integration['test_log'], integration['test_log_sha256']) == E/'tests.log'
    runs, selection, provenance = integration_runs(R, E, done, integration, review, labels, bind)
    inherited = inherited_phase_provenance(R, E, done, labels, bind)
    if inherited: provenance['phase_provenance'] = inherited
    for document in (read(bind(E/'source-snapshot.json')), integration['files']):
        for name, digest in document.items(): bind(L/name, digest)
    formatting = read(bind(L/'validation/formatting.json')); assert formatting['format_check_passed'] is True
    for name, digest in formatting['files'].items(): bind(L/name, digest)
    assert formatting.get('formatter') or formatting.get('clang_format_version') or formatting.get('version'), 'Formatter version/provenance required'
    archive = read(bind(E/'archive-bindings.json')); assert archive['passed'] is True and not archive['errors']
    for row in archive['files']: bind(row['path'], row['actual_sha256'])
    installed = read(bind(E/'installed-audit.json')); assert all(installed[k] is True for k in ('header_set_matches','compiled_mangles_matched','provider_sdk_matches'))
    role_ref = json.loads(bind(E/'role-audit.log').read_text().splitlines()[-1]); assert role_ref['passed'] is True
    role = read(bind(L/role_ref['proof'], role_ref['sha256']))
    assert role['production_cpp_compiled_once'] is True and role['relocated_role_consumers_passed'] is True
    assert role['integration_sha256'] == sha(L/'validation/integration.json') and role['compile_commands_sha256'] == sha(B/'compile_commands.json')
    inventory = {x['name']: x for x in read(bind(E/'inventory.log'))['tests']}; assert len(inventory) == review['expected_suites']
    test = 'mixerbase_exact_variants'
    block, phase, actual_run = captured_test(test, inventory, runs, selection, bind)
    blocks = [block]
    actual_argv = shlex.split(next(x[9:] for x in blocks[0].splitlines() if x.startswith('Command: ')))
    assert actual_argv == inventory[test]['command']
    # Bind the actual canonical test's emitted evidence path, never newest-file guessing.
    evidence_paths = re.findall(r'(?m)^Evidence: (.+)$', blocks[0])
    assert len(evidence_paths) == 1
    current_path = Path(evidence_paths[0].strip())/'RESULT.json'
    current_path = bind(current_path); current = read(current_path)
    start = datetime.datetime.fromisoformat(phase['start_utc']).timestamp()
    end = datetime.datetime.fromisoformat(phase['end_utc']).timestamp() if phase.get('end_utc') else start + phase['wall_seconds']
    assert end >= start
    assert start <= current_path.stat().st_mtime <= end
    assert current['result'] == 'PASS'
    for path, digest in current['input_sha256'].items(): bind(path, digest)
    fresh_native = [x for x in current['native_variants'] if x['mangled'] in EXACT]
    fresh_host = [x for x in current['host_variants'] if x['mangled'] in EXACT]
    assert len(fresh_native) == 20 and len(fresh_host) == 5
    assert {x['mangled'] for x in fresh_native} == {x['mangled'] for x in fresh_host} == EXACT
    for row in fresh_host:
        assert row['result']['target_executed'] is True
        deleting = int(row['mangled'].endswith('D0Ev'))
        assert row['result']['delete_during_variant'] == deleting
        observations = [x for x in fresh_native if x['mangled'] == row['mangled']]
        assert len(observations) == 4 and all(x['real_free_during_variant'] == deleting for x in observations)
    table = read(B/'compile_commands.json')
    host_entries = [x for x in table if x['file'].endswith('/mixerbase_exact_variants/Host.cpp')]
    assert len(host_entries) == 1 and assertions_explicitly_enabled(canonical.arguments(host_entries[0]))
    groups = {k:set(v.split()) for k,v in re.findall(r'set\(PRESONUS_(common|cs18|rm)_SOURCES\s*\n(.*?)\n\)', bind(L/'cmake/ProductionSourceGroups.cmake').read_text(), re.S)}
    M, actual_mixer_bundle, provider_result = mixer_provider(R,U,bind)
    for target in ('presonus_uc','presonus_rm_components'):
        verify(R,B,I,target,EXACT,groups,None,M)
        finite_verify(R,B,I,target,EXACT if target.endswith('rm_components') else UPGRADE_EXACT|EXACT,groups,None,U)
    result = read(bind(M/'RESULT.json')); originals = {x['mangled']:x for x in result['originals']}
    entries = review_entries(review, originals)
    for target, label, file in ((U,'local-symbol-role','ADAPTER-RECEIPT.json'),(M,'local-symbol-mixer-role','RESULT.json')):
        actual_target = actual_mixer_bundle if label == 'local-symbol-mixer-role' else target
        assert Path(labels[label]['argv'][labels[label]['argv'].index('--out')+1]).resolve() == actual_target
        receipt = read(bind(target/file)); bound(receipt['producer']); bound(receipt['policy'])
        if label == 'local-symbol-role': assert receipt['route'] == 'fresh-exact3-installed-role' and receipt['new_role_execution_claimed'] is True
    role_commands = bound(result['commands'])
    for c in read(role_commands): bound(c['log'])
    for path,digest in result['bindings'].items(): bind(path,digest)
    for reference in result['historical_native']: bound(reference)
    native = read(bind(L/'tests/recovery/mixer_local5/native-observations.json')); bound(native['origin']); bound(native['historical_handoff'])
    assert len(native['native_variants']) == 20 and {x['mangled'] for x in native['native_variants']} == EXACT
    assert fresh_native == native['native_variants'], 'Original native observation drift requires review'
    # ELF identities/ranges verified independently, retaining original binding.
    ranges = []
    for n,t in originals.items():
        z=t['native_range']; raw=bind(z['path'],ELF).read_bytes(); elf=ELFFile(io.BytesIO(raw)); found=elf.get_section_by_name('.symtab').get_symbol_by_name(n); assert len(found)==1
        symbol=found[0];sec=elf.get_section(symbol['st_shndx']);offset=sec['sh_offset']+symbol['st_value']-sec['sh_addr']
        assert (symbol['st_value'],symbol['st_size'],symbol['st_info']['bind'],sec.name,offset)==(z['address'],z['size'],t['original_binding'],z['section'],z['file_offset'])
        assert hashlib.sha256(raw[offset:offset+z['size']]).hexdigest()==z['range_sha256']
        ranges.append(dict(original=t,actual_range_verified=True))
    obj=bound(result['production_object']); functions=[];bindings=[]
    for n,t in originals.items():
        er=entries[n]
        for reference in er['review_evidence']: bound(reference)
        role=next(x for x in result['roles'] if x['target']=='presonus_rm_components')
        product=next(x for x in role['products'] if x['probe']=='Replay');exe=bound(product['executable'])
        binding=canonical.bind(R,obj,OWNER)
        # Installed probes have explicit actual argv/map/member receipts, not a
        # CMake executable link.txt. Keep that proof distinct from TU bindings.
        for path,digest in binding['files'].items(): bind(path,digest)
        for item in binding['objects']:
            bind(item['object']['path'],item['object']['sha256']);dep=bind(item['depfile']['path'],item['depfile']['sha256'])
            for path in canonical.make_dependencies(dep,Path(item['compile_entry']['directory']),R/item['object']['path'],target_directory=B):bind(path)
        for role in result['roles']:
            for product in role['products']:
                for key in ('source','object','executable','map'):bound(product[key])
                for path,digest in product['dependencies'].items():bind(path,digest)
        compile_calls=[c for c in read(role_commands) if '-c' in c['argv']]
        assert len(compile_calls)==4 and all(assertions_explicitly_enabled(c['argv']) for c in compile_calls)
        for src in ('Replay.cpp','QueueReplay.cpp'):
            text=bind(L/'tests/recovery/mixer_local5'/src).read_text();assert '#ifdef NDEBUG' in text and '#error' in text
        sources={p.removeprefix('uc-library/'):h for p,h in binding['files'].items() if p.startswith('uc-library/')}
        repo_sources={p:h for p,h in binding['files'].items() if p.startswith('third_party/ccl-framework/core/')};assert repo_sources
        assert sources.get(OWNER.removeprefix('uc-library/')) == formatting['files'][OWNER.removeprefix('uc-library/')]
        sources['cmake/ProductionSourceGroups.cmake']=sha(L/'cmake/ProductionSourceGroups.cmake')
        functions.append(dict(original_elf_sha256=ELF,mangled=n,original_address=t['native_range']['address'],original_size=t['native_range']['size'],cpp_compiled=True,mangling_namespace_checked=True,portable_ready=er['classification']=='ready',original_function_verified=False,hardware_verified=False,domain=er['validation_domain'],validation_domain=er['validation_domain'],limitations=er['limitations'],declaration_uncertainties=er['declaration_uncertainties'],sources=sources,repository_sources=repo_sources,canonical_tests=[test],transition='new',original_binding=t['original_binding'],visibility_route=er['visibility_route'],original_export_equivalence=False))
        bindings.append(dict(mangled=n,canonical_binding=binding,installed_proof=dict(path=str((M/'RESULT.json').relative_to(R)),sha256=sha(M/'RESULT.json')),entry_review=er))
    for path in (Path(__file__),a.entry_review,a.historical_handoff):bind(path)
    for path,digest in inputs.items():assert sha(path)==digest,'Input changed during assembly'
    out.mkdir();proof_path=out/'proof.json'
    for f in functions:f['validation']=str(proof_path.relative_to(L))
    proof=dict(version=1,cpp_compiled=True,cpp_differential_passed=True,compiled_mangled_names_matched=True,mangling_namespace_checked=True,functions=functions,canonical_bindings=bindings,original_range_bindings=ranges,evidence_bindings=inputs,canonical_integration_sha256=sha(L/'validation/integration.json'),new_native_execution_claimed=True,assembler_executed_native=False,actual_ctest_receipt=dict(path=str(current_path.relative_to(R)),sha256=sha(current_path),run=actual_run),test_result_provenance=provenance,hardware_verified=False,original_arm_abi_verified=False,original_export_equivalence=False,scope='Five reviewed existing portable local-class destructor identities only; native observations retained independently; exact nativeLOCAL2 and explicit originalGLOBAL3 to portableLOCAL source adaptation. Complete verified CTest coverage plus actual installed UC/RM entries and real queue D0 lifecycle; bounded fixtures only.')
    # Deduplicate the shared compile closure before writing proof.
    payloads={}
    for row in bindings:
        payload=row.pop('canonical_binding');key=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest();payloads[key]=payload;row['canonical_binding_ref']=key
    proof['canonical_binding_payloads']=payloads;proof_path.write_text(json.dumps(compact_document(proof),indent=2)+'\n')
    for f in functions:f['validation_sha256']=sha(proof_path)
    for name,ready in [('new-ready',True),('new-pending',False)]:
        (out/(name+'.fragment.json')).write_text(json.dumps(compact_document(dict(functions=[f for f in functions if f['portable_ready']==ready])),indent=2)+'\n')
    print(json.dumps(dict(prepared=True,exact_candidates=5,ready=sum(f['portable_ready'] for f in functions),admitted=False,output=str(out))))

if __name__ == '__main__':
    main()
