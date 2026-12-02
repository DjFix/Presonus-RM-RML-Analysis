"""Owned local D1 validation. Never writes canonical sources or shared test outputs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import queue04_digital_pot_d1_native as native

HERE = Path('uc-library/tools/recovery')
TEST = Path('uc-library/tests/recovery/queue04_digital_pot_d1')
PROVIDER_MANIFEST = TEST/'providers.json'
DEPFILES = []
CORE_PROVENANCE = None
COMPILE_DIRECTORY = None
WORK = Path('temp/recovery-work/queue04-digital-pot-d1-canonical')
SOURCE = Path('uc-library/src/surface_panel/DigitalPotControl.cpp')
CONTROL = Path('uc-library/src/Presonus/Panel/control.cpp')
HEADER = Path('uc-library/include/presonus/surface_panel/DigitalPotControl.hpp')
REPLAY = TEST/'Replay.cpp'
EXE = WORK/'replay'
OBJECT = WORK/'app.o'
TEST_OBJECT = WORK/'test.o'
PROOF_OUT = WORK/'proof.json'
FIXTURE = TEST/'fixtures.json'
SYMBOL = native.D1
CORE = Path('temp/core-upstream/root-integration-01/upstream-core/sdk/lib/libcorelib.a')
ARCHIVE = Path('temp/core-upstream/root-integration-01/libpresonus_uc.a')
DOMAIN = 'Direct complete-object D1 in both exact ARM ELFs and direct compiled portable D1: empty global timer roster, 0/1/3 nonnull parameter bindings; actual app Control D2 execution with modeled native CCL observer boundary. Host owned and borrowed state, actual pinned CCL observer removal and retained mmap receiver storage with delete guards.'
LIMITS = ['Native removeObserver is a modeled external boundary, not execution/recovery of Core.', 'Empty timer roster only; no nonempty timer cleanup or callback reentrancy claim.', 'Portable object layout/vptr differs intentionally; no ARM ABI, binary interoperability, allocator internals or hardware claim.', 'Owned and borrowed host construction are independent source-port APIs; borrowed endpoint/context storage remains caller-owned.', 'D0/D2 companion variants receive no new identity credit. Destructor ordinary-return declaration uncertainty is inapplicable.']

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(argv):
    argv=list(map(str,argv)); print(json.dumps(argv),flush=True)
    scratch=(WORK/'tmp').resolve();scratch.mkdir(parents=True,exist_ok=True)
    env=os.environ.copy();env.update(TMPDIR=str(scratch),TMP=str(scratch),TEMP=str(scratch),PYTHONDONTWRITEBYTECODE='1')
    result=subprocess.run(argv,check=True,text=True,capture_output=True,env=env)
    if result.stdout:print(result.stdout,end='',flush=True)
    if result.stderr:print(result.stderr,file=sys.stderr,end='',flush=True)
    return result.stdout

def format_check():
    run(['uc-library/.venv/bin/clang-format','--style=file','--fallback-style=LLVM','--dry-run','--Werror',SOURCE,HEADER,REPLAY])

def compile_check():
    WORK.mkdir(parents=True,exist_ok=True)
    flags=['/usr/bin/c++','-std=c++17','-O2','-Wall','-Wextra','-Wno-multichar','-fno-rtti','-fno-sized-deallocation','-fno-lto','-Iuc-library/include','-isystem','third_party/ccl-framework','-Ulinux']
    records=[]
    for key,source in [('app',SOURCE),('control',CONTROL),('test',REPLAY)]:
        obj=WORK/(key+'.o'); dep=WORK/(key+'.d')
        argv=[*flags,'-MD','-MF',dep,'-c',source,'-o',obj]
        run(argv)
        dependencies=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1])
        records.append(dict(argv=list(map(str,argv)),source=str(source),object=str(obj),dependencies={p:digest(p) for p in dependencies}))
    argv=['/usr/bin/c++',WORK/'app.o',WORK/'control.o',WORK/'test.o',ARCHIVE,CORE,'-pthread','-ldl','-lm','-Wl,-Map,'+str(WORK/'link.map'),'-o',EXE]
    run(argv)
    (WORK/'build.json').write_text(json.dumps(dict(compiles=records,link_argv=list(map(str,argv)),archives={str(p):digest(p) for p in [ARCHIVE,CORE]},executable_sha256=digest(EXE)),indent=2)+'\n')

def symbols_check():
    symbols=run(['nm','--defined-only',OBJECT])
    rows=[line for line in symbols.splitlines() if line.split()[-1:]==[SYMBOL]]
    assert len(rows)==1 and rows[0].split()[-2] in ['T','W']
    undefined=run(['nm','--undefined-only',TEST_OBJECT])
    assert any(line.split()[-1:]==[SYMBOL] for line in undefined.splitlines())
    asm=run(['objdump','-dr','--disassemble='+SYMBOL,OBJECT])
    # With current compiler D1 aliases D2; nm retains both identities.
    reloc=run(['objdump','-dr',OBJECT])
    assert '<'+SYMBOL+'>:' in asm
    assert '_ZN8Presonus5Panel7ControlD2Ev' in asm
    assert '_ZdlPv' not in asm and '_ZdlPvm' not in asm
    return dict(exact_symbol=rows[0],test_undefined_route=SYMBOL,d1_assembly=asm,object_sha256=digest(OBJECT))

def replay_check():
    fixture=native.generate()
    assert fixture==json.loads(FIXTURE.read_text())
    symbols=symbols_check()
    actual=run([EXE])
    expected=''.join(f'{mode} {count} observers removed, receiver retained\n' for mode in ['owned','borrowed'] for count in [0,1,3])
    assert actual==expected
    format_check()
    sources={str(p):digest(p) for p in [SOURCE,CONTROL,HEADER,REPLAY,HERE/'queue04_digital_pot_d1_native.py',Path(__file__).resolve().relative_to(Path.cwd().resolve()),native.HELPER]}
    provider_manifest = json.loads(PROVIDER_MANIFEST.read_text())
    for path, expected_hash in provider_manifest['repository_bindings'].items():
        assert digest(path) == expected_hash, ('Changed accepted/provider input', path)
    closure = []
    for depfile in DEPFILES:
        paths = shlex.split(depfile.read_text().replace('\\\n', ' ').split(':', 1)[1])
        deps = {}
        system_deps = {}
        installed_core_bindings = {}
        for path in paths:
            raw = Path(path)
            assert COMPILE_DIRECTORY is not None, 'Actual compile directory is required to resolve dependencies'
            resolved = (raw if raw.is_absolute() else COMPILE_DIRECTORY/raw).resolve()
            assert resolved.is_file(), ('Missing actual compile dependency', str(resolved))
            actual_hash = digest(resolved)
            if resolved.is_relative_to(Path.cwd()):
                relative = str(resolved.relative_to(Path.cwd()))
                deps[relative] = actual_hash
                marker = '/include/presonus-core-5/'
                if marker in str(resolved):
                    logical = 'third_party/ccl-framework/' + str(resolved).split(marker, 1)[1]
                    assert provider_manifest['repository_bindings'].get(logical) == deps[relative], ('Installed Core differs from pinned source', relative, logical)
                    installed_core_bindings[relative] = logical
                if relative.startswith('third_party/ccl-framework/'):
                    assert provider_manifest['repository_bindings'].get(relative) == deps[relative], ('Unbound Core dependency', relative)
            else:
                system_deps[str(resolved)] = actual_hash
        closure.append(dict(depfile=str(depfile), sha256=digest(depfile), compile_directory=str(COMPILE_DIRECTORY), repository_dependencies=deps, system_dependencies=system_deps, installed_core_source_bindings=installed_core_bindings))
    if EXE != WORK/'replay':
        assert len(DEPFILES) == 3 and CORE_PROVENANCE and COMPILE_DIRECTORY, 'Canonical mode requires actual app/control/test depfiles, explicit compile directory and Core provenance'
    if CORE_PROVENANCE:
        assert json.loads(CORE_PROVENANCE.read_text())['upstream_commit'] == provider_manifest['core_commit']
    sources.update({str(PROVIDER_MANIFEST): digest(PROVIDER_MANIFEST)})
    proof=dict(version=1,utc=datetime.now(timezone.utc).isoformat(),validation_domain=DOMAIN,limitations=LIMITS,original_ranges=fixture['rows'],native_cases=6,portable_cases=6,portable_stdout=actual,symbols=symbols,fixture_sha256=digest(FIXTURE),sources=sources,build=json.loads((WORK/'build.json').read_text()) if EXE == WORK/'replay' else {'canonical_exe':str(EXE),'canonical_exe_sha256':digest(EXE),'canonical_object':str(OBJECT),'canonical_test_object':str(TEST_OBJECT)},formatter_version=run(['uc-library/.venv/bin/clang-format','--version']).strip(),compiler_version=run(['/usr/bin/c++','--version']).splitlines()[0],unicorn_version=native.__version__,actual_dependency_closure=closure,provider_manifest_sha256=digest(PROVIDER_MANIFEST),core_provenance={'path':str(CORE_PROVENANCE),'sha256':digest(CORE_PROVENANCE)} if CORE_PROVENANCE else None,canonical_global_integration_binding='Root binds separately after actual09 completion; no current08 evidence relabeled',replay_passed=True,cpp_differential_passed=True,compiled_mangled_names_matched=True,original_arm_abi_verified=False,hardware_verified=False,readiness_admitted=False)
    PROOF_OUT.parent.mkdir(parents=True,exist_ok=True)
    PROOF_OUT.write_text(json.dumps(proof,indent=2)+'\n')
    print('PASS 6 direct native D1 cases and 6 portable direct D1 cases')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['native','format','compile','symbols','replay'])
    for key in ['exe','object','test-object','fixture','proof-out']:ap.add_argument('--'+key,type=Path)
    ap.add_argument('--depfile',type=Path,action='append',default=[])
    ap.add_argument('--provider-manifest',type=Path,default=PROVIDER_MANIFEST)
    ap.add_argument('--core-provenance',type=Path)
    ap.add_argument('--compile-directory',type=Path)
    args=ap.parse_args()
    DEPFILES=args.depfile;PROVIDER_MANIFEST=args.provider_manifest;CORE_PROVENANCE=args.core_provenance;COMPILE_DIRECTORY=args.compile_directory.resolve() if args.compile_directory else None
    EXE=args.exe or EXE; OBJECT=args.object or OBJECT; TEST_OBJECT=args.test_object or TEST_OBJECT; FIXTURE=args.fixture or FIXTURE; PROOF_OUT=args.proof_out or PROOF_OUT
    if args.mode=='native':
        value=native.generate()
        if FIXTURE.exists():assert value==json.loads(FIXTURE.read_text())
        else:FIXTURE.write_text(json.dumps(value,indent=2)+'\n')
        print('PASS 6 direct native D1 cases')
    elif args.mode=='format':format_check()
    elif args.mode=='compile':compile_check()
    elif args.mode=='symbols':symbols_check()
    else:replay_check()
