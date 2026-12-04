"""NEW UNEXECUTED post-build binder. Root runs only after successful build barrier."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    for key in ('build', 'binding', 'manifest', 'executable', 'cs18-archive', 'rm-archive'):
        p.add_argument('--' + key, required=True)
    a = p.parse_args()
    root = Path(__file__).resolve().parents[2]
    build = Path(a.build).resolve()
    if build != root / 'temp/core-upstream/root-integration-01':
        raise ValueError('Canonical build required')
    digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    manifest = json.loads(Path(a.manifest).read_text())
    for source, expected in manifest['source_sha256'].items():
        if digest(root / source) != expected:
            raise ValueError('Changed accepted source: ' + source)
    helper_path = root / 'uc-library/tools/recovery/canonical_compile_bindings.py'
    spec = importlib.util.spec_from_file_location('network10_bindings', helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    sources = [('common', 'src/Presonus/UC/NetworkClientManager.cpp'),
               ('cs18', 'src/Presonus/Surface/NetworkSetupComponent.cpp')]
    production = []
    details = []
    for role, relative in sources:
        source = 'uc-library/' + relative
        obj = build / f'CMakeFiles/presonus_{role}_objects.dir' / (relative + '.o')
        # Exact canonical output chosen, independent of observation commands.
        proof = helper.bind(root, obj, source)
        details.append(proof)
        production.append({'source': source, 'source_sha256': digest(root / source),
                           'path': str(obj), 'sha256': digest(obj)})
        observed = build / 'CMakeFiles/network_lifecycle10_observation.dir' / (relative + '.o')
        # Exact observed object and its actual executable/link. Canonical
        # objects are separately bound above; they are not executed substitutes.
        # Do not request canonical providers in this instrumented link: they
        # are intentionally overridden, and merged archives can contain both
        # surface/mixer NetworkSetupComponent.cpp.o basenames.
        details.append(helper.bind(root, observed, source, Path(a.executable),
                                   required_archive_names=('libpresonus_uc.a',)))
    archives = [{'role': role, 'path': str(Path(value).resolve()), 'sha256': digest(value)}
                for role, value in [('cs18', a.cs18_archive), ('rm', a.rm_archive)]]
    target = Path(a.binding).resolve()
    if not target.is_relative_to(build):
        raise ValueError('Binding output must be canonical build scratch')
    target.write_text(json.dumps({'executable_sha256': digest(a.executable),
                                 'archives': archives, 'production_objects': production,
                                 'canonical_compile_bindings': details,
                                 'helper_sha256': digest(helper_path),
                                 'scope': 'Distinct canonical and test-observation objects; no readiness/ABI claim.'},
                                indent=2) + '\n')


if __name__ == '__main__':
    main()
