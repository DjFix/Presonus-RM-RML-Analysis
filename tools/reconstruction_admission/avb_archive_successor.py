"""Finite AVB archive successor: prepare candidate, then explicit Root-reviewed seal.
No native or task replay, CMake configure, compilation, SQL or canonical writes.
Root must release shared build reads/links before either phase. Install this
reviewed operator under tools/recovery before operational reuse; historical
successor07 remains provenance, never an imported maintained implementation.
"""
import ast, argparse, collections, datetime, hashlib, importlib.util, json, os, pathlib, re, shlex, subprocess, time
R = next((p for p in pathlib.Path(__file__).resolve().parents if (p / 'uc-library').is_dir()))
B = R / 'temp/core-upstream/root-integration-01'

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def read(p):
    return json.loads(pathlib.Path(p).read_text())

def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()

def ref(p):
    p = pathlib.Path(p).resolve()
    return dict(path=str(p.relative_to(R)), sha256=sha(p))

def save(p, x):
    with p.open('x') as f:
        f.write(json.dumps(x, indent=2) + '\n')

def members(p):
    b = p.stat()
    data = p.read_bytes()
    need(data[:8] == b'!<arch>\n', 'ordinary GNU archive required')
    i = 8
    names = b''
    out = collections.defaultdict(list)
    while i < len(data):
        h = data[i:i + 60]
        need(len(h) == 60 and h[58:] == b'`\n', 'archive header')
        n = int(h[48:58])
        name = h[:16].decode().strip()
        body = data[i + 60:i + 60 + n]
        need(len(body) == n, 'archive truncation')
        i += 60 + n + n % 2
        if name == '//':
            names = body
            continue
        if name in ('/', '/SYM64/'):
            continue
        need(not name.startswith('#1/'), 'unreviewed BSD ar')
        name = names[int(name[1:]):].split(b'/\n', 1)[0].decode() if name.startswith('/') and name[1:].isdigit() else name.removesuffix('/')
        out[name].append(hashlib.sha256(body).hexdigest())
    a = p.stat()
    need(i == len(data) and (b.st_ino, b.st_size, b.st_mtime_ns) == (a.st_ino, a.st_size, a.st_mtime_ns), 'archive changed while reading')
    return dict(out)

def family(text, role):
    patterns = ['Presonus4DICE13SysexReceiver', 'Presonus4DICE9Dice3Uart', 'Presonus4DICE11SysexPacketC[12]EPKhh', 'DiceManagerTransport'] if role == 'client' else ['Presonus4NOAA13SysexReceiver', 'Presonus4NOAA8TCardSPI', 'Presonus4NOAA11SysexPacketC[12]EPKhh', 'NoaaManagerTransport']
    return sorted({s.split()[-1] for s in text.splitlines() if s.split() and any((re.search(p, s) for p in patterns))})

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=('prepare', 'seal'))
    p.add_argument('--out', type=pathlib.Path, required=True)
    p.add_argument('--prior', type=pathlib.Path, required=True)
    p.add_argument('--release', type=pathlib.Path, required=True)
    p.add_argument('--review', type=pathlib.Path)
    p.add_argument('--prior-manifest-name', default='AVB-ROLE-ARCHIVES-SUCCESSOR07.json')
    p.add_argument('--successor-manifest-name', default='AVB-ROLE-ARCHIVES-SUCCESSOR09.json')
    a = p.parse_args()
    O = a.out.resolve()
    need(O.is_relative_to(R / 'evidence/recovery'), 'evidence output only')
    release = read(a.release)
    need(release['status'] == 'released' and release['canonical_build_returncode'] == 0 and release['canonical_session'], 'Root successful build/release required')
    build_exit = R / release['build_exit']['path']
    build_log = R / release['build_log']['path']
    need(ref(build_exit) == release['build_exit'] and ref(build_log) == release['build_log'], 'build receipts changed')
    exit_text = build_exit.read_text().strip()
    need(exit_text == '0' or (isinstance(json.loads(exit_text), dict) and json.loads(exit_text).get('returncode') == 0), 'build exit must be0')
    need(build_log.stat().st_size > 0, 'empty build log')
    release_binding = ref(a.release)
    P = a.prior.resolve()
    old = read(P / a.prior_manifest_name)
    rolepaths = {str(B / f'libpresonus_{n}_components.a') for n in ('cs18', 'rm')}
    need(rolepaths <= old.keys() and len(old) == 7, 'exact two app/five vendor pins')
    providerpins = {k: v for k, v in old.items() if k not in rolepaths}
    need(len(providerpins) == 5, 'exact5vendorpins')
    if a.mode == 'seal':
        need(a.review is not None, 'explicit Root member/source review required')
        review = read(a.review)
        candidate = read(O / 'CANDIDATE.json')
        need(review['approved'] is True and review['candidate'] == ref(O / 'CANDIDATE.json'), 'review must bind exact candidate')
        need(review['member_delta'] == ref(O / 'ARCHIVE-MEMBER-DELTA.json') and review['compile_closure'] == ref(O / 'COMPILE-CLOSURE.json'), 'review exact changed-member/source closure')
        need(candidate['release'] == release_binding, 'release changed')
        need(all((sha(k) == v for k, v in {**candidate['pins'], **candidate['system_link_pins']}.items())), 'inputs changed since candidate')
        need(all((sha(R / x['path']) == x['sha256'] for x in candidate['evidence'])), 'candidate evidence drift')
        need(review['changed_selected_members'] == candidate['changed_selected_members'], 'no implicit changed selected-member approval')
        need(review['source_transition_assessment'].strip(), 'Root source/RTTI/dependent behavior impact assessment required')
        need(all((sha(R / k) == v for k, v in candidate['current_compile_bindings'].items())), 'current compile/source/dependency changed since candidate')
        manifest = O / a.successor_manifest_name
        save(manifest, candidate['pins'])
        argv = []
        for item in read(O / 'REGISTERED-33.json'):
            cmd = item['command'].copy()
            cmd[cmd.index('--archive-bindings') + 1] = str(manifest)
            cmd[cmd.index('--archive-bindings-sha256') + 1] = sha(manifest)
            argv.append(dict(name=item['name'], command=cmd))
        save(O / 'REPLAY_ARGV.json', argv)
        save(O / 'SEALED.json', dict(manifest=ref(manifest), review=ref(a.review), candidate=ref(O / 'CANDIDATE.json'), fresh_native_execution=False, replays_executed=0, readiness_credit=0, root_configure_cache={'PRESONUS_AVB_ROLE_BINDINGS': str(manifest), 'PRESONUS_AVB_ROLE_BINDINGS_SHA256': sha(manifest)}, limitations='Build/member/provider/role closure only; changed selected app sources require Root-requested fresh exact33 native/provider replays and canonical full integration, installed-role/compile-once gates. No old replay relabeling.'))
        return
    need(not O.exists() or not any(O.iterdir()), 'new empty output required; preserve prior attempts')
    O.mkdir(parents=True, exist_ok=True)
    commands = []

    def run(label, argv, cwd=R):
        start = time.monotonic()
        v = subprocess.run(list(map(str, argv)), cwd=cwd, capture_output=True, text=True, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'TMPDIR': str(O)})
        log = O / (label + '.log')
        log.write_text(v.stdout + v.stderr)
        commands.append(dict(label=label, argv=list(map(str, argv)), cwd=str(cwd), returncode=v.returncode, seconds=time.monotonic() - start, log=ref(log)))
        (O / 'COMMANDS.json').write_text(json.dumps(commands, indent=2) + '\n')
        need(v.returncode == 0, label + ' failed; preserve log, do not replay successful steps')
        return v.stdout
    checker = R / 'uc-library/tests/recovery/avb_manager_stream_control/check.py'
    tree = ast.parse(checker.read_text())
    system = next((ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and any((isinstance(t, ast.Name) and t.id == 'SYSTEM_INPUT_EXPECTED' for t in n.targets))))
    need(len(system) == 3 and all((sha(k) == v for k, v in system.items())), 'system link input changed; separate review, no refresh')
    save(O / 'SYSTEM-LINK-INPUTS.json', dict(checker=ref(checker), unchanged_three_pins=system))
    pins = {k: sha(k) for k in old}
    need(all((pins[k] == v for k, v in providerpins.items())), 'vendor provider changed; separate review, no refresh')
    save(O / 'PROVIDERS.json', dict(unchanged_five_pins=providerpins, prior_manifest=ref(P / a.prior_manifest_name)))
    priorroles = {x['role']: x for x in read(P / 'ARCHIVE-MEMBER-DELTA.json')}
    entries = read(B / 'compile_commands.json')
    spec = importlib.util.spec_from_file_location('canonical_bindings', R / 'uc-library/tools/recovery/canonical_compile_bindings.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    deltas = []
    roles = []
    closures = []
    allchanges = {}
    observed = {}
    for role, base, target in [('client', 'cs18', 'AvbManagerStreamControlCs18Replay'), ('server', 'rm', 'AvbManagerStreamControlRmReplay')]:
        archive = B / f'libpresonus_{base}_components.a'
        now = members(archive)
        need(all((len(now.get(n + '.cpp.o', [])) == 1 for n in ('AvbManagerStreams', 'AvbManagerTransmit', 'AvbManagerMac'))), 'common3 each exactly once required')
        before = priorroles[role]['current_members']
        changes = {n: dict(previous=before.get(n), current=now.get(n)) for n in sorted(set(before) | set(now)) if before.get(n) != now.get(n)}
        lf = B / f'CMakeFiles/{target}.dir/link.txt'
        cmd = shlex.split(lf.read_text())
        need(cmd.count('-o') == 1 and (not any((x.startswith('@') for x in cmd))), 'unique no-response link argv')
        need(not any(('gc-sections' in x or 'libpresonus_uc.a' in x or f'libpresonus_{('rm' if role == 'client' else 'cs18')}_components.a' in x for x in cmd)), 'GC/aggregate/opposite facade forbidden')
        linked = {str(helper.absolute(x, B)) for x in cmd if x.endswith('.a')}
        need(str(archive) in linked and set(providerpins) <= linked, 'actual role+all5vendor link inputs required')
        cmd[cmd.index('-o') + 1] = str(O / (role + '-replay'))
        cmd = [x for x in cmd if not x.startswith('-Wl,--dependency-file=')]
        cmd += ['-Wl,--no-demangle', '-Wl,-Map,' + str(O / (role + '-link.map'))]
        need(all((sha(k) == v for k, v in pins.items())), 'archive changed before relink')
        run(role + '-link', cmd, B)
        need(all((sha(k) == v for k, v in pins.items())), 'archive changed during relink')
        need(sha(O / (role + '-replay')) == sha(B / target), 'isolated differs canonical executable')
        text = (O / (role + '-link.map')).read_text()
        selected = sorted(set(re.findall('libpresonus_' + base + '_components\\.a\\(([^)]+)\\)', text)))
        need(selected and all((n in now for n in selected)), 'actual selected members absent')
        changed = sorted(set(selected) & changes.keys())
        allchanges[role] = changed
        arc_symbols = run(role + '-archive-symbols', ['nm', '-g', '--defined-only', archive])
        exe_symbols = run(role + '-executable-symbols', ['nm', '-g', O / (role + '-replay')])
        other = 'server' if role == 'client' else 'client'
        need(family(arc_symbols, role) and family(exe_symbols, role) and (not family(arc_symbols, other)) and (not family(exe_symbols, other)), 'own/opposite concrete transport family mismatch')
        need(len(now.get('DiceManagerTransport.cpp.o' if role == 'client' else 'NoaaManagerTransport.cpp.o', [])) == 1, 'own adapter member missing')
        need(('NoaaManagerTransport.cpp.o' if role == 'client' else 'DiceManagerTransport.cpp.o') not in now, 'opposite adapter in facade')
        for name in changed:
            hits = []
            for e in entries:
                argv = helper.arguments(e)
                obj = helper.output_path(argv, pathlib.Path(e['directory']), e.get('output'))
                if obj.name == name and obj.is_file() and (sha(obj) in now[name]):
                    hits.append((e, obj))
            selected_hits = hits
            resolution = {'member_hash_multimap': now[name], 'selected_hashes': sorted(set(now[name])), 'method': 'unique member basename/hash'}
            if len(now[name]) > 1:
                demands = []
                lines = text.splitlines()
                marker = str(archive) + '(' + name + ')'
                for i, line in enumerate(lines[:-1]):
                    if line.strip() == marker:
                        following = lines[i + 1].strip()
                        if following.endswith(')') and ' (' in following:
                            demands.append(following.rsplit(' (', 1)[1][:-1])
                need(demands, 'changed selected duplicate lacks exact map demand ' + name)
                definitions = {}
                byhash = {}
                for e, obj in hits:
                    h = sha(obj)
                    byhash.setdefault(h, []).append((e, obj))
                    nm = run(role + '-' + name + '-' + h[:12] + '-definitions', ['nm', '-g', '--defined-only', obj])
                    definitions[h] = {line.split()[-1] for line in nm.splitlines() if line.split()}
                selected_hashes = set()
                attributions = []
                for symbol in sorted(set(demands)):
                    owners = [h for h, names in definitions.items() if symbol in names]
                    need(len(owners) == 1, 'ambiguous changed member demand needs further relocation/source evidence: ' + name + ' ' + symbol)
                    selected_hashes.add(owners[0])
                    attributions.append(dict(demanded_symbol=symbol, unique_member_sha256=owners[0]))
                selected_hits = []
                for h in sorted(selected_hashes):
                    need(len(byhash[h]) == 1, 'duplicate selected hash maps multiple canonical compile objects ' + name)
                    selected_hits.extend(byhash[h])
                resolution = dict(member_hash_multimap=now[name], selected_hashes=sorted(selected_hashes), method='exact no-demangle link-map demanded symbol with unique hash-matched canonical object definition', demand_attributions=attributions, unselected_same_basename_hashes=[h for h in now[name] if h not in selected_hashes])
            else:
                need(len(hits) == 1, 'changed selected member needs unique actual compile object: ' + name)
            for e, obj in selected_hits:
                source = helper.absolute(e['file'], pathlib.Path(e['directory']))
                bound = helper.bind(R, obj, str(source.relative_to(R)))
                relocations = run(role + '-' + name + '-' + sha(obj)[:12] + '-relocations', ['objdump', '-dr', obj])
                closures.append(dict(role=role, member=name, selected_member_resolution=resolution, binding=bound, relocation_observation='See hash-bound exact object objdump log; no runtime behavior inference'))
                observed[str(source.relative_to(R))] = helper.arguments(e)
        roles.append(dict(role=role, archive=ref(archive), link_file=ref(lf), canonical_executable=ref(B / target), isolated_executable=ref(O / (role + '-replay')), link_map=ref(O / (role + '-link.map')), selected_members=selected, selected_member_hashes={n: now[n] for n in selected}, changed_members_selected=changed, own_provider_symbols=family(exe_symbols, role), opposite_symbols=[], no_gc=True))
        deltas.append(dict(role=role, previous_archive_sha256=old[str(archive)], current_archive_sha256=pins[str(archive)], member_delta=changes, current_members=now))
    common_units = ['Protocol', 'AvbManagerLookup', 'AvbManagerReceive', 'Streams', 'AvbManagerStreams', 'AvbManagerTransmit', 'AvbManagerMac']
    common_bindings = []
    for name in common_units:
        source = 'uc-library/src/Presonus/AVB/' + name + '.cpp'
        matches = [e for e in entries if helper.absolute(e['file'], pathlib.Path(e['directory'])) == R / source]
        need(len(matches) == 1, 'unique shared AVB compile required ' + source)
        e = matches[0]
        obj = helper.output_path(helper.arguments(e), pathlib.Path(e['directory']), e.get('output'))
        binding = helper.bind(R, obj, source)
        undefined = run('common-' + name + '-undefined', ['nm', '-u', obj])
        need(not family(undefined, 'client') and (not family(undefined, 'server')), 'shared AVB imports role-specific transport')
        need(all((role['selected_member_hashes'].get(obj.name, [sha(obj)]) == [sha(obj)] for role in roles)), 'shared AVB object differs selected archive member')
        common_bindings.append(dict(source=source, binding=binding, forbidden_transport_imports=[]))
    save(O / 'COMMON-COMPILE-CLOSURE.json', common_bindings)
    routing = 'uc-library/src/Presonus/AVB/AvbComponentRouting.cpp'
    routeentries = [e for e in entries if helper.absolute(e['file'], pathlib.Path(e['directory'])) == R / routing]
    need(len(routeentries) == 1, 'unique routing production compile')
    routeargs = helper.arguments(routeentries[0])
    rtti = [x for x in routeargs if x in ('-frtti', '-fno-rtti')]
    need(rtti and rtti[-1] == '-frtti', 'routing effective RTTI flag must be on')
    routeobj = helper.output_path(routeargs, pathlib.Path(routeentries[0]['directory']), routeentries[0].get('output'))
    routingbinding = helper.bind(R, routeobj, routing)
    save(O / 'RTTI-TRANSITION.json', dict(binding=routingbinding, flags=rtti, selected_roles=[r['role'] for r in roles if routeobj.name in r['selected_members']], note='RTTI source/compile transition bound; no runtime behavior inference from member/hash changes'))
    save(O / 'ROLE-RELINKS.json', roles)
    save(O / 'ARCHIVE-MEMBER-DELTA.json', deltas)
    save(O / 'COMPILE-CLOSURE.json', closures)
    runtime = B / 'libAvbManagerStreamControlNativeProvider.so'
    oldruntime = read(P / 'RUNTIME-PROVIDER.json')
    need(sha(runtime) == oldruntime['provider']['sha256'], 'native runtime bridge changed; separate review')
    ldd = run('runtime-ldd', ['ldd', runtime])
    run('runtime-undefined', ['nm', '-u', runtime])
    loaded = {x: sha(x) for x in re.findall('(?:=>\\s+|^\\s*)(/[^\\s]+)', ldd, re.M) if pathlib.Path(x).is_file()}
    need(loaded == oldruntime['ldd_resolved_hashes'], 'runtime system closure changed')
    save(O / 'RUNTIME-PROVIDER.json', dict(provider=ref(runtime), ldd_resolved_hashes=loaded, unchanged_from07=True))
    tests = run('registered-tests', [R / 'uc-library/.venv/bin/ctest', '--test-dir', B, '--show-only=json-v1'])
    tests = json.loads(tests)['tests']
    tests = [dict(name=t['name'], command=t['command']) for t in tests if t['name'].startswith('sqlite16_avb_')]
    prior = read(P / 'REPLAY_ARGV.json')
    need(len(tests) == 33 and {x['name'] for x in tests} == {x['name'] for x in prior}, 'exact existing33 task-role registrations')
    need(all(('replay' in t['command'] and '--archive-bindings' in t['command'] for t in tests)), 'unexpected registered AVB command')
    save(O / 'REGISTERED-33.json', tests)
    need(all((sha(k) == v for k, v in pins.items())), 'final archive/provider drift')
    current_bindings = {str(checker.relative_to(R)): sha(checker), str((R / 'uc-library/tools/recovery/canonical_compile_bindings.py').relative_to(R)): sha(R / 'uc-library/tools/recovery/canonical_compile_bindings.py')}
    for binding in [x['binding'] for x in closures] + [x['binding'] for x in common_bindings] + [routingbinding]:
        current_bindings.update(binding['files'])
        for item in binding['objects']:
            for field in ('object', 'depfile'):
                current_bindings[item[field]['path']] = item[field]['sha256']
        for field in ('cache', 'compile_commands'):
            current_bindings[binding[field]['path']] = binding[field]['sha256']
    files = [p for p in O.iterdir() if p.is_file()]
    save(O / 'CANDIDATE.json', dict(version=1, pins=pins, release=release_binding, prior_manifest=ref(P / a.prior_manifest_name), producer=ref(__file__), evidence=[ref(p) for p in sorted(files)], current_compile_bindings=current_bindings, system_link_pins=system, changed_selected_members=allchanges, changed_selected_source_commands=observed, fresh_native_execution=False, replays_executed=0, readiness_credit=0, required_root_review='Exact changed selected membership/source/dependency/RTTI effects, including UC root/server changes. Hash delta is not behavior evidence. Root review binds candidate+member delta+compile closure and explicit same changed-member sets before final manifest seal.', created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print('Candidate prepared; no native or33replay executed; exact Root review required before seal')
if __name__ == '__main__':
    main()
