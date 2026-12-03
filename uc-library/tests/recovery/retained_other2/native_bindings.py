"""Recheck retained native ELF/range identities only; never execute Core bodies."""
import argparse
import hashlib
import json
from pathlib import Path
from elftools.elf.elffile import ELFFile


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify(path, item):
    with Path(path).open('rb') as stream:
        elf = ELFFile(stream)
        candidates = [s for name in ['.symtab', '.dynsym']
                      for table in [elf.get_section_by_name(name)] if table is not None
                      for s in (table.get_symbol_by_name(item['mangled']) or [])
                      if s['st_value'] == item['address'] and s['st_size'] == item['size']
                      and s['st_shndx'] == item['section']]
        if not candidates:
            raise ValueError('Missing exact native row: ' + item['mangled'])
        section = elf.get_section(item['section'])
        if section.name != item['section_name'] or section['sh_type'] == 'SHT_NOBITS':
            raise ValueError('Wrong native section')
        off = section['sh_offset'] + item['address'] - section['sh_addr']
        if off != item['file_offset']:
            raise ValueError('Wrong native file mapping')
        if not (section['sh_addr'] <= item['address'] and item['address'] + item['size'] <= section['sh_addr'] + section['sh_size']):
            raise ValueError('Native range escapes actual section')
        stream.seek(off)
        body = stream.read(item['size'])
        if hashlib.sha256(body).hexdigest() != item['range_sha256'] or body.hex() != item['range_hex']:
            raise ValueError('Original native byte range differs')
    return {'path': str(path), 'mangled': item['mangled'], 'address': item['address'],
            'size': item['size'], 'section': item['section_name'], 'file_offset': off,
            'sha256': item['range_sha256'], 'execution': False}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repository', required=True, type=Path)
    p.add_argument('--fixtures-dir', required=True, type=Path)
    a = p.parse_args()
    target = json.loads((a.fixtures_dir / 'targeted-fixtures.json').read_text())
    daw = json.loads((a.fixtures_dir / 'daw-fixtures.json').read_text())
    root = a.repository
    inputs = dict(daw['inputs'])
    inputs[target['original']['elf_path']] = target['original']['elf']
    for path, expected in inputs.items():
        if sha(root / path) != expected:
            raise ValueError('Native input SHA mismatch: ' + path)
    rows = [verify(root / target['original']['elf_path'], target['original'])]
    surface = root / 'rootfs/CS18_v13840/home/root/surface'
    rows.append(verify(surface, daw['original']))
    # Retain exact old provider range identities as byte verification only.
    rows.append(verify(surface, daw['boundaries']['component']))
    rows.extend(verify(surface, x) for x in daw['boundaries']['setup'])
    for key, path in [('delete', 'usr/lib/libstdc++.so.6.0.10'),
                      ('free', 'lib/libc-2.9.so'), ('malloc', 'lib/libc-2.9.so')]:
        rows.append(verify(root / 'rootfs/CS18_v13840' / path, daw['boundaries'][key]))
    print(json.dumps({'version': 1, 'input_hashes': inputs, 'verified_ranges': rows,
                      'scope': 'Byte/range provenance refresh only, no execution or Core body reconstruction.'}))


if __name__ == '__main__':
    main()
