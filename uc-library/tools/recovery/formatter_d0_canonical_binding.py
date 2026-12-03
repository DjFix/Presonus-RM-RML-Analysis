"""Verify Root-built formatter executable closure; no build or readiness writes."""
import argparse
import json
from pathlib import Path
from canonical_compile_bindings import bind, digest


def main():
    p = argparse.ArgumentParser()
    for key in ('root','object','exe','out','integration'):
        p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--class',dest='name',required=True)
    p.add_argument('--role',choices=['client','server'],required=True)
    a=p.parse_args(); root=a.root.resolve()
    assert a.integration.resolve()==root/'uc-library/validation/integration.json'
    archive='libpresonus_cs18_components.a' if a.role=='client' else 'libpresonus_rm_components.a'
    closure=bind(root,a.object,'uc-library/src/Presonus/Mixer/'+a.name+'.cpp',exe_path=a.exe,required_archive_names=(archive,'libcorelib.a','libpresonus_core_allocator.a'))
    result={'passed':True,'class':a.name,'role':a.role,'canonical_compile_binding':closure,'integration':{'path':str(a.integration),'sha256':digest(a.integration)},'readiness_credit':False}
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
