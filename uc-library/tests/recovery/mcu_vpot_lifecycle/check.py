"""Replay exact app instructions and externally built canonical host targets.

This checker never compiles or changes canonical sources. Native Core calls
remain opaque boundaries. Host provider cleanup is measured independently.
"""
import argparse
import hashlib
import io
import json
import pathlib
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import native
from elftools.elf.elffile import ELFFile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = native.ROOT


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_original(row, elf_key, hash_key, symbol_key, address_key, size_key,
                    offset_key, range_key):
    path = ROOT / row[elf_key]
    blob = path.read_bytes()
    assert hashlib.sha256(blob).hexdigest() == row[hash_key], path
    elf = ELFFile(io.BytesIO(blob))
    matches = elf.get_section_by_name('.symtab').get_symbol_by_name(row[symbol_key])
    assert matches and len(matches) == 1, row[symbol_key]
    sym = matches[0]
    assert sym['st_info']['type'] == 'STT_FUNC'
    assert (sym['st_value'], sym['st_size']) == (row[address_key], row[size_key])
    section = elf.get_section(sym['st_shndx'])
    assert section.name == '.text'
    offset = section['sh_offset'] + sym['st_value'] - section['sh_addr']
    assert offset == row[offset_key]
    body = blob[offset:offset + sym['st_size']]
    assert hashlib.sha256(body).hexdigest() == row[range_key]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--executable', type=pathlib.Path, required=True)
    ap.add_argument('--references-executable', type=pathlib.Path, required=True)
    ap.add_argument('--out', type=pathlib.Path, required=True)
    args = ap.parse_args()
    output_parent = args.out.resolve()
    assert output_parent.is_relative_to(ROOT / 'temp'), 'Use project temp output'
    output_parent.mkdir(parents=True, exist_ok=True)
    out = pathlib.Path(tempfile.mkdtemp(prefix='run-', dir=output_parent))
    commands = []

    def command(argv, label):
        result = subprocess.run(list(map(str, argv)), cwd=ROOT, text=True,
                                capture_output=True)
        (out / (label + '.stdout.log')).write_text(result.stdout)
        (out / (label + '.stderr.log')).write_text(result.stderr)
        commands.append({'argv': list(map(str, argv)), 'exit_code': result.returncode})
        result.check_returncode()
        return result.stdout

    bindings = json.loads((HERE / 'targets.json').read_text())
    for path, digest in bindings['source_bindings'].items():
        assert sha(ROOT / path) == digest, 'Reviewed source changed: ' + path
    rows = bindings['targets']
    assert len(rows) == 4 and len({(r['original_elf_sha256'], r['mangled']) for r in rows}) == 4
    for row in rows:
        verify_original(row, 'input_elf', 'original_elf_sha256', 'mangled',
                        'address', 'size', 'file_offset', 'bytes_sha256')
    for row in bindings['field_mapping_app_evidence']:
        verify_original(row, 'elf_path', 'elf_sha256', 'mangled', 'address',
                        'size', 'file_offset', 'raw_sha256')
    provider = bindings['allocator_provider']
    assert sha(ROOT / provider['provider_path']) == provider['provider_sha256']

    observations = []
    for row in rows:
        cases = [(0, 0, False)] if 'C2E' in row['mangled'] else [
            (a, b, image) for a, b in ((0, 0), (0x420000, 0), (0, 0x421000),
                                      (0x420000, 0x421000), (0x420000, 0x420000))
            for image in (False, True)]
        for a, b, image in cases:
            result = native.run(row, a, b, image)
            ctor, deleting = 'C2E' in row['mangled'], 'D0Ev' in row['mangled']
            assert result['returned_r0'] == native.OBJ
            assert result['real_host_free_calls'] == int(deleting)
            assert result['deallocated'] == deleting
            assert result['object_readable_after'] != deleting
            if ctor:
                assert result['object_words_after'][22:26] == [0, 0, 0, 0]
                assert [e['boundary'] for e in result['events'] if 'boundary' in e] == ['Slider_C2_boundary']
            else:
                removes = [e['arguments'][:2] for e in result['events']
                           if e.get('boundary') == 'removeObserver_boundary']
                assert removes == [[x, native.OBJ + 0x44] for x in (a, b) if x]
                assert result['bitmap_refcount_after'] == (2 if image else 3)
                boundaries = [e['boundary'] for e in result['events'] if 'boundary' in e]
                assert boundaries.count('Control_D2_boundary') == 1
                assert boundaries.count('operator_delete_adapter') == int(deleting)
                if deleting:
                    assert result['provider_instructions'] == [
                        0x88af4, 0x88af8, 0x88afc, 0x3e514, 0x3e518, 0x3e51c]
            observations.append(result)

    executables = [args.executable.resolve(strict=True),
                   args.references_executable.resolve(strict=True)]
    nm = command(['nm', '--defined-only', executables[0]], 'symbols')
    emitted = {line.split()[-1]: line.split()[0] for line in nm.splitlines()
               if len(line.split()) >= 3}
    for row in rows:
        assert row['mangled'] in emitted, row['mangled']
    text = command([executables[0]], 'host-observers')
    pattern = re.compile(r'variant=D([012]) primary=([01]) pattern=([0-4]) '
                         r'removals=([012,]*) actual_frees=([01]) observer_counts=0,0,0')
    parsed = [pattern.fullmatch(line) for line in text.splitlines()]
    assert len(parsed) == 30 and all(parsed)
    seen = set()
    for match in parsed:
        variant, primary, case, removes, frees = match.groups()
        key = (int(variant), int(primary), int(case))
        assert key not in seen
        seen.add(key)
        # Native app trace is the source of the style/dot order expectation.
        native_case = [r for r in observations if ('D' + variant + 'Ev') in r['mangled']
                       and not r['image_present']][int(case)]
        native_removes = [e['arguments'][0] for e in native_case['events']
                          if e.get('boundary') == 'removeObserver_boundary']
        expected = [0 if p == 0x420000 else 1 for p in native_removes]
        if int(primary):
            expected.append(2)  # Actual pinned Control source cleanup; native Core excluded.
        assert removes == ''.join(str(v) + ',' for v in expected)
        assert int(frees) == int(variant == '0')
    references_symbols = command(['nm', '--defined-only', executables[1]],
                                 'references-symbols')
    references_emitted = {line.split()[-1]: line.split()[0]
                          for line in references_symbols.splitlines()
                          if len(line.split()) >= 3}
    ctor = next(r for r in rows if 'C2E' in r['mangled'])
    host_c2 = ctor['mangled']
    host_c1 = host_c2.replace('ControlC2E', 'ControlC1E')
    # This host compiler aliases C1/C2; do not infer a native C1 identity.
    assert references_emitted[host_c1] == references_emitted[host_c2]
    reference_lines = command([executables[1]], 'host-references').splitlines()
    assert len(reference_lines) == 2
    constructor = re.fullmatch(
        r'constructor image_present=([01]) style_present=([01]) '
        r'dot_present=([01]) portable_value=(-?\d+) extra_refs_present=([01]),([01])',
        reference_lines[0])
    assert constructor, reference_lines[0]
    observed_host_fields = list(map(int, constructor.groups()[:3]))
    native_ctor = next(r for r in observations if r['mangled'] == host_c2)
    observed_native_fields = [int(native_ctor['object_words_after'][offset // 4] != 0)
                              for offset in (0x58, 0x60, 0x64)]
    assert observed_host_fields == observed_native_fields
    # Native0x5c is observed zero but lacks a typed value_ mapping here.
    # Do not silently use portable_value as its native counterpart.
    assert tuple(map(int, constructor.groups()[3:])) == (0, 0, 0)
    assert reference_lines[1] == (
        'actual_host_delete_calls=1 image_refs=0 strip_refs=0 slice_refs=0')
    constructor_comparison = {
        'mangled': host_c2, 'native_offsets': [0x58, 0x60, 0x64],
        'native_present': observed_native_fields, 'host_present': observed_host_fields,
        'observed_before_mutation': True, 'native_unmapped_zero_word': 0x5c,
        'host_C1_C2_alias': references_emitted[host_c2],
        'domain': 'App image/style/dot null initialization only; opaque SliderC2 '
                  'initialization and original class layout excluded.'}
    inputs = [HERE / name for name in ('check.py', 'native.py', 'targets.json',
                                      'HostObservers.cpp', 'HostReferences.cpp')]
    report = {'result': 'PASS', 'canonical_externally_built': True,
              'commands': commands, 'native_observations': observations,
              'host_observer_cases': 30, 'host_reference_cleanup_cases': 1,
              'constructor_comparison': constructor_comparison,
              'exact_targets': rows, 'emitted_symbols': {r['mangled']: emitted[r['mangled']] for r in rows},
              'input_sha256': {str(p): sha(p) for p in inputs + executables},
              'limitations': bindings['scope'], 'admission': False}
    (out / 'RESULT.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS:31 exact app/provider native cases;30 actual pinned observer host cases;'
          '1 actual host bitmap-reference/deletion case. Evidence:', out)


if __name__ == '__main__':
    main()
