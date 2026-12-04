"""Join explicit fresh provider receipts; never rewrite their prior proof hashes."""
import argparse,hashlib,json
from pathlib import Path
from local_symbol_evidence.adapter import EXACT, MIXER_EXACT, _verify_upgrade_task, _verify_mixer, verify

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['repository','build','prefix','upgrade-bundle','mixer-bundle','out']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();R=a.repository.resolve();B=a.build.resolve();P=a.prefix.resolve();U=a.upgrade_bundle.resolve();M=a.mixer_bundle.resolve();O=a.out.resolve()
 assert all(x.is_relative_to(R) for x in [B,P,U,M,O]);assert O==U and O.is_dir() and M.is_relative_to(O)
 destination=O/'FINITE-LOCAL-PROVIDERS.json';assert not destination.exists(),'Use a new full-run output; never overwrite a historical provider manifest'
 digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
 ref=lambda p:dict(path=str(Path(p).relative_to(R)),sha256=digest(p))
 import re
 groups={k:set(v.split()) for k,v in re.findall(r'set\(PRESONUS_(common|cs18|rm)_SOURCES\s*\n(.*?)\n\)',(R/'uc-library/cmake/ProductionSourceGroups.cmake').read_text(),re.S)}
 # Each provider validates its own exact group against this actual new prefix.
 for target in ['presonus_uc','presonus_cs18_components']:_verify_upgrade_task(R,B,P,target,EXACT,groups,None,U)
 for target in ['presonus_uc','presonus_rm_components']:_verify_mixer(R,B,P,target,MIXER_EXACT,groups,None,M)
 data=dict(version=1,scope='explicit-disjoint-local-providers',providers=dict(upgrade_task=dict(bundle=str(U.relative_to(R)),receipt=ref(U/'ADAPTER-RECEIPT.json')),mixer_local5=dict(bundle=str(M.relative_to(R)),receipt=ref(M/'RESULT.json'))),producer=ref(Path(__file__)))
 destination.write_text(json.dumps(data,indent=2)+'\n')
 results=[verify(R,B,P,t,n,groups,None,O) for t,n in [('presonus_uc',EXACT|MIXER_EXACT),('presonus_rm_components',MIXER_EXACT),('presonus_cs18_components',EXACT)]]
 (O/'FINITE-PROVIDER-RECEIPT.json').write_text(json.dumps(dict(passed=True,manifest=ref(destination),results=results,producer=ref(Path(__file__)),readiness_admitted=False),indent=2)+'\n')
if __name__=='__main__':main()
