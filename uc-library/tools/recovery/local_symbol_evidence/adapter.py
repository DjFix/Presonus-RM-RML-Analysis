"""Explicit receipt-bundle adapter. Never runs compilers or tests during audits."""
from .upgrade_task_binding import verify as _verify, EXACT
from pathlib import Path
import json,hashlib
def verify(repo,build,prefix,target,missing,groups,run,receipt_bundle):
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
