"""Pure reviewed phase-chain provenance gate; no execution or admission."""
import datetime
import hashlib
import json
from pathlib import Path

def read(p): return json.loads(Path(p).read_text())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def inherited_phase_provenance(root, evidence, done, labels, bind):
    """Tail reuse must name its real historical commands and byte-identical logs."""
    tail = done.get('continued_from')
    if not tail: return None
    assert done['test_result_mode'] == 'bounded_failed_test_resume'
    manifest_path = bind(evidence/'phase-provenance.json')
    manifest = read(manifest_path)
    assert manifest['historical_commands'] == tail['commands']
    inherited = ['inventory','archive-bindings','tests','install']
    fresh = ['seal','local-symbol-role','local-symbol-mixer-role','local-symbol-provider-manifest','role-audit','installed-audit']
    assert manifest['inherited_labels'] == inherited
    assert manifest['new_execution_labels'] == fresh
    assert set(labels) == set(inherited+fresh)
    commands = read(bind(tail['commands']['path'],tail['commands']['sha256']))
    historical = {x['label']:x for x in commands}
    for name in inherited:
        assert labels[name] == historical[name] and historical[name]['returncode'] == 0
    old = (root/tail['evidence']).resolve()
    assert old.is_relative_to(root/'evidence/recovery') and old != evidence
    for name in ('inventory.log','archive-bindings.json','archive-bindings.log'):
        assert sha(bind(evidence/name)) == sha(bind(old/name))
    return dict(manifest=dict(path=str(manifest_path.relative_to(root)),sha256=sha(manifest_path)),continued_from=tail,inherited_labels=inherited,new_execution_labels=fresh,install_executed_in_current_tail=False)

def completion_commands(root, evidence, done, bind):
    bind(Path(__file__))
    if done.get('mode') != 'reviewed_phase_chain_successor':
        commands=read(bind(evidence/'commands.json'))
        assert done['commands']==commands
        return commands
    chain=done['phase_chain']
    assert chain['successful_prefix_count']==7
    original=read(bind(chain['original_commands']['path'],chain['original_commands']['sha256']))
    remaining_path=bind(chain['remaining_commands']['path'],chain['remaining_commands']['sha256'])
    assert remaining_path==evidence/'commands.json'
    remaining=read(remaining_path)
    assert len(original)==8 and [x['label'] for x in original]==['inventory','archive-bindings','tests','install','seal','local-symbol-role','local-symbol-mixer-role','local-symbol-provider-manifest']
    assert all(x['returncode']==0 for x in original[:7]) and original[7]['returncode']!=0
    assert chain['failed_phase_preserved']==chain['original_commands']
    assert [x['label'] for x in remaining]==['local-symbol-provider-manifest','role-audit','installed-audit'] and all(x['returncode']==0 for x in remaining)
    review=read(bind(chain['root_review']['path'],chain['root_review']['sha256']))
    for phase in remaining:
        assert phase['argv'] and datetime.datetime.fromisoformat(phase['end_utc']) >= datetime.datetime.fromisoformat(phase['start_utc'])
        log=review['phase_logs'][phase['label']]
        assert bind(log['path'],log['sha256']) == evidence/(phase['label']+'.log')
    assert set(review['phase_logs'])=={x['label'] for x in remaining}
    copies=review['copy_provenance']
    assert {'inventory.log','archive-bindings.json','archive-bindings.log','source-snapshot.json','validation.json','test-union.json','phase-provenance.json'} <= set(copies)
    for name,pair in copies.items():
        source=bind(pair['source']['path'],pair['source']['sha256'])
        destination=bind(pair['copy']['path'],pair['copy']['sha256'])
        assert destination == evidence/name and source != destination and source.read_bytes()==destination.read_bytes()
    assert review['approved'] is True and review['executor']==done['producer']
    assert review['phase_chain']=={k:v for k,v in chain.items() if k!='root_review'}
    bind(done['producer']['path'],done['producer']['sha256'])
    assert done['producer']['path']!='uc-library/tools/recovery/linux15_guard_resume.py'
    assert done['commands']==original[:7]+remaining
    return done['commands']
