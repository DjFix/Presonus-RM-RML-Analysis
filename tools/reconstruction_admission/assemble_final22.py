"""Exact22 metadata assembler: fresh full2114 only; explicit Root classifications.
Never builds, replays native code, writes production sources or admits SQLite.
"""
import argparse
import datetime
import hashlib
import io
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError('Assembler requires active Python assertions')
from assemble_next24 import actual_entry_domain, canonical, compact_document, symbols
from elftools.elf.elffile import ELFFile
from local_symbol_evidence.adapter import verify as finite_verify, EXACT as UPGRADE_EXACT, MIXER_EXACT

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / 'uc-library'
BUILD = ROOT / 'temp/core-upstream/root-integration-01'
EXPECTED_SUITES = 2114
REQUIRED_PHASES = {'configure', 'capture', 'build', 'inventory', 'archive-bindings', 'tests', 'seal', 'install',
                   'local-symbol-role', 'local-symbol-mixer-role', 'local-symbol-provider-manifest', 'role-audit', 'installed-audit'}


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require_fresh_completion(done, expected=EXPECTED_SUITES):
    assert type(expected) is int and expected == EXPECTED_SUITES, 'Exact fresh2114 scope required'
    assert done['passed'] is True and done['platform'] == 'linux' and done['test_suites'] == expected
    assert not any(key in done for key in ('test_union', 'phase_chain', 'mode', 'test_result_mode')), 'No union, inherited phases or successor completion'
    assert done['producer']['path'] == 'uc-library/tools/recovery/validate_linux_integration.py'
    commands = done['commands']
    labels = {row['label']: row for row in commands}
    assert len(labels) == len(commands) and REQUIRED_PHASES <= labels.keys()
    assert all(row['returncode'] == 0 for row in commands), 'Every actual phase must succeed'
    assert '--force-fresh-role' in labels['local-symbol-role']['argv'], 'UpgradeTask3 must run fresh installed roles'
    assert '--barrier-released' in labels['local-symbol-role']['argv'] and '--barrier-released' in labels['local-symbol-mixer-role']['argv']
    argv = labels['tests']['argv']
    forbidden = ('-R', '-E', '-I', '-L', '-LE', '--tests-regex', '--exclude-regex', '--tests-information', '--label-regex', '--exclude-label-regex', '--rerun-failed')
    assert not any(token == flag or token.startswith(flag + '=') or (flag in ('-R', '-E', '-I', '-L', '-LE') and token.startswith(flag)) for token in argv for flag in forbidden), 'Full CTest cannot be filtered'
    assert '--test-dir' in argv and '--output-on-failure' in argv
    order = [row['label'] for row in commands]
    required_order = ['configure', 'capture', 'build', 'inventory', 'archive-bindings', 'tests', 'seal', 'install', 'local-symbol-role', 'local-symbol-mixer-role', 'local-symbol-provider-manifest', 'role-audit', 'installed-audit']
    assert [order.index(name) for name in required_order] == sorted(order.index(name) for name in required_order), 'Actual fresh phase order required'
    return labels


def validate_entry(entry):
    for flag in ('exact_entry_reviewed', 'declaration_reviewed', 'source_port_reviewed', 'behavior_reviewed', 'route_reviewed', 'handoff_note_scope_reviewed'):
        assert entry.get(flag) is True, flag
    actual_entry_domain(entry)
    assert entry['native_equivalence_claimed'] is False
    assert entry['classification'] in ('ready', 'pending')
    reasons = entry['pending_reasons']
    assert isinstance(reasons, list) and len(reasons) == len(set(reasons))
    assert set(reasons) <= {'return_type_unresolved', 'behavior_mismatch'}
    name = entry.get('mangled', '')
    if re.search(r'[CD][012]E', name):
        assert 'return_type_unresolved' not in reasons, 'Constructors/destructors have no return declaration'
    if name in ('_ZN8Presonus2UC20NetworkClientManagerC1Ev', '_ZN8Presonus2UC20NetworkClientManagerC2Ev'):
        assert entry['classification'] == 'pending' and 'behavior_mismatch' in reasons and entry.get('provider_initialization_review'), 'Tagged local listener does not prove original default constructor/provider initialization'
    uncertainties = entry['declaration_uncertainties']
    differences = entry['native_behavior_differences']
    assert isinstance(uncertainties, list) and isinstance(differences, list)
    assert all(isinstance(x, str) and x.strip() for x in uncertainties + differences)
    assert entry['typed_receiver_and_argument_provenance'] and entry['actual_lifecycle_or_behavior_domain']
    assert isinstance(entry['handoff_note_scope_review'], str) and entry['handoff_note_scope_review'].strip(), 'Exact handoff note scope needs per-entry review'
    if entry['classification'] == 'ready':
        assert not reasons and not uncertainties, 'Unresolved declarations cannot become ready'
        if differences:
            assert entry.get('bounded_adaptation_reviewed') is True
    else:
        assert reasons, 'Pending requires an explicit reviewed reason'
        if 'return_type_unresolved' in reasons:
            assert uncertainties, 'Return uncertainty needs concrete original-declaration limitation'
        if 'behavior_mismatch' in reasons:
            assert differences and entry.get('behavior_mismatch_review'), 'Behavior mismatch must remain separate from return uncertainty'
        assert not uncertainties or 'return_type_unresolved' in reasons
    assert isinstance(entry['limitations'], list) and entry['limitations'] and all(isinstance(x, str) and x.strip() for x in entry['limitations'])
    assert entry['evidence'] and entry['native_expected'] and entry['native_expected_provenance']
    assert entry['route']['kind'] in ('direct_transfer', 'direct_alias_transfer', 'typed_vtable_slot', 'checked_canonical_replay')
    return entry['classification']


def validate_network_pair(source, production, observation):
    """Pure structural guard; original production bytes must never be labelled executed."""
    prod = production['objects']
    obs = observation['objects']
    assert len(prod) == len(obs) == 1 and prod[0]['source'] == obs[0]['source'] == source
    pp, op = prod[0]['object']['path'], obs[0]['object']['path']
    expected = 'presonus_common_objects.dir' if source.endswith('/UC/NetworkClientManager.cpp') else 'presonus_cs18_objects.dir'
    assert expected in Path(pp).parts and 'network_lifecycle10_observation.dir' in Path(op).parts and pp != op
    assert not production.get('link'), 'Canonical Network production object has no observed executable route'
    link = observation['link']
    tokens = link['argv']
    actual = {(Path(token) if Path(token).is_absolute() else BUILD / token).resolve() for token in tokens if token.endswith('.o')}
    assert (ROOT / op).resolve() in actual, 'Observed object must be an actual direct link input'
    assert (ROOT / pp).resolve() not in actual and not any(pp in token for token in tokens), 'Cannot claim canonical production object executed'
    return dict(canonical_production_executed=False, instrumented_observation_executed=True)


def test_executable_routes(executable, blocks, family):
    primary, supplementary = [], {}
    for name, block in blocks.items():
        if str(executable) in block['argv']:
            primary.append(name)
            continue
        assert family == 'storage7' and name == 'storage7_providers', 'Unassigned supplementary executable route'
        argv = block['argv']
        assert argv.count('--executable') == 1
        other = Path(argv[argv.index('--executable') + 1]).resolve()
        assert other == BUILD / 'storage_remaining602_replay', 'Exact actual storage provider binary required'
        supplementary[name] = other
    assert primary, 'Supplementary provider checks cannot replace actual original-entry execution'
    return primary, supplementary


def canonical_payload_equal(first, second):
    """Normalize only the documented set-derived installed-Core row order."""
    def normalized(payload):
        value = dict(payload)
        rows = value['installed_core_bindings']
        indexed = {row['installed_path']: row for row in rows}
        assert len(indexed) == len(rows), 'Duplicate installed Core path is not a harmless order change'
        value['installed_core_bindings'] = indexed
        return value
    return normalized(first) == normalized(second)


def validate_aggregate_custody(child_ref, child, acceptance, custody, load):
    """Only the historical storage6 accepted aggregate may cover its exact six children."""
    assert custody['kind'] == 'storage6_exact_child_aggregate'
    assert re.fullmatch(r'storage_remaining6_[1-6]02', child['task_id'])
    aggregate = load(custody['aggregate_handoff'])
    proof = load(custody['aggregate_proof'])
    assert aggregate['task_id'] == proof['task_id'] == acceptance['task_id'] == 'storage_remaining602_aggregate'
    assert acceptance['local_acceptance_passed'] is True and acceptance['readiness_admitted'] is False
    assert acceptance['handoff_sha256'] == custody['aggregate_handoff']['sha256']
    assert acceptance['checks'] and all(row['returncode'] == 0 for row in acceptance['checks'])
    assert len(aggregate['originals']) == proof['identity_count'] == 6 and proof['originals'] == aggregate['originals']
    assert proof['shared_checks_equal'] is True and proof['all_input_hashes_verified'] is True
    artifacts = [row for row in aggregate['artifacts'] if row['kind'] == 'per_identity_handoff']
    assert len(artifacts) == 6
    original_refs = [{'path': row['path'], 'sha256': row['sha256']} for row in artifacts]
    assert len({row['path'] for row in original_refs}) == len({row['sha256'] for row in original_refs}) == 6
    assert proof['per_identity_handoffs'] == original_refs, 'Aggregate proof must bind every exact child hash'
    aggregate_proofs = [row for row in aggregate['artifacts'] if row['kind'] == 'aggregate_proof']
    assert len(aggregate_proofs) == 1 and aggregate_proofs[0]['sha256'] == custody['aggregate_proof']['sha256']
    assert aggregate_proofs[0]['path'] == custody['aggregate_proof_original_path']
    provenance = load(custody['relocation_provenance'])
    members = custody['members']
    assert len(members) == 6 and [row['original_ref'] for row in members] == original_refs
    seen = []
    selected = 0
    for member in members:
        original_ref, preserved = member['original_ref'], member['preserved_ref']
        assert preserved['sha256'] == original_ref['sha256']
        mapped = [row for row in provenance if row['snapshot'] == member['provenance_snapshot'] and row['sha256'] == preserved['sha256']
                  and row['source'].endswith('/' + original_ref['path'])]
        assert len(mapped) == 1, 'Exact original-to-preserved child custody mapping required'
        bound_child = load(preserved)
        assert re.fullmatch(r'storage_remaining6_[1-6]02', bound_child['task_id']) and len(bound_child['originals']) == 1
        assert bound_child['checks'] == aggregate['checks'], 'Every accepted child must have exact actual shared check argv/timeouts'
        seen.extend(bound_child['originals'])
        if preserved == child_ref:
            assert bound_child == child
            selected += 1
    assert selected == 1 and len(child['originals']) == 1
    identity = lambda row: (row['elf_sha256'], row['mangled'], row['address'], row['size'], row['section'], row['role'], row['firmware'])
    assert len({identity(row) for row in seen}) == 6 and {identity(row) for row in seen} == {identity(row) for row in aggregate['originals']}, 'No missing, duplicated or extra original in aggregate custody'
    return {'kind': custody['kind'], 'accepted_aggregate': custody['aggregate_handoff'], 'exact_child': child_ref,
            'child_originals': child['originals'], 'aggregate_acceptance_only': True, 'new_acceptance_execution_claimed': False}


def external_toolchain_dependency_allowed(path):
    path = Path(path).resolve()
    include = Path('/usr/include')
    if path != include and path.is_relative_to(include):
        return True
    gcc = Path('/usr/lib/gcc')
    if path.is_relative_to(gcc):
        relative = path.relative_to(gcc).parts
        return len(relative) >= 4 and relative[2] == 'include'
    return False


def require_external_dependency(path, object_mtime_ns):
    path = Path(path).resolve()
    assert external_toolchain_dependency_allowed(path), 'Unreviewed external compiler dependency: ' + str(path)
    assert path.is_file(), 'External compiler dependency must be an actual file'
    assert path.stat().st_mtime_ns <= object_mtime_ns, 'Object older than external compiler dependency; rebuild required'
    return path


def phase_window(phase):
    start = datetime.datetime.fromisoformat(phase['start_utc']).timestamp()
    end = datetime.datetime.fromisoformat(phase['end_utc']).timestamp() if phase.get('end_utc') else start + phase['wall_seconds']
    assert end >= start
    return start, end


def captured_test(name, inventory, passed, last):
    assert name in inventory and name in passed
    blocks = [block for block in re.split(r'(?m)(?=^\d+/\d+ Testing: )', last)
              if re.match(r'^\d+/\d+ Testing: ' + re.escape(name) + r'\n', block)]
    assert len(blocks) == 1 and 'Test Passed.' in blocks[0] and 'Test Failed.' not in blocks[0]
    command = next(line[9:] for line in blocks[0].splitlines() if line.startswith('Command: '))
    argv = shlex.split(command)
    assert argv == inventory[name]['command'], 'Actual full-run argv differs from configured inventory'
    return dict(name=name, argv=argv, passed_block=blocks[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('plan', 'entry-review', 'integration-evidence', 'installed-prefix', 'local-role-bundle', 'output'):
        parser.add_argument('--' + key, type=Path, required=True)
    a = parser.parse_args()
    root = ROOT
    inputs = {}
    external_toolchain_inputs = {}

    def repository_path(value):
        path = Path(value)
        path = (path if path.is_absolute() else root / path).resolve()
        assert path.is_relative_to(root)
        return path

    def bind(value, expected=None):
        path = repository_path(value)
        sha = digest(path)
        assert expected is None or sha == expected, ('Stale input', path)
        previous = inputs.setdefault(str(path), sha)
        assert previous == sha, ('Input changed during assembly', path)
        return path

    def bind_compile_dependency(value, object_path):
        path = Path(value).resolve()
        if path.is_relative_to(root):
            return bind(path)
        path = require_external_dependency(path, object_path.stat().st_mtime_ns)
        sha = digest(path)
        previous = external_toolchain_inputs.setdefault(str(path), sha)
        assert previous == sha, ('External toolchain dependency changed during assembly', path)
        return path

    def reference(value):
        assert isinstance(value, dict) and set(value) >= {'path', 'sha256'}
        return bind(value['path'], value['sha256'])

    plan_path, review_path = bind(a.plan), bind(a.entry_review)
    plan, review = read(plan_path), read(review_path)
    assert plan['status'] == 'planning_only_unreviewed_no_readiness_or_SQL'
    assert plan['original15'] == 15 and plan['required_provider7'] == 7 and plan['provider7_counted_outside_original_denominator'] is True
    assert len(plan['entries']) == 22 and sum(x['cohort'] == 'original653' for x in plan['entries']) == 15
    assert review['reviewed'] is True and review['plan_sha256'] == digest(plan_path) and review['expected_suites'] == EXPECTED_SUITES
    entries = {(x['original_elf_sha256'], x['mangled']): x for x in review['records']}
    assert len(entries) == len(review['records']) == 22
    assert set(entries) == {(x['original']['elf_sha256'], x['original']['mangled']) for x in plan['entries']}
    for entry in entries.values():
        validate_entry(entry)
    # Gate original immutable queue and all handoff/Root acceptance custody before any build-artifact access.
    reference(plan['queue'])
    reference(plan['root_exact22_elf_role_evidence'])
    handoff_documents = {}
    for tag, family in plan['shared_handoffs'].items():
        handoff = read(reference(family['handoff']))
        acceptance = read(reference(family['local_acceptance']))
        assert acceptance['local_acceptance_passed'] is True and acceptance['readiness_admitted'] is False
        if acceptance['handoff_sha256'] == family['handoff']['sha256']:
            assert 'aggregate_acceptance_custody' not in family
        else:
            assert 'aggregate_acceptance_custody' in family, 'Mismatched acceptance requires explicit exact storage6 aggregate custody'
            validate_aggregate_custody(family['handoff'], handoff, acceptance, family['aggregate_acceptance_custody'], lambda item: read(reference(item)))
        assert handoff['validation_domain'] == family['validation_domain']
        handoff_documents[tag] = handoff
    final_refs = review['final_input_reviews']
    assert {x['path'] for x in final_refs} >= {'uc-library/CMakeLists.txt', 'uc-library/cmake/ProductionSourceGroups.cmake', str(plan_path.relative_to(root))}
    for item in final_refs:
        reference(item)
    evidence, prefix, bundle, output = map(repository_path, (a.integration_evidence, a.installed_prefix, a.local_role_bundle, a.output))
    assert evidence.is_relative_to(root / 'evidence/recovery') and prefix.is_relative_to(root / 'temp')
    assert bundle.is_relative_to(root) and output.is_relative_to(LIB / 'validation') and not output.exists()
    assert reference(review['integration_completion']) == evidence / 'COMPLETED.json'
    done = read(evidence / 'COMPLETED.json')
    labels = require_fresh_completion(done)
    assert read(bind(evidence / 'commands.json')) == done['commands'], 'Fresh full-run command ledger required'
    reference(done['producer'])
    for phase in done['commands']:
        bind(evidence / (phase['label'] + '.log'))
    assert Path(labels['tests']['argv'][labels['tests']['argv'].index('--test-dir') + 1]).resolve() == BUILD
    assert Path(labels['install']['argv'][labels['install']['argv'].index('--prefix') + 1]).resolve() == prefix
    # Only now may object/archive/installed-role bindings be inspected.
    integration = read(bind(LIB / 'validation/integration.json'))
    assert integration == read(bind(LIB / 'validation/integration-linux.json')) == read(bind(evidence / 'validation.json'))
    assert integration['ctest_passed'] is True and integration['test_suites'] == EXPECTED_SUITES
    assert not any(key in integration for key in ('test_union', 'test_result_mode')), 'Fresh sealed proof only'
    assert bind(integration['test_log'], integration['test_log_sha256']) == evidence / 'tests.log'
    for mapping in (read(bind(evidence / 'source-snapshot.json')), integration['files']):
        for name, sha in mapping.items():
            bind(LIB / name, sha)
    formatting = read(bind(LIB / 'validation/formatting.json'))
    assert formatting['format_check_passed'] is True and formatting.get('formatter')
    for name, sha in formatting['files'].items():
        bind(LIB / name, sha)
    archive = read(bind(evidence / 'archive-bindings.json'))
    assert archive['passed'] is True and not archive['errors']
    for item in archive['files']:
        bind(item['path'], item['actual_sha256'])
    installed = read(bind(evidence / 'installed-audit.json'))
    assert all(installed[key] is True for key in ('header_set_matches', 'compiled_mangles_matched', 'provider_sdk_matches'))
    role_ref = json.loads(bind(evidence / 'role-audit.log').read_text().splitlines()[-1])
    assert role_ref['passed'] is True
    role = read(bind(LIB / role_ref['proof'], role_ref['sha256']))
    assert role['production_cpp_compiled_once'] is True and role['relocated_role_consumers_passed'] is True
    assert role['integration_sha256'] == digest(LIB / 'validation/integration.json') and role['compile_commands_sha256'] == digest(BUILD / 'compile_commands.json')
    provider_manifest = read(bind(bundle / 'FINITE-LOCAL-PROVIDERS.json'))
    assert provider_manifest['version'] == 1 and provider_manifest['scope'] == 'explicit-disjoint-local-providers'
    assert set(provider_manifest['providers']) == {'upgrade_task', 'mixer_local5'}
    provider_receipt = read(bind(bundle / 'FINITE-PROVIDER-RECEIPT.json'))
    assert provider_receipt['passed'] is True
    assert reference(provider_receipt['manifest']) == bundle / 'FINITE-LOCAL-PROVIDERS.json'
    for key, label, count in (('upgrade_task', 'local-symbol-role', 3), ('mixer_local5', 'local-symbol-mixer-role', 5)):
        provider = provider_manifest['providers'][key]
        actual_bundle = repository_path(provider['bundle'])
        assert Path(labels[label]['argv'][labels[label]['argv'].index('--out') + 1]).resolve() == actual_bundle
        receipt_path = reference(provider['receipt'])
        receipt = read(receipt_path)
        assert receipt['passed'] is True and len(receipt['exact_names']) == count and 'metadata_successor' not in receipt
        start, end = phase_window(labels[label])
        assert start <= receipt_path.stat().st_mtime <= end, 'Role receipt must come from this full integration'
        if key == 'upgrade_task':
            assert set(receipt['exact_names']) == UPGRADE_EXACT and receipt['route'] == 'fresh-exact3-installed-role' and receipt['new_role_execution_claimed'] is True
        else:
            assert set(receipt['exact_names']) == MIXER_EXACT and receipt['scope'] == 'actual-installed-role-proof'
            assert repository_path(receipt['integration_evidence']) == evidence
    groups = {key: set(value.split()) for key, value in re.findall(r'set\(PRESONUS_(common|cs18|rm)_SOURCES\s*\n(.*?)\n\)', (LIB / 'cmake/ProductionSourceGroups.cmake').read_text(), re.S)}
    for target, names in (('presonus_uc', UPGRADE_EXACT | MIXER_EXACT), ('presonus_cs18_components', UPGRADE_EXACT), ('presonus_rm_components', MIXER_EXACT)):
        finite_verify(root, BUILD, prefix, target, names, groups, None, bundle)
    inventory = {x['name']: x for x in read(bind(evidence / 'inventory.log'))['tests']}
    assert len(inventory) == EXPECTED_SUITES
    passed = set(re.findall(r'Test\s+#\d+:\s+(\S+)\s+\.{2,}\s+Passed', bind(evidence / 'tests.log').read_text()))
    assert passed == set(inventory), 'All2114 actual test names must pass'
    last_path = reference(review['detailed_test_log'])
    assert last_path == evidence / 'LastTest-preserved.log'
    last = last_path.read_text()
    table = read(bind(BUILD / 'compile_commands.json'))
    test_start, test_end = phase_window(labels['tests'])
    functions, body_bindings, ranges = [], [], []
    elf_cache, compile_cache = {}, {}
    network_document = read(reference(review['network_binding']))
    assert network_document['helper_sha256'] == digest(LIB / 'tools/recovery/canonical_compile_bindings.py')

    def validate_compile_payload(payload):
        for name, sha in payload['files'].items():
            bind(name, sha)
        for key in ('cache', 'compile_commands'):
            reference(payload[key])
        for item in payload['objects']:
            reference(item['object']); reference(item['depfile'])
            assert item['compile_entry'] in table
            for dependency in canonical.make_dependencies(repository_path(item['depfile']['path']), Path(item['compile_entry']['directory']), repository_path(item['object']['path']), target_directory=BUILD):
                bind_compile_dependency(dependency, repository_path(item['object']['path']))
        if payload.get('link'):
            reference(payload['link']['executable']); reference(payload['link']['link_file'])
            for item in payload['link']['archives']:
                reference(item)

    for row in plan['entries']:
        original = row['original']; key = (original['elf_sha256'], original['mangled']); entry = entries[key]
        assert entry['cohort'] == row['cohort'] and entry['production_body']['source'] == row['production_body']['path']
        family = plan['shared_handoffs'][row['handoff_key']]
        assert entry['handoff_key'] == row['handoff_key'] and entry['handoff_ref'] == family['handoff']
        assert any((item['elf_sha256'], item['mangled']) == key for item in handoff_documents[row['handoff_key']]['originals'])
        source = entry['production_body']['source']; obj = repository_path(entry['production_body']['object'])
        assert repository_path(source).is_relative_to(LIB / 'src') and obj.is_relative_to(BUILD)
        assert original['mangled'] in symbols(obj)
        assert source.removeprefix('uc-library/') in formatting['files']
        allowed = set(row['canonical_tests']); assert set(entry['canonical_tests']) == allowed
        blocks = {name: captured_test(name, inventory, passed, last) for name in sorted(allowed)}
        executable = repository_path(entry['executable']); assert executable.is_relative_to(BUILD)
        primary_tests, supplementary_routes = test_executable_routes(executable, blocks, row['family'])
        assert original['mangled'] in symbols(executable)
        for item in entry['evidence']:
            reference(item)
        # Every asserting driver needs its exact live compile entry, not a synthetic argv.
        assert entry['replay_compile_entries']
        replay_driver_bindings = []
        for item in entry['replay_compile_entries']:
            compile_entry = read(reference(item)); assert compile_entry in table
            flags = canonical.arguments(compile_entry)
            effective = [flag for flag in flags if flag.startswith(('-DNDEBUG', '-UNDEBUG'))]
            assert effective and effective[-1] == '-UNDEBUG'
            driver_object = canonical.output_path(flags, Path(compile_entry['directory']), compile_entry.get('output'))
            driver_source = str(Path(compile_entry['file']).resolve().relative_to(root))
            driver_binding = canonical.bind(root, driver_object, driver_source, executable)
            validate_compile_payload(driver_binding)
            replay_driver_bindings.append(driver_binding)
        if row['family'] == 'storage7':
            assert entry['receipt_kind'] == 'actual_full_ctest_blocks', 'Storage adapter emits no JSON receipt; bind actual current passed blocks without fabricating events'
        else:
            assert entry['receipt_kind'] == 'actual_per_run_json'
            receipts = [item for item in entry['evidence'] if item.get('actual_per_run_receipt')]
            assert receipts
            for item in receipts:
                path = reference(item); assert test_start <= path.stat().st_mtime <= test_end
                receipt = read(path)
                if row['family'] == 'network10':
                    assert receipt['returncode'] == 0 and receipt['readiness_admitted'] is False
                    assert receipt['input_sha256'][str(executable)] == digest(executable)
                    assert receipt['input_sha256'][str(repository_path(review['network_binding']['path']))] == review['network_binding']['sha256']
                else:
                    assert receipt['executable_sha256'] == digest(executable) and receipt['assertions']['active'] is True
                    assert all(command['returncode'] == 0 for command in receipt['commands'])
        native = entry['native_expected']; reference(entry['native_expected_provenance'])
        elf_path = repository_path(native['path'])
        if original['elf_sha256'] not in elf_cache:
            bind(elf_path, original['elf_sha256']); raw = elf_path.read_bytes(); elf_cache[original['elf_sha256']] = (raw, ELFFile(io.BytesIO(raw)))
        raw, elf = elf_cache[original['elf_sha256']]
        matches = [symbol for symbol in elf.get_section_by_name('.symtab').get_symbol_by_name(original['mangled'])
                   if symbol['st_value'] == original['address'] and symbol['st_size'] == original['size'] and symbol['st_shndx'] == original['section']]
        assert len(matches) == 1
        section = elf.get_section(matches[0]['st_shndx']); offset = section['sh_offset'] + original['address'] - section['sh_addr']
        assert offset == native['file_offset'] and hashlib.sha256(raw[offset:offset + original['size']]).hexdigest() == native['range_sha256']
        ranges.append(dict(original=original,expected=native,provenance=entry['native_expected_provenance'],actual_range_verified=True))
        route = entry['route']
        if route['kind'] in ('direct_transfer', 'direct_alias_transfer'):
            caller = bind(route['caller_object'], route['caller_object_sha256']); target = route.get('alias_symbol', original['mangled'])
            lines = subprocess.check_output(['objdump', '-dr', str(caller)], text=True).splitlines()
            assert any(i and re.search(r'R_\S+\s+' + re.escape(target) + r'(?:[+-]0x[0-9a-f]+)?\s*$', line) and re.search(r'\b(call|jmp)\b', lines[i-1]) for i, line in enumerate(lines))
            if target != original['mangled']:
                syms = symbols(executable); assert syms[target] == syms[original['mangled']]
        if row['family'] == 'network10':
            production_row, = [item for item in network_document['production_objects'] if item['source'] == source]
            assert repository_path(production_row['path']) == obj and production_row['sha256'] == digest(obj) and production_row['source_sha256'] == digest(repository_path(source))
            payloads = [item for item in network_document['canonical_compile_bindings'] if item['objects'][0]['source'] == source]
            production, = [item for item in payloads if not item.get('link')]
            observation, = [item for item in payloads if item.get('link')]
            observation_obj = repository_path(observation['objects'][0]['object']['path'])
            assert canonical_payload_equal(production, canonical.bind(root, obj, source))
            assert canonical_payload_equal(observation, canonical.bind(root, observation_obj, source, executable, required_archive_names=('libpresonus_uc.a',)))
            execution_scope = validate_network_pair(source, production, observation)
            flags = canonical.arguments(observation['objects'][0]['compile_entry'])
            assert '-finstrument-functions' in flags
            assert original['mangled'] in symbols(observation_obj)
            validate_compile_payload(observation)
        else:
            cache_key = (source, str(obj), str(executable))
            if cache_key not in compile_cache:
                compile_cache[cache_key] = canonical.bind(root, obj, source, executable)
            production = compile_cache[cache_key]; observation = None
            execution_scope = dict(canonical_production_executed=True, instrumented_observation_executed=False)
        validate_compile_payload(production)
        supplementary_bindings = []
        for name, supplemental_executable in supplementary_routes.items():
            supplemental_rows = [item for item in table if Path(item['file']).resolve() == LIB / 'tests/storage_remaining602_replay.cpp'
                                 and 'storage_remaining602_replay.dir' in Path(item['output']).parts]
            assert len(supplemental_rows) == 1
            flags = canonical.arguments(supplemental_rows[0])
            effective = [flag for flag in flags if flag.startswith(('-DNDEBUG', '-UNDEBUG'))]
            assert effective and effective[-1] == '-UNDEBUG'
            supplemental = canonical.bind(root, obj, source, supplemental_executable)
            validate_compile_payload(supplemental)
            supplemental_driver_object = canonical.output_path(flags, Path(supplemental_rows[0]['directory']), supplemental_rows[0].get('output'))
            supplemental_driver_source = str(Path(supplemental_rows[0]['file']).resolve().relative_to(root))
            supplemental_driver = canonical.bind(root, supplemental_driver_object, supplemental_driver_source, supplemental_executable)
            validate_compile_payload(supplemental_driver)
            supplementary_bindings.append(dict(test=name, canonical_binding=supplemental, driver_canonical_binding=supplemental_driver, actual_driver_compile_entry=supplemental_rows[0],
                                               execution_scope='Supplementary real storage provider save/filter/queue checks; not execution credit for this findLocal original target.'))
        role_archive = list(prefix.rglob('libpresonus_cs18_components.a' if original['role'] == 'client' else 'libpresonus_rm_components.a'))
        assert len(role_archive) == 1 and canonical.archive_contains(role_archive[0], digest(obj), obj.name)
        assert original['mangled'] in symbols(role_archive[0]); bind(role_archive[0])
        sources = {path.removeprefix('uc-library/'): sha for path, sha in production['files'].items() if path.startswith('uc-library/')}
        repository_sources = {path: sha for path, sha in production['files'].items() if path.startswith('third_party/ccl-framework/core/')}
        assert repository_sources
        sources['cmake/ProductionSourceGroups.cmake'] = digest(LIB / 'cmake/ProductionSourceGroups.cmake')
        body_bindings.append(dict(original=original,canonical_production_binding=production,executed_observation_binding=observation,execution_scope=execution_scope,actual_ctest=list(blocks.values()),primary_entry_tests=primary_tests,replay_driver_bindings=replay_driver_bindings,supplementary_provider_bindings=supplementary_bindings,entry_review=entry))
        functions.append(dict(original_elf_sha256=original['elf_sha256'],mangled=original['mangled'],original_address=original['address'],original_size=original['size'],cpp_compiled=True,mangling_namespace_checked=True,portable_ready=entry['classification']=='ready',original_function_verified=False,hardware_verified=False,domain=actual_entry_domain(entry),validation_domain=actual_entry_domain(entry),historical_handoff_domain=family['validation_domain'],limitations=entry['limitations'],historical_handoff_limitations_ref=family['handoff'],handoff_note_scope_review=entry['handoff_note_scope_review'],declaration_uncertainties=entry['declaration_uncertainties'],pending_reasons=entry['pending_reasons'],native_behavior_differences=entry['native_behavior_differences'],sources=sources,repository_sources=repository_sources,canonical_tests=sorted(allowed),transition='new',cohort=row['cohort'],local_handoff=family['handoff']['path'],local_handoff_sha256=family['handoff']['sha256'],execution_scope=execution_scope))
    for path in (Path(__file__), Path(__file__).with_name('assemble_next24.py'), Path(canonical.__file__), LIB/'tools/recovery/source_map_fragments.py'):
        bind(path)
    for path, sha in inputs.items():
        assert digest(path) == sha, ('Changed during assembly', path)
    for path, sha in external_toolchain_inputs.items():
        assert digest(path) == sha, ('External toolchain dependency changed during assembly', path)
    output.mkdir()
    proof_path = output / 'proof.json'
    for function in functions:
        function['validation'] = str(proof_path.relative_to(LIB))
    # Compact repeated production/observation closures while retaining their distinct semantics.
    payloads = {}
    for item in body_bindings:
        driver_refs = []
        for payload in item.pop('replay_driver_bindings'):
            key = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            payloads.setdefault(key, payload); driver_refs.append(key)
        item['replay_driver_binding_refs'] = driver_refs
        for supplement in item['supplementary_provider_bindings']:
            for field in ('canonical_binding', 'driver_canonical_binding'):
                payload = supplement.pop(field)
                key = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
                payloads.setdefault(key, payload); supplement[field + '_ref'] = key
        for field in ('canonical_production_binding', 'executed_observation_binding'):
            payload = item.pop(field)
            if payload is None:
                item[field + '_ref'] = None; continue
            key = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            payloads.setdefault(key, payload); item[field + '_ref'] = key
    proof = dict(version=1,cpp_compiled=True,cpp_differential_passed=True,compiled_mangled_names_matched=True,mangling_namespace_checked=True,functions=functions,canonical_bindings=body_bindings,canonical_binding_payloads=payloads,original_range_bindings=ranges,evidence_bindings=inputs,external_toolchain_dependency_bindings=external_toolchain_inputs,external_toolchain_dependency_policy='Only actual canonical compiler depfile dependencies beneath resolved /usr/include or /usr/lib/gcc/<arch>/<version>/include; all file hashes and object freshness retained. Repository-only inputs remain separately restricted.',canonical_integration_sha256=digest(LIB/'validation/integration.json'),new_native_execution_claimed=False,hardware_verified=False,original_arm_abi_verified=False,test_result_provenance=dict(mode='actual_successful_fresh_full2114',completion=review['integration_completion'],test_log=dict(path=str((evidence/'tests.log').relative_to(root)),sha256=digest(evidence/'tests.log'))),scope='Exact original15 plus separately required provider7; explicit Root classifications and bounded native/host intersections. Network canonical production objects are compiled/installed bindings only; executed objects are separately instrumented observation objects.')
    with proof_path.open('x') as stream:
        stream.write(json.dumps(compact_document(proof), indent=2) + '\n')
    proof_sha = digest(proof_path)
    for function in functions:
        function['validation_sha256'] = proof_sha
    for name, ready in (('new-ready', True), ('new-pending', False)):
        with (output / (name + '.fragment.json')).open('x') as stream:
            stream.write(json.dumps(compact_document(dict(functions=[x for x in functions if x['portable_ready'] is ready])), indent=2) + '\n')
    print(json.dumps(dict(prepared=True,identities=22,original15=15,provider7=7,ready=sum(x['portable_ready']for x in functions),pending=sum(not x['portable_ready']for x in functions),admitted=False)))


if __name__ == '__main__':
    main()
