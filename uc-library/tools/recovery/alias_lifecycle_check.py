"""Explicit-path AliasComponent existing-code lifetime replay. No admission writes."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['format','compile','symbols','native','replay','binding'])
    for key in ['root','data','object','scratch','out']:
        parser.add_argument('--'+key,type=Path,required=True)
    parser.add_argument('--exe',type=Path)
    parser.add_argument('--integration',type=Path)
    a=parser.parse_args(); root=a.root.resolve(); os.chdir(root)
    data=a.data.resolve(); scratch=a.scratch.resolve()
    require(scratch.is_relative_to(root/'temp'), 'scratch outside project temp')
    scratch.mkdir(parents=True,exist_ok=True); tmp=scratch/'compiler-tmp'; tmp.mkdir(exist_ok=True)
    os.environ.update(TMPDIR=str(tmp), TMP=str(tmp), TEMP=str(tmp), PYTHONDONTWRITEBYTECODE='1')
    exe=a.exe.resolve() if a.exe else scratch/'replay'; linkmap=Path(str(exe)+'.map'); logs=[]
    result={'mode':a.mode,'commands':logs,'readiness_credit':False,'native_allocator_executed':False}
    def run(argv):
        start=time.monotonic(); p=subprocess.run(list(map(str,argv)),cwd=root,capture_output=True,text=True)
        logs.append({'argv':list(map(str,argv)),'seconds':time.monotonic()-start,'returncode':p.returncode,'stdout':p.stdout,'stderr':p.stderr})
        require(p.returncode==0, str(argv)+'\n'+p.stdout+p.stderr); return p.stdout
    bound=json.loads((data/'BINDINGS.json').read_text())
    for path,expected in bound.items():
        current=data/Path(path).name if path.startswith('uc-library/tests/recovery/alias_lifecycle/') else root/path
        require(digest(current)==expected, 'changed binding '+path)
    originals=json.loads((data/'ORIGINALS.json').read_text()); require(len(originals)==3, 'exact three originals required')
    source=root/'uc-library/src/Presonus/AliasComponent.cpp'; header=root/'uc-library/include/presonus/AliasComponent.hpp'; driver=data/'Replay.cpp'
    helper=module(root/'uc-library/tools/recovery/canonical_compile_bindings.py','compile_binding')
    if a.mode=='format':
        result['formatter_version']=run([root/'uc-library/.venv/bin/clang-format','--version']).strip()
        run([root/'uc-library/.venv/bin/clang-format','--style=file','--fallback-style=LLVM','--dry-run','--Werror',source,header,driver])
    elif a.mode=='compile':
        build=root/'temp/core-upstream/root-integration-01'; obj=scratch/'driver.o'
        run(['/usr/bin/c++','-std=c++17','-O0','-fno-inline','-fno-lto','-UNDEBUG','-DCORE_USE_OPENSSL=1','-Ulinux','-Iuc-library/include','-Ithird_party/ccl-framework','-MD','-MF',str(obj)+'.d','-c',driver,'-o',obj])
        libraries=[build/'libpresonus_rm_components.a',build/'upstream-core/build/artifacts/linux/Release/libcorelib.a',build/'upstream-core/build/libpresonus_core_allocator.a',build/'upstream-core/sdk/lib/libpresonus_zlib.a']
        run(['/usr/bin/c++',a.object,obj,'-Wl,-Map='+str(linkmap),'-Wl,--start-group',*libraries,'-Wl,--end-group','-pthread','-lm','-ldl','-o',exe])
        result['link_inputs']={str(p):digest(p) for p in [a.object,obj,*libraries]}
        result['driver_dependencies']={str(p):digest(p) for p in helper.make_dependencies(Path(str(obj)+'.d'),root,obj)}
        result['compiler']=run(['/usr/bin/c++','--version']).splitlines()[0]
    elif a.mode=='symbols':
        defined=run(['/usr/bin/nm','--defined-only',a.object]); names={x.split()[-1] for x in defined.splitlines() if x.split()}
        require(all(o['mangled'] in names for o in originals),'exact production D0/D1/D2 missing')
        linked=run(['/usr/bin/nm','--defined-only',exe]); entries={x.split()[-1]:x.split()[0] for x in linked.splitlines() if x.split()}; result['linked_entries']={o['mangled']:entries[o['mangled']] for o in originals}
        require(entries[originals[0]['mangled']]!=entries[originals[1]['mangled']], 'D0 must differ from nondeleting variants')
        require(entries[originals[1]['mangled']]==entries[originals[2]['mangled']], 'reviewed host D1/D2 alias changed: research required')
        text=linkmap.read_text(); map_entries={}
        for variant in [0,2]:
            symbol=originals[variant]['mangled']; section='.text.'+symbol; pos=text.rfind('\n '+section+'\n'); require(pos>=0,'selected destructor section absent '+symbol)
            chunk=text[pos:pos+len(section)+500]; require(str(a.object) in chunk, 'selected destructor not canonical object '+symbol); map_entries[symbol]=chunk
        result['selected_map_entries']=map_entries; result['host_D1_D2_alias_explicit']=True
        result['driver_calls']=run(['/usr/bin/objdump','-dr',scratch/'driver.o']) if not a.exe else 'canonical driver call closure is in supplied exe and registered compile depfile'
        if not a.exe:
            require(all(o['mangled'] in result['driver_calls'] for o in originals), 'driver must reference all exact destructor variants')
        result['entries']={o['mangled']:run(['/usr/bin/objdump','-dr','--disassemble='+o['mangled'],exe]) for o in originals}
    elif a.mode=='native':
        native=module(Path(__file__).with_name('alias_lifecycle_native.py'),'alias_native')
        observed=native.run_native(root,originals); require(observed==json.loads((data/'fixtures.json').read_text()),'native fixture drift')
        result['native']=observed; result['native_domain']='Original app ranges and D0 PLT/GOT dispatch only; Core D2 hook returns; delete boundary unmaps synthetic receiver. No native allocator execution.'
    elif a.mode=='replay':
        cases=[]
        for variant in range(3):
            got=json.loads(run([exe,str(variant)])); require(got=={'variant':variant,'receiver_frees':int(variant==0),'registered_alias_frees':2,'borrowed_frees':0,'alias_frees_before_receiver':2 if variant==0 else 0},'host ownership/lifetime mismatch'); cases.append(got)
        result['host_cases']=cases; result['host_domain']='Actual CCL ParamList/AliasParam destroys two registered aliases once and detaches observers; borrowed referent/parameter survives, remains mutable. D0 heap receiver freed after aliases; D1 stack and D2 derived-base controls do not free receiver. Test global delete delegates to std::free.'
    else:
        result['canonical_object_binding']=helper.bind(root,a.object,'uc-library/src/Presonus/AliasComponent.cpp',exe_path=a.exe,required_archive_names=('libpresonus_rm_components.a','libcorelib.a','libpresonus_core_allocator.a') if a.exe else ())
        if a.integration:
            require(a.integration.resolve()==root/'uc-library/validation/integration.json','noncanonical integration'); result['integration']={'path':str(a.integration),'sha256':digest(a.integration)}
        archive=root/'temp/core-upstream/root-integration-01/libpresonus_rm_components.a'
        require(helper.archive_contains(archive,digest(a.object),a.object.name),'RM archive exact object member absent')
        result['role_archive']={'path':str(archive),'sha256':digest(archive),'exact_member':True}
    result['originals']=originals; result['inputs']={str(p):digest(p) for p in [source,header,driver,data/'BINDINGS.json',data/'ORIGINALS.json',data/'fixtures.json',Path(__file__),Path(__file__).with_name('alias_lifecycle_native.py')]}
    result['production_object']={'path':str(a.object),'sha256':digest(a.object)}
    if exe.exists(): result['executable']={'path':str(exe),'sha256':digest(exe)}
    if linkmap.exists(): result['link_map']={'path':str(linkmap),'sha256':digest(linkmap)}
    result['passed']=True; a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(result,indent=2)+'\n'); print('AliasComponent',a.mode,'PASS')


if __name__=='__main__':
    main()
