"""Check canonical exact3 definitions/call relocations and retained native25.

No compilation, capture, temporary-workspace import or expected-value synthesis.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess

BASE = Path(__file__).resolve().parent
ELF_SHA = '304c6cd1f7b4319c4f82ceaa241ab59736a0a6a8495dc2a980d855ec5aa449a0'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--elf', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    commands = []

    def run(argv):
        result = subprocess.run(list(map(str, argv)), text=True, capture_output=True)
        commands.append(dict(argv=list(map(str, argv)), returncode=result.returncode, stdout=result.stdout, stderr=result.stderr))
        assert result.returncode == 0, commands[-1]
        return result.stdout

    for name, expected in json.loads((BASE / 'FIXTURE-BINDINGS.json').read_text()).items():
        assert Path(name).name == name and sha(BASE / name) == expected, name
    originals = json.loads((BASE / 'ORIGINALS.json').read_text())
    assert len(originals) == 3 and len({r['mangled'] for r in originals}) == 3
    # Verify original identity/ranges without executing or reconstructing Core.
    from elftools.elf.elffile import ELFFile
    assert sha(args.elf) == ELF_SHA
    with args.elf.open('rb') as stream:
        elf = ELFFile(stream)
        symbols = {s.name: s for s in elf.get_section_by_name('.symtab').iter_symbols()}
        for original in originals:
            symbol = symbols[original['mangled']]
            section = elf.get_section(symbol['st_shndx'])
            assert symbol['st_value'] == original['address'] and symbol['st_size'] == original['size']
            assert symbol['st_shndx'] == original['section']
            offset = section['sh_offset'] + symbol['st_value'] - section['sh_addr']
            assert offset == original['file_offset']
            stream.seek(offset)
            assert hashlib.sha256(stream.read(symbol['st_size'])).hexdigest() == original['range_sha256']
    archive_nm = run(['nm', '--defined-only', args.archive])
    executable_nm = run(['nm', '--defined-only', args.exe])
    for original in originals:
        name = original['mangled']
        for text in [archive_nm, executable_nm]:
            assert sum(len(parts := line.split()) >= 3 and parts[-2] == 'T' and parts[-1] == name for line in text.splitlines()) == 1, name
    library = BASE.parents[2]
    sources = [BASE / 'Replay.cpp', library / 'src/Presonus/Surface/FatChannelClipboard.cpp', library / 'src/Presonus/Surface/FatChannelClipboardPaste.cpp']
    compile_db = args.build / 'compile_commands.json'
    entries = json.loads(compile_db.read_text())
    objects = []
    compilation = []
    for source in sources:
        matches = [e for e in entries if Path(e['file']).resolve() == source.resolve()]
        assert len(matches) == 1, (source, len(matches))
        entry = matches[0]
        argv = entry.get('arguments') or shlex.split(entry['command'])
        obj = Path(argv[argv.index('-o') + 1])
        if not obj.is_absolute():
            obj = Path(entry['directory']) / obj
        objects.append(obj)
        compilation.append(dict(entry=entry, source_sha256=sha(source), object=str(obj), object_sha256=sha(obj)))
    relocations = run(['objdump', '-dr', *objects])
    for original in originals:
        # Require an actual relocation record, not a symbol's disassembly label.
        pattern = r'\bR_\S+\s+' + re.escape(original['mangled']) + r'(?:[+-]0x[0-9a-f]+)?\s*$'
        assert any(re.search(pattern, line) for line in relocations.splitlines()), original['mangled']
    observations = []
    for n, count in [(1, 9), (2, 8), (3, 8)]:
        fixture_path = BASE / ('fixtures' + str(n) + '.json')
        fixture = json.loads(fixture_path.read_text())
        assert fixture['elf_sha256'] == ELF_SHA and fixture['original'] == originals[n - 1]
        assert len(fixture['cases']) == count
        for case in fixture['cases']:
            assert case['execution']['returned'] and case['execution']['stack_restored'] and case['execution']['executed']
            command = ['filter', *case['args']] if n == 1 else ['init' if n == 2 else 'paste', str(case['case'])]
            actual = run([args.exe, *command]).strip()
            assert actual == case['expected'], (n, case, actual)
            observations.append(dict(fixture=n, args=command, actual=actual))
    assert len(observations) == 25
    output = dict(passed=True, exact_originals=originals, fixture_cases=25, native_recaptured=False, production_archive_sha256=sha(args.archive), executable_sha256=sha(args.exe), compile_commands_sha256=sha(compile_db), compilation=compilation, commands=commands, observations=observations, scope='Retained accepted native25 equality and current exact names/call relocations only; no admission, ARM ABI, original return declaration or hardware claim.')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, indent=2) + '\n')


if __name__ == '__main__':
    main()
