"""Bounded D0 integration replay. All mutable output goes to explicit scratch."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import time

TARGET = '_ZN28FileRequestCompletionHandlerD0Ev'
SIBLING = '_ZN28FileRequestCompletionHandlerD1Ev'
DOMAIN = 'RM 13731 exact D0 on an empty same-address portable heap receiver; unsized same-receiver host deallocation and genuine CCL base virtual lifecycle; original ARM D0/provider execution with controlled free boundary. Callback and original object layout unresolved.'
parser = argparse.ArgumentParser()
parser.add_argument('operation', choices=['format','compile','symbols','native','replay','seal'])
parser.add_argument('--repository', type=Path, default=Path(__file__).resolve().parents[4])
parser.add_argument('--source-root', type=Path)
parser.add_argument('--scratch', type=Path, required=True)
parser.add_argument('--exe', type=Path)
parser.add_argument('--object', type=Path)
parser.add_argument('--fixtures', type=Path)
parser.add_argument('--integration', type=Path)
parser.add_argument('--canonical-build', type=Path)
parser.add_argument('--completed', type=Path)
args = parser.parse_args()
assert not args.integration or args.operation == 'seal', 'integration binding belongs to post-run seal only'
ROOT = args.repository.resolve()
os.environ['FRCH_REPOSITORY'] = str(ROOT)
SRC = (args.source_root or ROOT).resolve()
WORK = args.scratch.resolve()
assert WORK.is_relative_to(ROOT / 'temp'), 'scratch must be repository temp/'
WORK.mkdir(parents=True, exist_ok=True)
for name in ['TMPDIR','TMP','TEMP']:
    os.environ[name] = str(WORK / 'tmp')
(WORK / 'tmp').mkdir(exist_ok=True)
BASE = SRC / 'uc-library/tests/recovery/file_request_completion_d0'
assert Path(__file__).resolve() == (BASE/'check.py').resolve(), 'executed producer differs from source-root binding'
SOURCE = SRC / 'uc-library/src/FileRequestCompletionHandler.cpp'
HEADER = SRC / 'uc-library/include/presonus/FileRequestCompletionHandler.hpp'
SDK = ROOT / 'temp/core-upstream/root-integration-01/upstream-core/sdk'
PROVIDER = ROOT / 'third_party/ccl-framework'
NATIVE_INPUTS = [ROOT / 'rootfs/RML16AI_Rack_13731/home/root/mixer', ROOT / 'temp/recovery-work/control10x20-after-4fed70d11/packeting/g02-offline-runtime-supplement01/SUPPLEMENT.json', ROOT / 'temp/recovery-work/control10x20-after-4fed70d11/packeting/g02-offline-runtime-supplement01/rootfs/RML16AI_Rack_13731/usr/lib/libstdc++.so.6.0.10']
ARCHIVES = [SDK / 'lib/libcorelib.a', SDK / 'lib/libpresonus_core_allocator.a']
SHARED = [ROOT / 'temp/core-upstream/root-integration-01' / ('libpresonus_' + n + '.a') for n in ['uc','cs18_components','rm_components']]
EXE = (args.exe or WORK / 'replay').resolve()
OBJ = (args.object or WORK / 'production.o').resolve()
FIX = (args.fixtures or BASE / 'fixtures.json').resolve()
FORMAT = ROOT / 'uc-library/.venv/bin/clang-format'
COMMANDS = []

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def bound(paths):
    return {str(p):sha(p) for p in paths}

def run(argv):
    start = time.monotonic()
    r = subprocess.run(list(map(str,argv)), cwd=ROOT, text=True, capture_output=True)
    COMMANDS.append({'argv':list(map(str,argv)), 'cwd':str(ROOT), 'seconds':time.monotonic()-start, 'returncode':r.returncode, 'stdout':r.stdout, 'stderr':r.stderr})
    if r.returncode:
        (WORK / ('failure-' + args.operation + '.json')).write_text(json.dumps(COMMANDS,indent=2)+'\n')
        raise RuntimeError(r.stderr or r.stdout)
    return r.stdout

def inputs():
    return bound([SOURCE, HEADER, BASE/'Replay.cpp', BASE/'ProviderAnchor.cpp', BASE/'check.py', BASE/'native.py', FIX, *ARCHIVES, *SHARED, *NATIVE_INPUTS])

def load(kind):
    r=json.loads((WORK/(kind+'.json')).read_text())
    assert r['passed'] and r['inputs']==inputs(), 'stale '+kind
    for p,h in r.get('outputs',{}).items():
        assert sha(p)==h, 'changed output '+p
    for rows in r.get('result',{}).get('closures',{}).values():
        for row in rows:
            assert sha(row['path'])==row['sha256'], 'stale transitive header'
            if 'pinned_upstream' in row:
                q=row['pinned_upstream']; assert sha(q['path'])==q['sha256']
    canonical=r.get('result',{}).get('canonical_build_evidence',{})
    for key in ['link_map','link_file','link_inputs']:
        for p,h in canonical.get(key,{}).items():
            assert sha(p)==h, 'stale canonical '+key
    for rows in canonical.get('dependency_closures',{}).values():
        for row in rows:
            assert sha(row['path'])==row['sha256'], 'stale canonical header'
            if 'pinned_upstream' in row:
                q=row['pinned_upstream']; assert sha(q['path'])==q['sha256']
    return r

def closure(depfile, cwd=ROOT):
    # GCC make dependency syntax: escaped whitespace is resolved with shlex,
    # physical backslash-newline continuations are removed before tokenization.
    raw=Path(depfile).read_text().replace('\\\n',' ')
    deps=shlex.split(raw.split(':',1)[1])
    assert deps, 'empty dependency closure'
    result=[]
    for value in deps:
        p=Path(value)
        p=(p if p.is_absolute() else cwd/p).resolve()
        assert p.is_file(), 'missing dependency '+str(p)
        row={'path':str(p),'sha256':sha(p)}
        sdk_headers=(SDK/'include/presonus-core-5').resolve()
        if p.is_relative_to(sdk_headers):
            upstream=PROVIDER/p.relative_to(sdk_headers)
            assert upstream.is_file() and sha(upstream)==sha(p), 'SDK/upstream mismatch '+str(p)
            row['pinned_upstream']={'path':str(upstream),'sha256':sha(upstream)}
        result.append(row)
    assert any('pinned_upstream' in row for row in result), 'no mapped Core headers'
    return result

def exact_symbols(path):
    syms={}
    for line in run(['nm','-P',path]).splitlines():
        parts=line.split()
        if len(parts)>=2: syms[parts[0]]=parts[1:]
    for name in [TARGET,SIBLING]:
        assert name in syms and syms[name][0] in ['T','W'], 'missing exact definition '+name
    code=run(['objdump','-dr','--disassemble='+TARGET,path])
    assert '<'+TARGET+'>:' in code
    assert '_ZdlPv' in code and '_ZdlPvm' not in code, 'unsized delete required'
    return {'exact_defined':{n:syms[n] for n in [TARGET,SIBLING]},'disassembly':code}

before=inputs()
result={}
outputs={}
if args.operation=='format':
    result['formatter_version']=run([FORMAT,'--version']).strip()
    run([FORMAT,'--style=file','--fallback-style=LLVM','--dry-run','--Werror',SOURCE,HEADER,BASE/'Replay.cpp',BASE/'ProviderAnchor.cpp'])
elif args.operation=='compile':
    assert OBJ.is_relative_to(WORK) and EXE.is_relative_to(WORK), 'compile outputs must be owned'
    flags=['g++','-std=c++20','-O2','-fno-rtti','-fno-lto','-fno-sized-deallocation','-I'+str(SRC/'uc-library/include'),'-I'+str(SDK/'include/presonus-core-5')]
    result['compiler']=run(['g++','--version']).splitlines()[0]
    result['closures']={}
    objects=[]
    for source,obj in [(SOURCE,OBJ),(BASE/'Replay.cpp',WORK/'Replay.o'),(BASE/'ProviderAnchor.cpp',WORK/'ProviderAnchor.o')]:
        dep=obj.with_suffix('.d')
        run([*flags,'-MD','-MF',dep,'-c',source,'-o',obj])
        result['closures'][str(dep)]=closure(dep)
        outputs.update(bound([obj,dep]))
        objects.append(obj)
    linkmap=WORK/'replay.map'
    run(['g++',*objects,*ARCHIVES,'-Wl,--wrap=_ZdlPv','-Wl,--no-demangle','-Wl,-Map,'+str(linkmap),'-o',EXE])
    assert TARGET in linkmap.read_text() and str(OBJ) in linkmap.read_text(), 'missing map identity/input'
    result['link_map']=bound([linkmap])
    outputs.update(bound([linkmap]))
    outputs.update(bound([EXE]))
    result['link_inputs']=bound([*objects,*ARCHIVES])
elif args.operation=='symbols':
    compiled=load('compile')
    result['production']=exact_symbols(OBJ)
    result['executable']=exact_symbols(EXE)
    main=run(['objdump','-d','--disassemble=main',EXE])
    assert any('call' in line and '<'+TARGET+'>' in line for line in main.splitlines()), 'executed main lacks direct exact D0 entry'
    result['executed_entry_main_disassembly']=main
    result['D1_alias_attribution']='D1 and D2 may be compiler aliases; only D0 original admitted in scope. Exact object/executable addresses recorded.'
    outputs.update(bound([OBJ,EXE]))
elif args.operation=='native':
    result['versions']=run([ROOT/'uc-library/.venv/bin/python','-B','-c','import unicorn, elftools; print(unicorn.__version__, elftools.__version__)']).strip()
    result['stdout']=run([ROOT/'uc-library/.venv/bin/python','-B',BASE/'native.py','--fixtures',FIX])
    result['fixture']=json.loads(FIX.read_text())
elif args.operation=='replay':
    canonical={}
    if args.canonical_build:
        build=args.canonical_build.resolve()
        assert args.exe and args.object, 'canonical replay needs explicit exe/object'
        assert EXE.is_relative_to(build) and OBJ.is_relative_to(build)
        link=build/'CMakeFiles/FileRequestCompletionLifecycleReplay.dir/link.txt'
        tokens=shlex.split(link.read_text())
        def link_path(token):
            value=Path(token)
            return (value if value.is_absolute() else build/value).resolve()
        linked=[link_path(t) for t in tokens if t.endswith(('.a','.o'))]
        archive=build/'libpresonus_rm_components.a'
        assert archive in linked and all(p.is_file() for p in linked)
        output=link_path(tokens[tokens.index('-o')+1])
        assert output==EXE, 'canonical link output differs from executed executable'
        assert '-Wl,--wrap=_ZdlPv' in tokens
        linkmap=build/'FileRequestCompletionLifecycleReplay.map'
        assert '-Wl,-Map,'+str(linkmap) in tokens and '-Wl,--no-demangle' in tokens
        assert TARGET in linkmap.read_text() and 'FileRequestCompletionHandler.cpp.o' in linkmap.read_text()
        import subprocess as sp
        member=sp.run(['ar','p',str(archive),'FileRequestCompletionHandler.cpp.o'],check=True,capture_output=True).stdout
        assert hashlib.sha256(member).hexdigest()==sha(OBJ), 'archive member differs from canonical object'
        deps=[Path(str(OBJ)+'.d'),build/'CMakeFiles/FileRequestCompletionLifecycleReplay.dir/tests/recovery/file_request_completion_d0/Replay.cpp.o.d',build/'CMakeFiles/FileRequestCompletionLifecycleReplay.dir/tests/recovery/file_request_completion_d0/ProviderAnchor.cpp.o.d']
        canonical={'link_map':bound([linkmap]),'link_argv':tokens,'link_cwd':str(build),'link_file':bound([link]),'link_inputs':bound(linked),'dependency_closures':{str(d):closure(d, build) for d in deps},'production':exact_symbols(OBJ),'executable':exact_symbols(EXE)}
        main=run(['objdump','-d','--disassemble=main',EXE])
        assert any('call' in line and '<'+TARGET+'>' in line for line in main.splitlines())
        run([FORMAT,'--style=file','--fallback-style=LLVM','--dry-run','--Werror',SOURCE,HEADER,BASE/'Replay.cpp',BASE/'ProviderAnchor.cpp'])
        run([ROOT/'uc-library/.venv/bin/python','-B',BASE/'native.py','--fixtures',FIX])
    else:
        load('compile')
        load('symbols')
        load('native')
    numbers=list(map(int,run([EXE]).split()))
    assert numbers==[1,1,2,0], numbers
    fixture=json.loads(FIX.read_text())
    assert len(fixture['deleting_events'])==1 and fixture['deleting_events'][0]['heap_released']
    result={'case_count':1,'direct_D0_same_receiver_release':numbers[0],'genuine_base_virtual_release':numbers[1],'derived_destructors':numbers[2],'callback_calls':numbers[3],'executed_executable':{'path':str(EXE),'sha256':sha(EXE)},'canonical_build_evidence':canonical, 'local_receipts':{} if args.canonical_build else {'compile':sha(WORK/'compile.json'),'native':sha(WORK/'native.json')}}
    outputs.update(bound([OBJ,EXE]))
else:
    receipts={name:load(name) for name in (['replay'] if args.canonical_build else ['format','compile','symbols','native','replay'])}
    # Seal existing successful receipts without rerunning compilation or execution.
    result={'domain':DOMAIN,'receipts':{n:{'path':str(WORK/(n+'.json')),'sha256':sha(WORK/(n+'.json'))} for n in receipts},'original':json.loads(FIX.read_text()),'case_count':1,'sources':bound([SOURCE,HEADER]),'original_function_verified':False,'hardware_verified':False,'portable_scope_only':True,'shared_archives_unchanged':True}
    if args.integration:
        assert args.integration.is_file(), 'explicit integration missing'
        integration=json.loads(args.integration.read_text())
        assert args.completed and args.completed.is_file(), 'post-run seal needs completed receipt'
        completed=json.loads(args.completed.read_text())
        assert integration.get('ctest_passed') is True and integration.get('platform')=='linux'
        assert completed.get('passed') is True and completed.get('platform')=='linux'
        assert completed['test_suites']==integration['test_suites']>0
        assert all(c.get('returncode')==0 for c in completed['commands'])
        assert any(c.get('label')=='tests' and any(Path(a).name=='ctest' for a in c['argv']) for c in completed['commands']), 'missing successful CTest execution'
        testlog=ROOT/integration['test_log']
        assert testlog.parent.resolve()==args.completed.parent.resolve(), 'completion/log generation mismatch'
        assert sha(testlog)==integration['test_log_sha256']
        assert 'FileRequestCompletionLifecycleReplay' in testlog.read_text(), 'target absent from full run log'
        for p in [SOURCE,HEADER,BASE/'Replay.cpp',BASE/'ProviderAnchor.cpp',BASE/'check.py',BASE/'native.py',FIX]:
            key=str(p.relative_to(SRC/'uc-library'))
            assert integration['files'].get(key)==sha(p), 'target input not covered by current integration: '+key
        result['completed_binding']=bound([args.completed])
        result['current_run_consistency']={'platform':'linux','test_suites':integration['test_suites'],'target_inputs_match':True,'test_log':bound([testlog])}
        result['post_run_integration_binding']=bound([args.integration])
        result['integration_binding_scope']='Post-run sealer binding only; CTest receipt does not claim current-run integration.'
assert before==inputs(), 'bound input changed during operation'
receipt={'operation':args.operation,'passed':True,'timestamp':datetime.datetime.now(datetime.timezone.utc).isoformat(),'domain':DOMAIN,'inputs':before,'outputs':outputs,'commands':COMMANDS,'result':result}
(WORK/(args.operation+'.json')).write_text(json.dumps(receipt,indent=2)+'\n')
print(args.operation+': passed; '+DOMAIN)
