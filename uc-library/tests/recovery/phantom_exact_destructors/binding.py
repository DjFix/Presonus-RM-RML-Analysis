"""Fresh actual Phantom canonical compile/member/provider binding.

Read-only: no builds, links, provider substitution, native Core recovery or proof
reuse. Caller must hold the shared-build barrier open before invoking.
"""
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys

PIN='e8cbdea4a4a20e15111f5a690798a259c0374b31'
def capture(root,executable):
    root=Path(root).resolve();executable=Path(executable).resolve()
    build=root/'temp/core-upstream/root-integration-01'
    expected=build/'tests/recovery/phantom_exact_destructors/recovery_phantom_exact_destructors'
    assert executable==expected and executable.is_file()
    sys.path.insert(0,str(root/'uc-library/tools/recovery'))
    import canonical_compile_bindings as c
    digest=c.digest
    linkfile=build/'tests/recovery/phantom_exact_destructors/CMakeFiles/recovery_phantom_exact_destructors.dir/link.txt'
    directory=linkfile.parent.parent.parent
    argv=shlex.split(linkfile.read_text())
    assert c.output_path(argv,directory)==executable
    assert not any(token.startswith('@') for token in argv)
    archives=list(dict.fromkeys(c.absolute(token,directory) for token in argv if token.endswith('.a')))
    required={'libpresonus_uc.a','libcorelib.a','libpresonus_core_allocator.a','libpresonus_png.a','libpresonus_zlib.a','libpresonus_private_glibc29.a'}
    assert required<={p.name for p in archives}
    assert all(sum(p.name==name for p in archives)==1 for name in required)
    direct={c.absolute(token,directory) for token in argv if token.endswith(('.o','.obj'))}
    seals={str(executable):digest(executable),str(linkfile):digest(linkfile)}
    for path in archives:
        assert path.is_file();seals[str(path)]=digest(path)
    # Bind resolved explicit shared libraries as well as static archive bytes.
    for token in argv:
        path=c.absolute(token,directory)
        if token.endswith(('.so','.so.4.8.0')) and path.is_file():seals[str(path)]=digest(path)
    rows=json.loads((build/'compile_commands.json').read_text())
    observations=[]
    def observe(source,object_path,link_kind):
        source=root/source;object_path=Path(object_path)
        if link_kind=='direct_driver':
            # Nested CMake command -o is relative to the compile cwd, while
            # generated output metadata and depfile target are build-relative.
            # Require all three representations to identify the same object.
            hits=[row for row in rows if c.absolute(row['file'],Path(row['directory']))==source]
            assert len(hits)==1
            row=hits[0];cwd=Path(row['directory']).resolve()
            command_output=c.output_path(c.arguments(row),cwd)
            assert command_output==object_path
            assert row.get('output') and c.absolute(row['output'],build)==object_path
            dep=object_path.with_name(object_path.name+'.d')
            text=dep.read_text().replace('\\\n',' ')
            assert ':' in text
            targets,body=text.split(':',1)
            assert object_path in {c.absolute(token,build) for token in shlex.split(targets)}
            paths={c.absolute(token,cwd) for token in shlex.split(body)}
            assert source in paths and all(path.is_file() for path in paths)
            assert all(path.stat().st_mtime_ns<=object_path.stat().st_mtime_ns for path in paths)
            files={str(path.relative_to(root)):digest(path) for path in paths if path.is_relative_to(root)}
            installed_core=build/'upstream-core/sdk/include/presonus-core-5/core'
            installed=[]
            for path in paths:
                if path.is_relative_to(installed_core):
                    origin=root/'third_party/ccl-framework/core'/path.relative_to(installed_core)
                    assert origin.is_file() and digest(path)==digest(origin)
                    files[str(origin.relative_to(root))]=digest(origin)
                    installed.append(dict(installed_path=str(path.relative_to(root)),source_path=str(origin.relative_to(root)),sha256=digest(origin)))
            obj=dict(source=str(source.relative_to(root)),object=dict(path=str(object_path.relative_to(root)),sha256=digest(object_path)),
                     depfile=dict(path=str(dep.relative_to(root)),sha256=digest(dep)),compile_entry=row,
                     nested_output_resolution=dict(compile_cwd=str(cwd.relative_to(root)),argv_output=str(command_output.relative_to(root)),
                         metadata_base=str(build.relative_to(root)),metadata_output=row['output'],depfile_target_base=str(build.relative_to(root))))
            value=dict(objects=[obj],files=files,installed_core_bindings=installed,
                       full_dependency_hashes={str(path):digest(path) for path in paths},
                       cache=dict(path=str((build/'CMakeCache.txt').relative_to(root)),sha256=digest(build/'CMakeCache.txt')),
                       compile_commands=dict(path=str((build/'compile_commands.json').relative_to(root)),sha256=digest(build/'compile_commands.json')),
                       scope='Exact nested driver cwd/argv/output-metadata/depfile reconciliation; no missing-entry or dependency fallback.')
            for path,h in value['full_dependency_hashes'].items():seals[path]=h
        else:
            value=c.bind(root,object_path,str(source.relative_to(root)))
        obj=value['objects'][0]
        if link_kind=='member':
            providers=[p for p in archives if p.name=='libpresonus_uc.a'];assert len(providers)==1
            assert c.archive_contains(providers[0],obj['object']['sha256'],object_path.name)
        else:assert object_path in direct
        for name,h in value['files'].items():seals[str(root/name)]=h
        for field in ['object','depfile']:
            item=obj[field];seals[str(root/item['path'])]=item['sha256']
        for field in ['cache','compile_commands']:
            item=value[field];seals[str(root/item['path'])]=item['sha256']
        observations.append(dict(kind=link_kind,canonical=value))
    production=['src/Presonus/Panel/PhantomPowerControl.cpp','src/Presonus/Panel/control.cpp','src/Presonus/DelayTimer.cpp']
    groups=root/'uc-library/cmake/ProductionSourceGroups.cmake'
    import re
    ownership={role:[line.split('#',1)[0].strip().strip('"') for line in body.splitlines()]
               for role,body in re.findall(r'set\(PRESONUS_(common|cs18|rm)_SOURCES\s+(.*?)\)',groups.read_text(),re.S)}
    seals[str(groups)]=digest(groups)
    for relative in production:
        owners=[role for role,units in ownership.items() if relative in units]
        assert owners==['common'],(relative,owners)
        observe('uc-library/'+relative,build/('CMakeFiles/presonus_common_objects.dir/'+relative+'.o'),'member')
    # Actual directly linked pinned RTTI provider objects; never fake Core classes.
    for relative in ['core/portable/coreparams.cpp','core/portable/coreattributes.cpp','core/platform/shared/posix/coreatomicstack.posix.cpp']:
        source=root/'third_party/ccl-framework'/relative
        hits=[row for row in rows if c.absolute(row['file'],Path(row['directory']))==source and 'panel_hal_core_rtti.dir' in str(row)]
        assert len(hits)==1
        row=hits[0];object_path=c.output_path(c.arguments(row),Path(row['directory']),row.get('output'))
        assert '-frtti' in c.arguments(row)
        observe(str(source.relative_to(root)),object_path,'direct_provider')
    observe('uc-library/tests/recovery/phantom_exact_destructors/Replay.cpp',
            build/'tests/recovery/phantom_exact_destructors/CMakeFiles/recovery_phantom_exact_destructors.dir/Replay.cpp.o','direct_driver')
    commit=subprocess.check_output(['git','-C',str(root/'third_party/ccl-framework'),'rev-parse','HEAD'],text=True).strip()
    assert commit==PIN
    # Verify the sources of the pinned provider were not locally modified.
    subprocess.run(['git','-C',str(root/'third_party/ccl-framework'),'diff','--quiet',PIN,'--','core'],check=True)
    assert all(digest(Path(path))==h for path,h in seals.items())
    return dict(provider_commit=commit,actual_link=dict(path=str(linkfile.relative_to(root)),cwd=str(directory.relative_to(root)),argv=argv),
                observations=observations,seal_paths=seals,
                scope='Fresh actual canonical object/depfile/source, exact archive member, direct provider/driver and pinned source binding. No native Core, original ABI, hardware or readiness claim.')
