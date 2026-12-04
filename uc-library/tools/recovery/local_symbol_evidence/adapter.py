"""Explicit receipt-bundle adapter. Never runs compilers or tests during audits."""
from .upgrade_task_binding import verify as _verify, EXACT
from pathlib import Path
import json,hashlib
def _verify_upgrade_task(repo,build,prefix,target,missing,groups,run,receipt_bundle):
    if receipt_bundle is None:raise ValueError('Exact UpgradeTask route needs explicit reviewed --local-symbol-receipts')
    bundle=Path(receipt_bundle).resolve();manifest=json.loads((bundle/'ADAPTER-RECEIPT.json').read_text())
    assert manifest['passed'] is True and manifest['exact_names']==sorted(EXACT)
    for path,h in manifest['bindings'].items():assert hashlib.sha256((Path(repo)/path).read_bytes()).hexdigest()==h,path
    result=_verify(repo,build,prefix,target,missing,groups,run,bundle)
    result['adapter_receipt']={'path':str((bundle/'ADAPTER-RECEIPT.json').relative_to(repo)),'sha256':hashlib.sha256((bundle/'ADAPTER-RECEIPT.json').read_bytes()).hexdigest()}
    return result

def effective_explicit_rtti(argv):
    """Compiler option order, no inference from unrelated option substrings."""
    import shlex
    tokens=shlex.split(argv) if isinstance(argv,str) else list(argv)
    modes=[flag for flag in tokens if flag in ('-frtti','-fno-rtti')]
    return None if not modes else modes[-1]=='-frtti'

# Explicit finite providers remain disjoint. Historical UpgradeTask3 bundles
# retain their previous route/provenance unchanged. A reviewed multi-provider
# manifest must explicitly name each actual receipt; no directory guessing.
from .mixer_local_binding import EXACT as MIXER_EXACT, NATIVE_GLOBAL as MIXER_GLOBAL, verify as _verify_mixer
def verify(repo,build,prefix,target,missing,groups,run,receipt_bundle):
    requested=set(missing)
    if requested==EXACT and (receipt_bundle is None or not (Path(receipt_bundle)/'FINITE-LOCAL-PROVIDERS.json').is_file()):
        return _verify_upgrade_task(repo,build,prefix,target,missing,groups,run,receipt_bundle)
    assert receipt_bundle is not None, 'Explicit finite provider manifest required'
    assert requested and not (requested-(EXACT|MIXER_EXACT)), 'Unknown local identity'
    active=[]
    for key,names,provider in [('upgrade_task',EXACT,_verify_upgrade_task),('mixer_local5',MIXER_EXACT,_verify_mixer)]:
        selected=requested & names
        if selected:
            assert selected==names, 'Partial finite identity group'
            active.append((key,names,provider))
    manifest_path=Path(receipt_bundle).resolve()/'FINITE-LOCAL-PROVIDERS.json'
    manifest=json.loads(manifest_path.read_text())
    assert manifest['version']==1 and manifest['scope']=='explicit-disjoint-local-providers'
    results={}
    for key,names,provider in active:
        binding=manifest['providers'][key];bundle=(Path(repo)/binding['bundle']).resolve()
        assert bundle.is_relative_to(Path(repo).resolve())
        receipt=(Path(repo)/binding['receipt']['path']).resolve()
        assert receipt.parent==bundle and receipt.name==('ADAPTER-RECEIPT.json' if key=='upgrade_task' else 'RESULT.json')
        assert hashlib.sha256(receipt.read_bytes()).hexdigest()==binding['receipt']['sha256']
        results[key]=provider(repo,build,prefix,target,names,groups,run,bundle)
    if set(results)=={'upgrade_task'}:
        result=results['upgrade_task'];result['finite_provider_manifest']=dict(path=str(manifest_path.relative_to(repo)),sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest());return result
    return dict(passed=True,exact_names=sorted(requested),providers=results,finite_provider_manifest=dict(path=str(manifest_path.relative_to(repo)),sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest()),scope='Only explicit complete disjoint reviewed identity groups; no generic local symbol waiver')
