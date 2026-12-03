"""Canonical existing-handler lifecycle replay; writes only explicit test scratch.
Successor of the hash-bound local producer; no historical proposal lookup.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
NAMES = ['_ZN8Presonus5Panel15PresetComponent24StorageCompletionHandlerD' + str(v) + 'Ev' for v in (0, 1)]
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--executable', required=True)
    p.add_argument('--object', required=True)
    p.add_argument('--driver-object', required=True)
    p.add_argument('--integration', required=True)
    p.add_argument('--fixtures', required=True)
    p.add_argument('--fixtures-sha256', required=True)
    p.add_argument('--out', required=True)
    a = p.parse_args()
    out = Path(a.out).resolve()
    assert out.is_relative_to(ROOT/'temp/test-work')
    assert Path(a.integration).resolve() == ROOT/'uc-library/validation/integration.json'
    fixture_path = Path(a.fixtures).resolve()
    assert fixture_path == HERE/'fixtures.json'
    assert sha(fixture_path) == a.fixtures_sha256
    fixture = json.loads(fixture_path.read_text())
    sys.path.insert(0,str(ROOT/'uc-library/tools/recovery'))
    import canonical_compile_bindings
    binding = canonical_compile_bindings.bind(ROOT, Path(a.object),
        'uc-library/src/Presonus/Panel/PresetComponent.cpp', exe_path=Path(a.executable),
        required_provider_sources=('third_party/ccl-framework/core/portable/corefile.h',),
        required_archive_names=('libpresonus_rm_components.a','libcorelib.a','libpresonus_core_allocator.a'))
    driver = Path(a.driver_object).resolve()
    assert driver == ROOT/'temp/core-upstream/root-integration-01/CMakeFiles/preset_storage_handler_lifecycle.dir/tests/recovery/preset_storage_handler_lifecycle/Replay.cpp.o'
    assert driver.is_file() and driver.with_name(driver.name+'.d').is_file()
    compile_rows = json.loads((ROOT/binding['build']/'compile_commands.json').read_text())
    driver_source = HERE/'Replay.cpp'
    rows = [r for r in compile_rows if canonical_compile_bindings.absolute(r['file'],Path(r['directory'])) == driver_source]
    assert len(rows)==1
    row=rows[0];directory=Path(row['directory']).resolve()
    assert canonical_compile_bindings.output_path(canonical_compile_bindings.arguments(row),directory,row.get('output'))==driver
    driver_deps=canonical_compile_bindings.make_dependencies(driver.with_name(driver.name+'.d'),directory,driver)
    assert driver_source in driver_deps
    assert all(p.is_file() and p.stat().st_mtime_ns <= driver.stat().st_mtime_ns for p in driver_deps)
    driver_dependency_hashes={str(p):sha(p) for p in driver_deps}
    assert any(p.is_absolute() and not p.is_relative_to(ROOT) for p in driver_deps), 'Full system-header MD closure required'
    direct_link_objects={canonical_compile_bindings.absolute(t,ROOT/binding['build']) for t in binding['link']['argv'] if t.endswith(('.o','.obj'))}
    assert driver in direct_link_objects
    commands = []
    def run(argv):
        r = subprocess.run(list(map(str,argv)),cwd=ROOT,capture_output=True,text=True,timeout=60)
        commands.append(dict(argv=list(map(str,argv)),returncode=r.returncode,stdout=r.stdout,stderr=r.stderr))
        assert r.returncode==0,commands[-1]
        return r.stdout
    symbols = run(['nm','--defined-only',a.object])
    for name in NAMES:
        hits=[line.split() for line in symbols.splitlines() if line.split()[-1]==name]
        assert len(hits)==1 and hits[0][-2] in ('T','W'),name
    relocation = run(['objdump','-dr',driver])
    for name in NAMES:
        assert any(name in line and 'R_X86_64_' in line for line in relocation.splitlines()),name
    vtable = run(['objdump','-r','-j','.data.rel.ro.local._ZTVN8Presonus5Panel15PresetComponent24StorageCompletionHandlerE',a.object])
    assert all(name in vtable for name in NAMES)
    spec=importlib.util.spec_from_file_location('handler_oracle',HERE/'oracle.py')
    oracle=importlib.util.module_from_spec(spec);spec.loader.exec_module(oracle)
    assert oracle.generate(fixture)==fixture
    assert len(fixture['cases'])==4
    for mode in (0,1,2):
        assert run([Path(a.executable).resolve(),str(mode)]) == f'{mode} 1 owner-preserved\n'
    formatter=ROOT/'uc-library/.venv/bin/clang-format'
    run([formatter,'--style=file','--fallback-style=LLVM','--dry-run','--Werror',HERE/'Replay.cpp'])
    proof=dict(version=1,created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        scope='Fresh canonical validation of existing implementations; no production reconstruction.',
        native_case_count=4,host_case_count=3,originals=fixture['ranges'],
        native_observations=fixture['cases'],actual_canonical_compile_binding=binding,
        driver_object=dict(path=str(driver.relative_to(ROOT)),sha256=sha(driver),depfile_sha256=sha(driver.with_name(driver.name+'.d'))),
        sources={str(path.relative_to(ROOT)):sha(path) for path in [HERE/'Replay.cpp',HERE/'oracle.py',HERE/'replay.py',fixture_path]},
        driver_dependency_hashes=driver_dependency_hashes,driver_compile_entry=row,
        integration=dict(path=a.integration,sha256=sha(a.integration)),commands=commands,
        formatter_version=run([formatter,'--version']).strip(),
        cpp_compiled=True,compiled_mangled_names_matched=True,cpp_differential_passed=True,
        original_arm_abi_verified=False,hardware_verified=False,readiness_admitted=False,
        limitations=[fixture['limitation'],'Factory ordinary return declaration and original class/provider layout remain unresolved. Host direct exact-symbol ABI probes do not establish original ARM ABI.'])
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(proof,indent=2)+'\n')

if __name__=='__main__':main()
