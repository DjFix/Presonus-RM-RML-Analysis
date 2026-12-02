"""Inventory legacy handoff schemas and exact embedded identities; never execute them."""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'uc-library/tools/registry'))
import adapter
import orm


def identities(value):
    found=set()
    if isinstance(value,dict):
        elf=next((value[k] for k in ('original_elf_sha256','elf_sha256','ELF_sha256','elf') if isinstance(value.get(k),str) and len(value[k])==64),None)
        name=next((value[k] for k in ('mangled','original_mangled','original_mangled_name') if isinstance(value.get(k),str)),None)
        if elf and name:found.add((elf,name))
        for child in value.values():found.update(identities(child))
    elif isinstance(value,list):
        for child in value:found.update(identities(child))
    return found


def references(value):
    """Only JSON evidence links; strings are unverified observations, not proof."""
    found=[]
    if isinstance(value,dict):
        if isinstance(value.get('path'),str) and value['path'].endswith('.json'):
            found.append((value['path'],value.get('sha256')))
        for key,child in value.items():
            if key.endswith('.json') and isinstance(child,str) and len(child)==64 and all(c in '0123456789abcdef' for c in child):
                found.append((key,child))
            if key!='path' and isinstance(child,str) and child.endswith('.json'):
                found.append((child,value.get(key+'_sha256')))
            elif isinstance(child,(dict,list)):found.extend(references(child))
    elif isinstance(value,list):
        for child in value:found.extend(references(child))
    elif isinstance(value,str) and value.endswith('.json'):
        found.append((value,None))
    return found


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--handoff-list',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    with closing(orm.Unit(adapter.resolve_db(ROOT/'uc-library'))) as u:
        catalog={(r['elf'],r['mangled']):dict(r) for r in u.raw.execute('SELECT DISTINCT c.elf,c.mangled,c.demangled,r.status FROM catalog_symbols c LEFT JOIN records r ON r.elf=c.elf AND r.mangled=c.mangled WHERE c.kind=\'STT_FUNC\'')}
    result=[]
    for line in a.handoff_list.read_text().splitlines():
        path=ROOT/line;body=json.loads(path.read_text());originals=body.get('originals')
        if isinstance(originals,list) and all(isinstance(x,dict) and 'elf_sha256' in x and 'mangled' in x for x in originals):continue
        marker='/uc-library/candidates/';workspace=Path(str(path).split(marker,1)[0])
        observed=set(identities(body));links=[]
        for ref,expected in sorted(set(references(body)),key=lambda x:(x[0],str(x[1]))):
            possibilities={p.resolve() for p in (path.parent/ref,workspace/ref,workspace/'uc-library'/ref,ROOT/ref)}
            possibilities={p for p in possibilities if p.is_relative_to(ROOT) and p.is_file()}
            if expected:possibilities={p for p in possibilities if hashlib.sha256(p.read_bytes()).hexdigest()==expected}
            if len(possibilities)!=1:
                links.append({'reference':ref,'expected_sha256':expected,'status':'missing_or_ambiguous'});continue
            target=next(iter(possibilities))
            try:child=json.loads(target.read_text())
            except (ValueError,UnicodeDecodeError):
                links.append({'reference':ref,'status':'unreadable_json'});continue
            found=identities(child);observed.update(found)
            links.append({'reference':ref,'path':str(target.relative_to(ROOT)), 'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
                'status':'hash_matched' if expected else 'unbound_reference_observed','identities_found':len(found)})
        unadmitted=[catalog[k] for k in sorted(observed) if k in catalog and catalog[k]['status'] is None]
        admitted=[catalog[k] for k in sorted(observed) if k in catalog and catalog[k]['status'] is not None]
        unsupported=sorted(k for k in observed if k not in catalog)
        disposition=('review_unadmitted_originals' if unadmitted else 'already_admitted_originals' if admitted and not unsupported else
            'outside_host_catalog_or_research' if unsupported or body.get('original_mangles_available') is False or body.get('function_credit')==0 else 'inspect_legacy_proof_mapping')
        result.append({'path':line,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'fields':list(body),
            'disposition':disposition,'unadmitted':unadmitted,'admitted_count':len(admitted),
            'outside_catalog':unsupported,'references':links,'scope':'One-hop evidence-link inspection; original mentions are not implementation or readiness credit'})
    report={'files':len(result),'dispositions':dict(Counter(r['disposition'] for r in result)),
        'unadmitted_original_mentions':len({(r['elf'],r['mangled']) for item in result for r in item['unadmitted']}),
        'records':result,'registry_mutated':False,'remaining_work':'Review unresolved schema mappings and referenced proofs; do not infer acceptance from identity mentions.'}
    (a.out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='records'},indent=2))


if __name__=='__main__':main()
