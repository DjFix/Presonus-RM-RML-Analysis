"""Compare independently observed native and real-provider host GPIO lifecycles.
Pointers/FILE handles and source-port layouts are normalized only as stated here.
"""

def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def compare_observations(native, host, bindings):
    expected_host = {(c, m, b) for c in (1, 2) for m in (0, 1, 2) for b in range(8)}
    host_by_key = {}
    for case in host:
        key = (case['ctor'], case['mode'], case['flags_sample'])
        check(key in expected_host and key not in host_by_key, f'Unexpected/duplicate host case: {key}')
        host_by_key[key] = case
    check(set(host_by_key) == expected_host, 'Host must supply all 48 exact observed cases')
    originals = {(x['original_elf_sha256'], x['mangled']): x for x in bindings['original_targets']}
    expected_native = set()
    for sha in {x[0] for x in originals}:
        ctors = [name for elf, name in originals if elf == sha and ('C1E' in name or 'C2E' in name)]
        dtors = [name for elf, name in originals if elf == sha and ('D0E' in name or 'D1E' in name)]
        expected_native.update((sha, c, d, b) for c in ctors for d in dtors for b in range(8))
    seen = set()
    matches = []
    io_names = {'fopen', 'fprintf', 'fclose', 'sprintf', 'fwrite', 'setvbuf', 'rewind', 'fflush', 'fgetc'}
    native_to_host_io = {'fprintf': 'print', 'fclose': 'close', 'fwrite': 'write', 'setvbuf': 'buffer', 'rewind': 'rewind', 'fflush': 'flush', 'fgetc': 'get'}
    for case in native['observations']:
        key = (case['elf_sha256'], case['ctor'], case['dtor'], case['flags_sample'])
        check(key in expected_native and key not in seen, f'Unexpected/duplicate native case: {key}')
        seen.add(key)
        for kind in ('ctor', 'dtor'):
            check(case[kind + '_range_sha256'] == originals[(key[0], case[kind])]['bytes_sha256'], f'Wrong native {kind} range binding')
        ctor = 1 if 'C1E' in case['ctor'] else 2
        deleting = 'D0E' in case['dtor']
        calls = case['calls']
        control_init = [x for x in calls if x['name'] == 'Control.C2']
        check(len(control_init) == 1, 'Expected exactly one native Control C2 boundary')
        obj, tag = control_init[0]['args'][:2]
        state = case['native_pin_state_after_constructor']
        check(state['20'] == obj + 0x1c, 'Wrong original secondary observer association')
        native_io = []
        for call in calls:
            if call['phase'] != 'constructor' or call['name'] not in io_names:
                continue
            if call['name'] == 'fopen':
                path = call['requested_path']
                check(path.startswith('/sys/class/gpio/'), 'Unexpected native GPIO request')
                native_io.append(path.rsplit('/', 1)[-1])
            elif call['name'] != 'sprintf':
                native_io.append(native_to_host_io[call['name']])
        native_dtor = []
        for call in calls:
            if call['phase'] != 'destructor':
                continue
            if '8InputPinD1Ev' in call['name']:
                native_dtor.append('InputPin.D1')
            elif call['name'] == 'fclose':
                native_dtor.append('close')
            elif '7ControlD2Ev' in call['name']:
                native_dtor.append('Control.D2')
            elif call['name'] == 'Core.removeObserver':
                native_dtor.append('removeObserver')
        # This event comes only from the actual allocator bridge observation.
        native_dtor += ['deallocate'] * len(case['actual_free_during_dtor'])
        core = [x for x in calls if x['name'] == 'Core.removeObserver']
        check([x['args'] for x in core] == [[obj + 0x100 + offset, obj] for offset in (8, 12, 16)], 'Native parameter cleanup arguments differ')
        for mode in ([1, 2] if deleting else [0]):
            actual = host_by_key[(ctor, mode, case['flags_sample'])]
            check(actual['tag'] == tag and actual['pin'] == state['4'], f'Constructor values differ: {key}')
            check(actual['state'] == state['8'] and actual['last'] == state['16'], f'Initial debounce state differs: {key}')
            check(actual['observer_matches'] == 1, 'Host secondary observer association differs')
            host_io = [x for x in actual['ctor_trace'].split(',') if x in {'export', 'print', 'close', 'direction', 'write', 'value', 'buffer', 'rewind', 'flush', 'get'}]
            check(host_io == native_io, f'Constructor actual IO order differs: {key}')
            check(actual['dtor_trace'].split(',') == native_dtor, f'Actual cleanup/deallocation order differs: {key}, host mode {mode}')
            check(actual['cleanup'] == 1 and actual['remove'] == len(core) and actual['free'] == len(case['actual_free_during_dtor']), f'Cleanup totals differ: {key}')
            matches.append({'elf_sha256': key[0], 'ctor': case['ctor'], 'dtor': case['dtor'], 'flags_sample': key[3], 'host_mode': mode, 'constructor_io': native_io, 'destructor_trace': native_dtor, 'initial_state': actual['state'], 'initial_last': actual['last']})
    check(seen == expected_native, 'Missing native original lifecycle cases')
    check(len(matches) == 96, 'Expected 64 direct and 32 virtual-delete correspondence checks')
    return {'status': 'PASS', 'native_cases': len(seen), 'host_cases': len(host_by_key), 'exact_original_targets': len(originals), 'comparisons': matches,
            'normalization': 'Per-ELF C1/C2 preserved. Host D1->native D1, host D0 and virtual-delete->native D0. Source-port addresses/FILE handles/layouts are not compared. Original observer this+0x1c maps to actual host secondary-base identity. Native sprintf formatting is reflected in fopen request; host formatPath has no event. Core C2 initialization/removal and original libc semantics are declared boundaries; real host providers run. No binary ABI or broader equivalence claim.'}
