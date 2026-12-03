"""Small isolated codec/cache equivalence tests; never opens operational SQLite."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p/'uc-library/tools/registry/orm.py').is_file())
TOOLS = Path(os.environ.get('PRESONUS_SOURCE_MAP_TEST_TOOLS',
                            str(ROOT/'uc-library/tools'))).resolve()
assert TOOLS.is_relative_to(ROOT), 'Test tools override must remain repository-local'
sys.path[:0] = [str(TOOLS), str(TOOLS/'registry'), str(ROOT/'uc-library/tools/registry')]
from recovery import source_map_fragments as codec

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

merge = load('proposal_merge', TOOLS/'merge_readiness.py')
workflow = load('proposal_workflow', TOOLS/'registry/workflow.py')

class CodecTests(unittest.TestCase):
    def setUp(self):
        self.sources = {'src/a.cpp': 'a'*64, 'include/a.hpp': 'b'*64}
        self.repo = {'third_party/core.h': {'sha256': 'c'*64, 'provider': {'commit': 'pin'}}}
        self.doc = {'kind': 'fixture', 'functions': [
            {'mangled': 'one', 'sources': self.sources, 'repository_sources': self.repo,
             'prior_evidence': {'sources': dict(self.sources)}, 'domain': 'bounded', 'portable_ready': False},
            {'mangled': 'two', 'sources': dict(self.sources), 'repository_sources': copy.deepcopy(self.repo)}],
            'proposed_readiness': {'pending': [{'sources': self.sources}]}}

    def test_roundtrip_shared_identity_and_exact_registry_id(self):
        original = copy.deepcopy(self.doc)
        encoded = codec.compact_document(self.doc)
        decoded = codec.resolve_document(json.loads(json.dumps(encoded)))
        self.assertEqual(self.doc, original)
        self.assertEqual(decoded, original)
        self.assertIs(decoded['functions'][0]['sources'], decoded['functions'][1]['sources'])
        self.assertIs(decoded['functions'][0]['sources'], decoded['proposed_readiness']['pending'][0]['sources'])
        self.assertIs(decoded['functions'][0]['sources'], decoded['functions'][0]['prior_evidence']['sources'])
        self.assertEqual(codec.source_map_id(self.sources), hashlib.sha256(workflow.reg.encode(list(self.sources.items())).encode()).hexdigest())
        self.assertEqual(list(decoded['functions'][0]['sources']), list(self.sources))
        self.assertEqual(codec.resolve_document(codec.compact_document(encoded)), original)

    def test_legacy_identity_including_pending_list(self):
        self.assertIs(codec.resolve_document(self.doc), self.doc)
        rows = self.doc['functions']
        self.assertIs(codec.resolve_document(rows), rows)

    def test_legacy_binding_values_are_opaque(self):
        document = {'functions': [{'sources': {'source_map_refs': 'path-hash'},
                                  'repository_sources': {'core': {'source_map_refs': {'provider': 'metadata'}}}}]}
        self.assertIs(codec.resolve_document(document), document)
        self.assertEqual(codec.resolve_document(codec.compact_document(document)), document)

    def test_malformed_refs_fail_closed(self):
        base = codec.compact_document(self.doc)
        cases = []
        value = copy.deepcopy(base); value.pop(codec.TABLE); cases.append(value)
        value = copy.deepcopy(base); value['functions'][0][codec.REFS]['sources'] = '0'*64; cases.append(value)
        value = copy.deepcopy(base); first = next(iter(value[codec.TABLE]['maps'])); value[codec.TABLE]['maps'][first]['tampered'] = 'changed'; cases.append(value)
        value = copy.deepcopy(base); value['functions'][0][codec.REFS]['validation'] = next(iter(value[codec.TABLE]['maps'])); cases.append(value)
        value = copy.deepcopy(base); value['functions'][0]['sources'] = self.sources; cases.append(value)
        value = copy.deepcopy(base); value['functions'][0][codec.REFS] = []; cases.append(value)
        value = copy.deepcopy(base); value[codec.TABLE]['version'] = 2; cases.append(value)
        value = copy.deepcopy(base); value[codec.TABLE]['maps'][next(iter(value[codec.TABLE]['maps']))] = []; cases.append(value)
        for value in cases:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    codec.resolve_document(value)
        with patch.object(codec, 'source_map_id', return_value='0'*64):
            with self.assertRaisesRegex(ValueError, 'Conflicting'):
                codec.compact_document({'functions': [{'sources': {'a':'1'}}, {'sources': {'b':'2'}}]})

    def test_size_reduction(self):
        sources = {f'src/file-{index}.cpp': 'a'*64 for index in range(80)}
        document = {'functions': [{'mangled': str(index), 'sources': sources, 'domain':'bounded'} for index in range(120)]}
        before = len(json.dumps(document, indent=2).encode())
        after = len(json.dumps(codec.compact_document(document), indent=2).encode())
        self.assertLess(after, before // 10)
        print(json.dumps({'inline_bytes': before, 'compact_bytes': after, 'reduction_percent': round(100*(1-after/before),2)}))

    def test_actual_readers_and_unchanged_pending_gates(self):
        output = ROOT/'temp/test-work/source-map-fragments'; output.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output) as temp:
            library = Path(temp)/'uc-library'; library.mkdir()
            def write(name, value):
                path = library/name; path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(json.dumps(value)); return hashlib.sha256(path.read_bytes()).hexdigest()
            source = library/'src/a.cpp'; source.parent.mkdir(); source.write_text('int test_value;\n')
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            write('validation/formatting.json', {'format_check_passed':True,'files':{'src/a.cpp':digest}})
            write('validation/integration.json', {'ctest_passed':True,'files':{'src/a.cpp':digest}})
            elf = 'e'*64; mangled = '_ZN1A1fEv'
            for role in ['client','server']:
                write(f'recovered-all/{role}/manifest.json', {'sha256':elf if role=='client' else 'f'*64})
                write(f'recovered-all/{role}/symbols.json', [{'kind':'STT_FUNC','section':12,'size':4,'address':4096,'mangled':mangled}] if role=='client' else [])
            row = {'original_elf_sha256':elf,'mangled':mangled,'sources':{'src/a.cpp':digest},'repository_sources':{},'portable_ready':False,'cpp_compiled':True,'mangling_namespace_checked':True,'domain':'synthetic reader fixture; no admission'}
            proof = {'functions':[dict(row),dict(row)]}
            legacy_sha = write('legacy.json', proof)
            compact_sha = write('compact.json', codec.compact_document(proof))
            for name, file_sha in [('legacy.json',legacy_sha),('compact.json',compact_sha)]:
                cache = merge.ValidationCache()
                resolved = cache.read_json(library/name)
                self.assertEqual(resolved, proof)
                self.assertEqual(cache.sha(library/name), file_sha)
                if name == 'compact.json':
                    self.assertIs(resolved['functions'][0]['sources'],resolved['functions'][1]['sources'])
                entry = dict(row,validation=name,validation_sha256=file_sha)
                evidence = workflow.Evidence(library)
                self.assertEqual(evidence.classify(entry,'pending'),proof)
                evidence.unchanged()
                bad = dict(entry, sources={'src/a.cpp':'0'*64})
                with self.assertRaises(ValueError):
                    workflow.Evidence(library).classify(bad,'pending')
                bad = dict(entry,mangled='_ZN1A7missingEv')
                with self.assertRaises(ValueError):
                    workflow.Evidence(library).classify(bad,'pending')

if __name__ == '__main__':
    unittest.main(verbosity=2)
