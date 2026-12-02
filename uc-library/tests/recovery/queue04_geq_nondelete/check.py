"""Bounded exact GEQ D1/D2 acceptance entry point; no production edits."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import time
import importlib.util
import shlex

BASE = Path(__file__).resolve().parent
ROOT = Path.cwd()
BUILD = Path("temp/core-upstream/root-integration-01")
SDK = BUILD / "upstream-core/sdk"
FORMAT = ["uc-library/.venv/bin/clang-format", "--style=file", "--fallback-style=LLVM", "--dry-run", "--Werror", str(BASE / "Replay.cpp")]
OUTPUT = BASE
EXE = BASE / "replay"
SYMBOLS = ["_ZN8Presonus5Mixer12GEQComponentD1Ev", "_ZN8Presonus5Mixer12GEQComponentD2Ev"]

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(name, value): (OUTPUT / name).write_text(json.dumps(value, indent=2) + "\n")
def command(argv, label):
    start = datetime.datetime.now(datetime.timezone.utc).isoformat(); now=time.monotonic()
    r=subprocess.run(list(map(str,argv)),text=True,capture_output=True)
    record=dict(argv=list(map(str,argv)),start_utc=start,seconds=time.monotonic()-now,returncode=r.returncode,stdout=r.stdout,stderr=r.stderr)
    save(label+".command.json",record)
    if r.returncode: raise RuntimeError(record)
    return r.stdout

def dependency_closure(depfile, compile_directory, sdk_include):
    depfile=Path(depfile).resolve(strict=True)
    compile_directory=Path(compile_directory).resolve(strict=True)
    sdk_include=Path(sdk_include).resolve(strict=True)
    assert compile_directory.is_dir() and sdk_include.is_dir()
    rules=[]
    for line in depfile.read_text().replace("\\\n", " ").splitlines():
        if not line.strip(): continue
        tokens=shlex.split(line, comments=False, posix=True)
        separators=[i for i,t in enumerate(tokens) if t.endswith(":")]
        if len(separators)!=1: raise ValueError("Invalid depfile rule: "+line)
        prerequisites=tokens[separators[0]+1:]
        if prerequisites: rules.append(prerequisites)
    if len(rules)!=1: raise ValueError("Expected exactly one dependency rule")
    result={}; mappings={}
    for token in rules[0]:
        path=Path(token)
        path=(path if path.is_absolute() else compile_directory/path).resolve(strict=True)
        if not path.is_file(): raise ValueError("Non-file dependency: "+str(path))
        result[str(path)]=sha(path)
        if path.is_relative_to(sdk_include):
            relative=path.relative_to(sdk_include)
            if not relative.parts or relative.parts[0]!="core":
                raise ValueError("Unmapped installed SDK dependency: "+str(path))
            provider=(ROOT/"third_party/ccl-framework"/relative).resolve(strict=True)
            if not provider.is_file() or sha(provider)!=result[str(path)]:
                raise ValueError("Installed SDK/pinned Core hash mismatch: "+str(path))
            result[str(provider)]=sha(provider)
            mappings[str(path)]=dict(pinned_source=str(provider),sha256=sha(provider))
    if not mappings: raise ValueError("Missing installed-to-pinned Core dependency mapping")
    return dict(depfile=str(depfile),depfile_sha256=sha(depfile),compile_directory=str(compile_directory),files=result,sdk_to_pinned_core=mappings)

def symbols(exe):
    listing=command(["nm","--defined-only",str(exe)],"symbols")
    found={s:[l for l in listing.splitlines() if l.split()[-1:]==[s]] for s in SYMBOLS}
    assert all(len(v)==1 for v in found.values()),found
    routes={}
    for bridge,symbol in zip(["bridgeD1","bridgeD2"],SYMBOLS):
        body=command(["objdump","-d","--disassemble="+bridge,str(exe)],bridge)
        target=int(found[symbol][0].split()[0],16)
        # If host D1/D2 are aliases objdump chooses one name. Verify exact
        # resolved address, keep both original symbols separately.
        import re
        calls=re.findall(r"\bcall\s+([0-9a-f]+)",body)
        assert format(target,"x") in [format(int(x,16),"x") for x in calls],(bridge,body,found)
        routes[bridge]=dict(requested_symbol=symbol,resolved_address=target,body=body)
    save("symbol-routes.json",dict(symbols=found,routes=routes,host_alias=found[SYMBOLS[0]][0].split()[0]==found[SYMBOLS[1]][0].split()[0]))
    return found

def native(exe):
    spec=importlib.util.spec_from_file_location("geq_variant_native",BASE/"native.py");m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m.observe(exe)

def replay(exe, depfile, compile_directory, sdk_include):
    found=symbols(exe)
    fixture=json.loads((BASE/"fixtures.json").read_text())
    actual=native(exe)
    assert actual==fixture,"native fixture drift"
    host=[]
    for variant in actual["variants"]:
        abi=variant["mangled"][-4:-2]
        assert abi in ("D1","D2"),abi
        for row in variant["cases"]:
            if row["mode"]=="modeled-unwind": continue
            mode=abi+"-"+row["mode"]
            lines=command([str(exe),mode],mode).splitlines()
            assert lines==[" ".join(map(str,row["provider_events"])),"receiver-retained","harness-freed"],(mode,lines,row)
            host.append(dict(mode=mode,observations=lines))
    bindings={str(BASE/"Replay.cpp"):sha(BASE/"Replay.cpp"),str(BASE/"native.py"):sha(BASE/"native.py"),str(BASE/"check.py"):sha(BASE/"check.py")}
    closure=dependency_closure(depfile,compile_directory,sdk_include)
    bindings.update(closure["files"])
    for path in ["uc-library/include/presonus/mixer/GEQComponent.hpp", "uc-library/src/Presonus/Mixer/GEQComponent.cpp", "uc-library/include/presonus/DspComponent.hpp", "uc-library/src/Presonus/DspComponent.cpp", "uc-library/include/presonus/dsp/IController.hpp", "third_party/ccl-framework/core/portable/corecomponent.cpp", "third_party/ccl-framework/core/portable/corecomponent.h", "third_party/ccl-framework/core/public/coreproperty.h"]:
        bindings[path]=sha(path)
    save("proof.json",dict(version=1,passed=True,cpp_differential_passed=True,originals=actual,host=host,native_case_count=6,host_case_count=4,symbols=found,source_bindings=bindings, dependency_closure=closure,executable_sha256=sha(exe),fixture_sha256=sha(BASE/"fixtures.json"),formatter_version=command([FORMAT[0],"--version"],"formatter-version").strip(),scope="Bounded source-port existing destructor validation; no original layout/ARM ABI/full lifecycle or real exception-unwind proof. Native Dsp cleanup and property boundaries intercepted; providers actually execute on host. No admission credit."))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=["format","symbols","replay"])
    p.add_argument("--exe",type=Path,required=True)
    p.add_argument("--depfile",type=Path,required=True)
    p.add_argument("--compile-directory",type=Path,required=True)
    p.add_argument("--sdk-include-directory",type=Path,required=True)
    p.add_argument("--out-dir",type=Path,required=True)
    a=p.parse_args();OUTPUT=a.out_dir;OUTPUT.mkdir(parents=True,exist_ok=True)
    assert not OUTPUT.resolve().is_relative_to(BASE), "Sources are read-only; outputs must be separate"
    if a.phase=="format":command(FORMAT,"format")
    elif a.phase=="symbols":symbols(a.exe)
    else: replay(a.exe,a.depfile,a.compile_directory,a.sdk_include_directory)
