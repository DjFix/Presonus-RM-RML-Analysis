"""Bound existing formatter D0 validation; never builds production source or admits."""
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


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require(value, message):
    if not value:
        raise ValueError(message)


def host_observations(name, output):
    lines = output.strip().splitlines()
    if name == 'ChGainFormatter':
        rows = [list(map(int, x.split())) for x in lines]
        require(len(rows) == 3 and all(len(r) == 4 for r in rows), 'gain rows')
        require(len({r[0] for r in rows}) == 3 and all(r[0] for r in rows), 'gain receivers')
        require(rows[0][1:] == [0, 0, 0], 'gain D1')
        require(all(r[1] == 1 and r[2] == 1 and r[3] > 0 for r in rows[1:]), 'gain D0')
        require(rows[1][3] == rows[2][3], 'gain sizes')
    elif name == 'ChDelayFormatter':
        require(lines[0] == 'D1 control 0' and len(lines) == 3, 'delay D1')
        rows = [list(map(int, x.split()[1:])) for x in lines[1:]]
        require(all(x.startswith('D0 ') for x in lines[1:]), 'delay labels')
        require(all(len(r) == 5 and r[0] == r[1] and r[0] and r[2]+r[3] == 1 and (r[3] == 0 or r[4] > 0) for r in rows), 'delay D0')
        require(rows[0][0] != rows[1][0], 'delay receivers')
    elif name == 'ChHPFFormatter':
        rows = [list(map(int, x.split())) for x in lines]
        require(len(rows) == 2 and all(len(r) == 9 for r in rows), 'HPF rows')
        require(all(r[1] == r[2] and r[1] and r[3] == 1 and r[5] == (r[6] if r[4] else 0) and r[8] == 0 for r in rows), 'HPF D0/D1')
        require(rows[0][1] != rows[1][1], 'HPF receivers')
    elif name == 'EarlyRefFormatter':
        require(len(lines) == 4 and lines[0].startswith('control ') and lines[-1].startswith('providers\t'), 'early rows')
        require(lines[0].split()[2:] == ['0','0','0'], 'early D1')
        rows = [x.split() for x in lines[1:3]]
        require([r[0] for r in rows] == ['client','server'], 'early labels')
        require(all(len(r) == 7 and int(r[2])+int(r[3]) == 1 and int(r[4]) == 1 and (int(r[2]) == 0 or r[5] == r[6]) for r in rows), 'early D0/free')
        require(rows[0][1] != rows[1][1], 'early receivers')
    elif name == 'GeqFreqFormatter':
        require(len(lines) == 5, 'geq rows')
        rows = [[int(x.split()[0],16), *map(int,x.split()[1:])] for x in lines[:4]]
        size = int(lines[-1]); require(size > 0 and len({r[0] for r in rows}) == 4, 'geq receivers')
        require(all(len(r) == 3 and r[0] and r[1] == (1 if i%2 == 0 else 0) and r[2] == (size if i%2 == 0 else 0) for i,r in enumerate(rows)), 'geq D0/D1')
    else:
        raise ValueError(name)
    return {'stdout': output, 'positive_cases': 2, 'negative_D1_cases': 2 if name in ('ChHPFFormatter','GeqFreqFormatter') else 1}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['format','compile','symbols','native','host'])
    for key in ('root','inputs','bindings','driver','object','scratch','out'):
        p.add_argument('--'+key, type=Path, required=True)
    p.add_argument('--class', dest='name', required=True)
    p.add_argument('--role', choices=['client','server'], required=True)
    p.add_argument('--exe', type=Path)
    args = p.parse_args(); root = args.root.resolve(); os.chdir(root)
    scratch = args.scratch.resolve(); require(scratch.is_relative_to(root/'temp'), 'scratch outside project temp')
    scratch.mkdir(parents=True,exist_ok=True); tmp = scratch/'compiler-tmp'; tmp.mkdir(exist_ok=True)
    os.environ.update(TMPDIR=str(tmp), TMP=str(tmp), TEMP=str(tmp), PYTHONDONTWRITEBYTECODE='1')
    logs = []; proof = {'mode':args.mode,'class':args.name,'role':args.role,'executed_commands':logs,'readiness_credit':False}
    def run(argv):
        start=time.monotonic(); result=subprocess.run(list(map(str,argv)),cwd=root,text=True,capture_output=True)
        logs.append({'argv':list(map(str,argv)),'returncode':result.returncode,'seconds':time.monotonic()-start,'stdout':result.stdout,'stderr':result.stderr})
        require(result.returncode == 0, str(argv)+'\n'+result.stdout+result.stderr); return result.stdout
    bound = json.loads(args.bindings.read_text())
    for path, expected in bound.items(): require(digest(root/path)==expected, 'Changed input '+path)
    source=root/f'uc-library/src/Presonus/Mixer/{args.name}.cpp'; header=root/f'uc-library/include/presonus/mixer/{args.name}.hpp'
    data=json.loads(args.inputs.read_text())[args.name]; original=next(x for x in data['originals'] if x['role']==args.role)
    symbol=original['mangled']; exe=args.exe.resolve() if args.exe else scratch/'replay'; linkmap=Path(str(exe)+'.map')
    if args.mode == 'format':
        proof['formatter_version']=run([root/'uc-library/.venv/bin/clang-format','--version']).strip()
        run([root/'uc-library/.venv/bin/clang-format','--style=file','--fallback-style=LLVM','--dry-run','--Werror',source,header,args.driver])
    elif args.mode == 'compile':
        obj=scratch/'driver.o'; build=root/'temp/core-upstream/root-integration-01'
        run(['/usr/bin/c++','-std=c++17','-O0','-fno-lto','-UNDEBUG','-Iuc-library/include','-Ithird_party/ccl-framework','-MD','-MF',str(obj)+'.d','-c',args.driver,'-o',obj])
        facade=build/('libpresonus_cs18_components.a' if args.role=='client' else 'libpresonus_rm_components.a')
        providers=[facade,build/'upstream-core/build/artifacts/linux/Release/libcorelib.a',build/'upstream-core/build/libpresonus_core_allocator.a']
        run(['/usr/bin/c++',args.object,obj,'-Wl,--wrap=_ZdlPv','-Wl,--wrap=_ZdlPvm','-Wl,-Map='+str(linkmap),'-Wl,--start-group',*providers,'-Wl,--end-group','-lm','-ldl','-lpthread','-o',exe])
        proof['link_inputs']={str(x):digest(x) for x in [args.object,obj,*providers]}
        helper=load_module(root/'uc-library/tools/recovery/canonical_compile_bindings.py','bindings')
        deps=helper.make_dependencies(Path(str(obj)+'.d'),root,obj)
        proof['driver_dependencies']={str(x):digest(x) for x in deps}
        proof['compiler_version']=run(['/usr/bin/c++','--version']).splitlines()[0]
    elif args.mode == 'symbols':
        symbols=run(['/usr/bin/nm','--defined-only',args.object]); names={x.split()[-1] for x in symbols.splitlines() if x.split()}
        require(all(symbol.replace('D0Ev',v+'Ev') in names for v in ['D0','D1','D2']), 'exact production destructor variants missing')
        text=linkmap.read_text(); section='.text.'+symbol; pos=text.rfind('\n '+section+'\n'); require(pos>=0,'selected D0 section missing')
        chunk=text[pos:pos+len(section)+500]; require(str(args.object) in chunk and str(scratch/'driver.o') not in chunk.split('\n')[2], 'D0 does not originate from canonical object')
        proof['selected_D0_map_entry']=chunk; proof['symbols']=symbols
        proof['executed_entry']=run(['/usr/bin/objdump','-dr','--disassemble='+symbol,exe])
        require('_ZdlPv' in proof['executed_entry'], 'D0 delete route absent')
    elif args.mode == 'native':
        native=load_module(Path(__file__).with_name('formatter_d0_native_allocator.py'),'native_allocator')
        role=next(x for x in data['roles'] if x['anchor']==original['anchor'])
        proof['native']=native.run_role(root,original,data['captured_arm_allocator_inputs'][args.role],role,0x50000000 if args.role=='client' else 0x51000000)
    else:
        proof['host']=host_observations(args.name,run([exe]))
    proof['inputs']={str(x):digest(x) for x in [args.inputs,args.bindings,args.driver,source,header,Path(__file__),Path(__file__).with_name('formatter_d0_native_allocator.py')]}
    proof['original']=original; proof['production_object']={'path':str(args.object),'sha256':digest(args.object)}
    if exe.exists(): proof['executable']={'path':str(exe),'sha256':digest(exe)}
    if linkmap.exists(): proof['link_map']={'path':str(linkmap),'sha256':digest(linkmap)}
    proof['passed']=True; args.out.parent.mkdir(parents=True,exist_ok=True); args.out.write_text(json.dumps(proof,indent=2)+'\n')
    print(args.mode,args.name,args.role,'PASS')


if __name__ == '__main__':
    main()
