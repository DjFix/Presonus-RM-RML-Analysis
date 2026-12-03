"""Finite owner-reviewed installed-role DSO projection. Called only by gated seal."""
import hashlib,json,pathlib,shlex,subprocess

EXACT_TASKS=['sqlite_updater_ten_12_sol61', 'sqlite_updater_ten_14_sol61', 'sqlite_updater_ten_15_sol61']
FINITE_PROVIDER_CONTRACT={'tasks': [{'task': 'sqlite_updater_ten_12_sol61', 'role': 'client', 'target_source': 'uc-library/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp', 'target_object': {'path': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp.o'}, 'required_runtime_sources_from_actual_undefined_closure': ['uc-library/src/Presonus/UUX/FirmwareUpdater.cpp', 'uc-library/src/Presonus/UUX/FirmwareUpdaterDispatch.cpp', 'uc-library/src/Presonus/UUX/FirmwareUpdaterHostProcess.cpp', 'uc-library/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp', 'uc-library/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp', 'uc-library/src/application/SimpleReader.cpp', 'uc-library/src/common/FirmwareCallbackText.cpp'], 'replace_direct_objects_with_installed_archive': ['temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdater.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterPaths.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterDispatch.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterHostProcess.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/application/SimpleReader.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/common/FirmwareCallbackText.cpp.o'], 'artifact_only_direct_support': [], 'force_symbol': None, 'no_target_from_support': True}, {'task': 'sqlite_updater_ten_14_sol61', 'role': 'client', 'target_source': 'uc-library/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp', 'target_object': {'path': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp.o'}, 'required_runtime_sources_from_actual_undefined_closure': ['uc-library/src/Presonus/UUX/FirmwareUpdater.cpp', 'uc-library/src/Presonus/UUX/FirmwareUpdaterDispatch.cpp', 'uc-library/src/Presonus/UUX/FirmwareUpdaterHostProcess.cpp', 'uc-library/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp', 'uc-library/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp', 'uc-library/src/application/SimpleReader.cpp', 'uc-library/src/common/FirmwareCallbackText.cpp'], 'replace_direct_objects_with_installed_archive': ['temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdater.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterPaths.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterDispatch.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterHostProcess.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/application/SimpleReader.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/common/FirmwareCallbackText.cpp.o'], 'artifact_only_direct_support': [], 'force_symbol': None, 'no_target_from_support': True}, {'task': 'sqlite_updater_ten_15_sol61', 'role': 'client', 'target_source': 'uc-library/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp', 'target_object': {'path': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp.o'}, 'required_runtime_sources_from_actual_undefined_closure': ['uc-library/src/Presonus/UUX/FirmwareUpdater.cpp', 'uc-library/src/Presonus/UUX/FirmwareUpdaterDispatch.cpp', 'uc-library/src/Presonus/UUX/FirmwareUpdaterHostProcess.cpp', 'uc-library/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp', 'uc-library/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp', 'uc-library/src/application/SimpleReader.cpp', 'uc-library/src/common/FirmwareCallbackText.cpp'], 'replace_direct_objects_with_installed_archive': ['temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdater.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterPaths.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterDispatch.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterHostProcess.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/application/SimpleReader.cpp.o', 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/common/FirmwareCallbackText.cpp.o'], 'artifact_only_direct_support': [], 'force_symbol': None, 'no_target_from_support': True}], 'objects': [{'source': 'uc-library/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp.o', 'partition': 'cs18', 'member': 'FirmwareUpdateCallbacks.cpp.o', 'roles': {'client': {'present': True, 'count': 1}, 'server': {'present': False, 'count': 0}}, 'anchor': None}, {'source': 'uc-library/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp.o', 'partition': 'cs18', 'member': 'FirmwareUpdateLifecycle.cpp.o', 'roles': {'client': {'present': True, 'count': 1}, 'server': {'present': False, 'count': 0}}, 'anchor': None}, {'source': 'uc-library/src/Presonus/UUX/FirmwareUpdater.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdater.cpp.o', 'partition': 'common', 'member': 'FirmwareUpdater.cpp.o', 'roles': {'client': {'present': True, 'count': 1}, 'server': {'present': True, 'count': 1}}, 'anchor': '_ZN8Presonus3UUX15FirmwareUpdaterC1EiiPNS0_22FirmwareUpdateListenerE'}, {'source': 'uc-library/src/Presonus/UUX/FirmwareUpdaterDispatch.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterDispatch.cpp.o', 'partition': 'common', 'member': 'FirmwareUpdaterDispatch.cpp.o', 'roles': {'client': {'present': True, 'count': 1}, 'server': {'present': True, 'count': 1}}, 'anchor': None}, {'source': 'uc-library/src/Presonus/UUX/FirmwareUpdaterHostProcess.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterHostProcess.cpp.o', 'partition': 'common', 'member': 'FirmwareUpdaterHostProcess.cpp.o', 'roles': {'client': {'present': True, 'count': 1}, 'server': {'present': True, 'count': 1}}, 'anchor': None}, {'source': 'uc-library/src/Presonus/UUX/FirmwareUpdaterPaths.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/Presonus/UUX/FirmwareUpdaterPaths.cpp.o', 'partition': 'common', 'member': 'FirmwareUpdaterPaths.cpp.o', 'roles': {'client': {'present': True, 'count': 1}, 'server': {'present': True, 'count': 1}}, 'anchor': None}, {'source': 'uc-library/src/application/SimpleReader.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/application/SimpleReader.cpp.o', 'partition': 'common', 'member': 'SimpleReader.cpp.o', 'roles': {'client': {'present': True, 'count': 1}, 'server': {'present': True, 'count': 1}}, 'anchor': None}, {'source': 'uc-library/src/common/FirmwareCallbackText.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_common_objects.dir/src/common/FirmwareCallbackText.cpp.o', 'partition': 'common', 'member': 'FirmwareCallbackText.cpp.o', 'roles': {'client': {'present': True, 'count': 1}, 'server': {'present': True, 'count': 1}}, 'anchor': None}], 'namesakes': [{'source': 'uc-library/src/Presonus/Mixer/FirmwareUpdateCallbacks.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_rm_objects.dir/src/Presonus/Mixer/FirmwareUpdateCallbacks.cpp.o', 'partition': 'rm', 'member': 'FirmwareUpdateCallbacks.cpp.o', 'roles': None, 'anchor': None}, {'source': 'uc-library/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp.o', 'partition': 'cs18', 'member': 'FirmwareUpdateCallbacks.cpp.o', 'roles': None, 'anchor': None}], 'occurrences': [{'role': 'client', 'member': 'FirmwareUpdateCallbacks.cpp.o', 'source': {'source': 'uc-library/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_cs18_objects.dir/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp.o', 'partition': 'cs18', 'member': 'FirmwareUpdateCallbacks.cpp.o', 'roles': None, 'anchor': None}}, {'role': 'server', 'member': 'FirmwareUpdateCallbacks.cpp.o', 'source': {'source': 'uc-library/src/Presonus/Mixer/FirmwareUpdateCallbacks.cpp', 'object': 'temp/core-upstream/root-integration-01/CMakeFiles/presonus_rm_objects.dir/src/Presonus/Mixer/FirmwareUpdateCallbacks.cpp.o', 'partition': 'rm', 'member': 'FirmwareUpdateCallbacks.cpp.o', 'roles': None, 'anchor': None}}]}

def _without_hashes(value):
    if isinstance(value,dict):return {k:_without_hashes(v) for k,v in value.items() if not k.endswith('sha256')}
    if isinstance(value,list):return [_without_hashes(v) for v in value]
    return value

def _source_contract(row):
    return dict(source=row['source']['path'],object=row['object']['path'],partition=row['partition'],member=row.get('member',row.get('member_basename')),roles=row.get('roles'),anchor=row.get('finite_pull_anchor',{}).get('mangled'))

def provider_contract(matrix,supplement):
    selected=[t for t in matrix['tasks'] if t['task'] in EXACT_TASKS]
    assert len(selected)==3 and {t['task'] for t in selected}==set(EXACT_TASKS) and all(t['role']=='client' for t in selected)
    return dict(tasks=sorted([_without_hashes(t) for t in selected],key=lambda t:t['task']),objects=sorted([_source_contract(r) for r in matrix['objects']],key=lambda r:r['source']),namesakes=sorted([_source_contract(r) for r in supplement['namesake_rows']],key=lambda r:r['source']),occurrences=sorted([dict(role=r['role'],member=r['member_name'],source=_source_contract(r['source_identity'])) for r in supplement['actual_same_basename_occurrences']],key=lambda r:r['role']))

def load_reviewed_provider_inputs(root,matrix_ref,supplement_ref,digest):
    root=pathlib.Path(root).resolve()
    def load(record):
        assert set(record)=={'path','sha256'} and len(record['sha256'])==64
        path=(root/record['path']).resolve();assert path.is_relative_to(root) and path.is_file()
        assert digest(path)==record['sha256'],('Reviewed provider JSON changed',path)
        return path,json.loads(path.read_text())
    matrix_path,matrix=load(matrix_ref);supplement_path,supplement=load(supplement_ref)
    assert provider_contract(matrix,supplement)==FINITE_PROVIDER_CONTRACT,'Unreviewed finite task/source/role/provider contract change'
    return matrix_path,matrix,supplement_path,supplement

def bind_updater_role(root,build,prefix,folder,reg,role,command,archive_members,digest,run,put,ref,matrix_ref,supplement_ref):
    matrix_path,matrix,supplement,member_data=load_reviewed_provider_inputs(root,matrix_ref,supplement_ref,digest)
    assert role=='client' and reg['task'] in EXACT_TASKS and len(reg['exact_originals'])==1
    expected_variant={'sqlite_updater_ten_12_sol61':'D2','sqlite_updater_ten_14_sol61':'D1','sqlite_updater_ten_15_sol61':'D0'}[reg['task']]
    assert reg['exact_originals'][0]['mangled']=='_ZZN8Presonus7Surface23FirmwareUpdateComponent8doUpdateEvEN11UpgradeTask'+expected_variant+'Ev'
    policy,=[t for t in matrix['tasks'] if t['task']==reg['task'] and t['role']==role];assert policy['no_target_from_support']
    tag={'client':'cs18','server':'rm'}[role];installed,=prefix.rglob('libpresonus_'+tag+'_components.a');assert digest(installed)==digest(build/installed.name)
    object_records=matrix['objects'];remove=set();support=set();matched=[]
    for rec in object_records:
        obj=root/rec['object']['path'];source=root/rec['source']['path'];assert ref(obj)==rec['object'] and ref(source)==rec['source'];members=archive_members(installed,rec['member'],digest(installed));count=members.count(rec['object']['sha256']);assert count==rec['roles'][role]['count']
        if count:
            assert count==1;remove.add(str(obj));matched.append(rec)
        else:
            assert role=='server' and rec['source']['path'] in ('uc-library/src/Presonus/Surface/FirmwareUpdateLifecycle.cpp','uc-library/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp');support.add(str(obj))
    assert remove=={str(root/p) for p in policy['replace_direct_objects_with_installed_archive']}
    assert support=={str(root/p['object']['path']) for p in policy['artifact_only_direct_support']}
    # Same basename is never membership: preserve exact content identity and source partition.
    occurrence=member_data['actual_same_basename_occurrences'];wanted,=[x for x in occurrence if x['role']==role];assert archive_members(installed,wanted['member_name'],digest(installed)).count(wanted['member_sha256'])==1
    target=root/policy['target_object']['path'];assert ref(target)==policy['target_object'];tables={}
    for rec in object_records:
        out=subprocess.check_output(['nm','--defined-only',str(root/rec['object']['path'])],text=True);tables[rec['object']['path']]={line.split()[-1]:line for line in out.splitlines() if line.split()}
    for rec in policy['artifact_only_direct_support']:
        assert all(o['mangled'] not in tables[rec['object']['path']] for o in reg['exact_originals'])
    original=reg['exact_originals'][0]['mangled'];anchor=original
    if 'EN11UpgradeTask' in original:anchor='_ZN8Presonus7Surface23FirmwareUpdateComponent8doUpdateEv'
    if original=='_ZL19curlRequestCallbackPvjjS_':anchor='_ZN8Presonus3UUX15FirmwareUpdaterC1EiiPNS0_22FirmwareUpdateListenerE'
    anchor_row=tables[policy['target_object']['path']][anchor];assert anchor_row.split()[-2] in ('T','W'),'Genuine externally visible owning-TU anchor required'
    anchors={anchor}
    # Actual versioned replay requires the genuine Surface constructor in CS18.
    # RM keeps that existing two-object dispatcher support explicitly, without role credit.
    if role=='client':
        ctor='_ZN8Presonus7Surface23FirmwareUpdateComponentC1Ev';rec,=[r for r in matched if r['source']['path']=='uc-library/src/Presonus/Surface/FirmwareUpdateCallbacks.cpp'];assert tables[rec['object']['path']][ctor].split()[-2] in ('T','W');anchors.add(ctor)
    bodylink=build/'CMakeFiles/UpdaterCanonicalBody.dir/link.txt';argv=shlex.split(bodylink.read_text());actual={str((build/x).resolve()) for x in argv if x.startswith('CMakeFiles/presonus_') and x.endswith('.o')};assert actual==remove|support
    link=[x for x in argv if not (x.startswith('CMakeFiles/presonus_') and str((build/x).resolve()) in remove) and not x.startswith('-Wl,--dependency-file=') and not x.startswith('-Wl,-Map,')]
    dso=folder/'libUpdaterCanonicalBody.so';mapping=folder/'body-role-link.map';link[link.index('-o')+1]=str(dso);insert=max(i for i,x in enumerate(link) if x.endswith('.o'))+1 if any(x.endswith('.o') for x in link) else link.index('-o')+2
    link[insert:insert]=['-Wl,--no-as-needed','/usr/lib/x86_64-linux-gnu/libstdc++.so.6.0.33','-Wl,--as-needed',str(installed)];link[1:1]=['-Wl,-Map,'+str(mapping),*['-Wl,-u,'+a for a in sorted(anchors)]];assert not any('--whole-archive' in x or '--gc-sections' in x for x in link);run(link,build,folder/'body-role-link.log');maptext=mapping.read_text()
    required=set(policy['required_runtime_sources_from_actual_undefined_closure']);target_source='uc-library/'+reg['source'];assert target_source in required
    observed=[]
    for rec in matched:
        hit=f'{installed}({rec["member"]})' in maptext
        if rec['source']['path'] in required:assert hit,(rec['source']['path'],'required actual provider absent from role map');observed.append(rec)
    # DSO emitted selected target must come from its exact owning archive object.
    assert any(rec['object']==policy['target_object'] for rec in observed)
    symbols=subprocess.check_output(['nm','--defined-only',str(dso)],text=True);assert sum(line.split()[-1:]==[original] for line in symbols.splitlines())==1
    if 'EN11UpgradeTask' in original:put(folder/'LOCAL-ENTRY.json',verify_local_entry(dso,original))
    exe=folder/'replay';exelink=build/'CMakeFiles/UpdaterCanonicalReplay.dir/link.txt';execmd=[x for x in shlex.split(exelink.read_text()) if not x.startswith('-Wl,--dependency-file=') and not x.startswith('-Wl,-Map,')];execmd[execmd.index('-o')+1]=str(exe)
    slots=[i for i,x in enumerate(execmd) if pathlib.Path(x).name=='libUpdaterCanonicalBody.so'];slot,=slots;execmd[slot]=str(dso)
    for i,x in enumerate(execmd):
        if x.startswith('-Wl,-rpath,'):execmd[i]=x.replace(str(build),str(folder))
    exe_map=folder/'replay-link.map';execmd.insert(1,'-Wl,-Map,'+str(exe_map));run(execmd,build,folder/'replay-link.log')
    replay=list(command);replaced_exe=replaced_dso=0
    for i,x in enumerate(replay):
        if x==reg['executable']:replay[i]=str(exe);replaced_exe+=1
        elif pathlib.Path(x).name=='libUpdaterCanonicalBody.so':replay[i]=str(dso);replaced_dso+=1
    assert replaced_exe==2 and replaced_dso==2,'Outer/inner strict wrapper args must bind same role exe/DSO';assert replay[replay.index('--profile')+1]=='updater';run(replay,root,folder/'replay.log')
    strict_runtime=static_runtime_receipt(root,replay,ref)
    receipt=dict(strict_local_runtime=strict_runtime,archive=ref(installed),map=ref(mapping),exe=ref(exe),body_dso=ref(dso),body_link_argv=link,link_argv=execmd,replay_argv=replay,stdout=ref(folder/'replay.log'),body_stdout=ref(folder/'body-role-link.log'),matrix=ref(matrix_path),exact_member_supplement=ref(supplement),matched_archive_objects=matched,required_runtime_sources=sorted(required),actual_runtime_archive_objects=observed,artifact_only_support=policy['artifact_only_direct_support'],force_symbols=sorted(anchors),selected_target_lookup='Actual dlopen handle dlsym for global originals; strict local ELF map for callback. UpgradeTask uses genuine doUpdate owning-TU anchor and actual queued object virtual work/destruction, with exact vtable RELATIVE target bindings and D1/D2 alias evidence in LOCAL-ENTRY.json. Interposition captures remain boundary observations.',symbol_table=ref(dso),replay_link_file=ref(exelink),no_aggregate_gc_or_body_copy=True)
    put(folder/'ROLE-BINDING.json',receipt);return receipt


def static_runtime_receipt(root,command,ref):
    """Bind the actual strict wrapper map/PASS receipt for this unique role product."""
    profile=command[command.index('--profile')+1];assert profile in ('lpc','updater')
    exe=pathlib.Path(command[command.index('--exe')+1]).resolve(strict=True)
    binary=pathlib.Path(command[command.index('--library')+1]).resolve(strict=True) if profile=='updater' else exe
    wrapper=pathlib.Path(command[1]).resolve(strict=True);mapper=wrapper.parent/'prepare_local_symbol_map.py'
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();st=binary.stat()
    tag=hashlib.sha256(json.dumps(dict(binary=str(binary),sha256=sha(binary),stat=[st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns],mapper=sha(mapper)),sort_keys=True).encode()).hexdigest()
    directory=pathlib.Path(command[command.index('--runtime-root')+1]).resolve()/(profile+'-'+tag);mapping=directory/'MAP.json';data=json.loads(mapping.read_text());assert data['binary']==str(binary) and data['sha256']==sha(binary)
    receipts=[]
    for p in directory.glob('PASS-*.json'):
        row=json.loads(p.read_text())
        if row['binary_hashes']=={str(q):sha(q) for q in {binary,exe}}:receipts.append((p,row))
    receipt,row=receipts[-1] if len(receipts)==1 else (None,None);assert receipt is not None,'Unique role invocation receipt required'
    assert row['passed'] and not row['inherited_PRESONUS_variables_used'] and row['before_and_after_each_subprocess_verified'] and row['replays'] and not row['fixture_or_oracle_changes']
    assert row['map']==str(mapping) and row['map_sha256']==sha(mapping) and row['mapper_sha256']==sha(mapper)
    return dict(wrapper=ref(wrapper),map=ref(mapping),receipt=ref(receipt),body=ref(binary),exe=ref(exe),scope='Actual role image map with exact code/data PT_LOAD checks and before/after every subprocess provenance; no canonical image map reuse.')


def verify_local_entry(path,original):
    from elftools.elf.elffile import ELFFile
    with path.open('rb') as f:
        elf=ELFFile(f);tab=elf.get_section_by_name('.symtab')
        def sym(name):
            rows=[s for s in tab.get_symbol_by_name(name) or [] if s['st_shndx']!='SHN_UNDEF'];assert len(rows)==1;return rows[0]
        prefix='_ZZN8Presonus7Surface23FirmwareUpdateComponent8doUpdateEvEN11UpgradeTask'
        d1=sym(prefix+'D1Ev');d2=sym(prefix+'D2Ev');d0=sym(prefix+'D0Ev');work=sym(prefix+'4workEv')
        assert (d1['st_value'],d1['st_size'],d1['st_shndx'])==(d2['st_value'],d2['st_size'],d2['st_shndx'])
        vt=sym('_ZTVZN8Presonus7Surface23FirmwareUpdateComponent8doUpdateEvE11UpgradeTask')
        rela=elf.get_section_by_name('.rela.dyn');rel={r['r_offset']:r for r in rela.iter_relocations()};rows=[]
        for offset,name in [(16,prefix+'D1Ev'),(24,prefix+'D0Ev'),(40,prefix+'4workEv')]:
            symbol=sym(name);r=rel[vt['st_value']+offset];assert r['r_info_type']==8 and r['r_addend']==symbol['st_value'];rows.append(dict(vtable_offset=offset,mangled=name,address=symbol['st_value'],size=symbol['st_size'],relocation_type='R_X86_64_RELATIVE',addend=r['r_addend']))
        assert sym(original)['st_info']['bind']=='STB_LOCAL'
        return dict(original=original,vtable_address=vt['st_value'],slots=rows,complete_base_destructor_alias=dict(D1=d1['st_value'],D2=d2['st_value'],size=d1['st_size']),scope='Current host source-port virtual entry attribution. Unchanged canonical replay constructs through genuine Surface constructor, queues through doUpdate, then invokes work or real destructor/delete via BackgroundTask; D2 shares observed D1 body. Per-original ARM ranges checked separately; no native ARM ABI claim.')
