"""Early integration checks; final Linux, installed-role and readiness gates remain required."""
import hashlib
import json
from pathlib import Path
import re


class PreflightError(ValueError):
    pass


CODE_SUFFIXES = {'.cpp', '.hpp', '.h', '.c', '.cc', '.cxx', '.inc', '.cmake',
                 '.py', '.json', '.txt', '.sh'}


def source_inputs(library):
    paths = {library / 'CMakeLists.txt'}
    for name in ('src', 'include', 'tests', 'cmake', 'tools'):
        paths.update(p for p in (library / name).rglob('*')
                     if p.is_file() and p.suffix in CODE_SUFFIXES
                     and '__pycache__' not in p.parts)
    for path in paths:
        if not path.resolve().is_relative_to(library.resolve()):
            raise PreflightError('Integration input escapes library: ' + str(path))
    return paths


def snapshot(library):
    return {str(p.relative_to(library)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(source_inputs(library))}


def verify_snapshot(library, frozen):
    current = snapshot(library)
    changed = sorted(p for p in set(frozen) | set(current)
                     if frozen.get(p) != current.get(p))
    if changed:
        raise PreflightError('Inputs changed during integration: ' + ', '.join(changed))


def installed_headers(library, build):
    """Read CMake's configured install plan, never guess private/public headers."""
    script = build / 'cmake_install.cmake'
    if not script.is_file():
        raise PreflightError('Configure must produce ' + str(script))
    headers = set()
    for body in re.findall(r'file\(INSTALL\b(.*?)\)', script.read_text(), re.S):
        if not re.search(r'\bTYPE FILE\b', body):
            continue
        destination = re.search(r'DESTINATION\s+"([^"]+)"', body)
        for value in re.findall(r'"([^"]+)"', body):
            path = Path(value)
            if not path.is_absolute() or not path.is_relative_to(library / 'include'):
                continue
            name = str(path.relative_to(library))
            if not path.is_file():
                raise PreflightError('Missing installed header source: ' + name)
            expected = '${CMAKE_INSTALL_PREFIX}/' + str(Path(name).parent)
            if destination is None or destination[1] != expected:
                raise PreflightError('Unexpected install destination for ' + name)
            if name in headers:
                raise PreflightError('Duplicate installed header: ' + name)
            headers.add(name)
    if not headers:
        raise PreflightError('No application headers found in configured install plan')
    return headers


def production_groups(library):
    text = (library / 'cmake/ProductionSourceGroups.cmake').read_text()
    groups = {}
    for role, body in re.findall(
            r'set\(PRESONUS_(common|cs18|rm)_SOURCES\s*\n(.*?)\n\)', text, re.S):
        names = body.split()
        if role in groups or not names or len(names) != len(set(names)):
            raise PreflightError('Duplicate or empty production partition: ' + role)
        if any(not n.startswith('src/') or not n.endswith('.cpp') for n in names):
            raise PreflightError('Unsupported production path in ' + role)
        groups[role] = set(names)
    if set(groups) != {'common', 'cs18', 'rm'}:
        raise PreflightError('All three production partitions are required')
    all_sources = set().union(*groups.values())
    actual = {str(p.relative_to(library)) for p in (library / 'src').rglob('*.cpp')}
    if sum(map(len, groups.values())) != len(all_sources) or all_sources != actual:
        raise PreflightError('Unclassified/duplicated production CPPs: ' +
                             repr(sorted(all_sources ^ actual)))
    return groups


def automatic_inputs(library, build):
    from production_paths import check as check_production_paths
    check_production_paths(library)
    groups = production_groups(library)
    headers = installed_headers(library, build)
    paths = set().union(*groups.values()) | headers
    for directory in ('tests', 'cmake', 'tools'):
        paths.update(str(p.relative_to(library))
                     for p in (library / directory).rglob('*')
                     if p.is_file() and p.suffix in CODE_SUFFIXES
                     and '__pycache__' not in p.parts)
    paths.add('CMakeLists.txt')
    return paths, groups, headers


def inspect_configuration(library, build, frozen, extra):
    verify_snapshot(library, frozen)
    paths, groups, headers = automatic_inputs(library, build)
    paths.update(extra)
    for name in paths:
        path = library / name
        if not path.resolve().is_relative_to(library.resolve()) or not path.is_file():
            raise PreflightError('Invalid integration input: ' + name)
    # Use exactly the same strict contracts as the final role audit.
    from audit_role_build_basic_activity import check_production_compile_contracts
    check_production_compile_contracts(library, build, groups)
    return {'passed': True, 'production_cpp': sum(map(len, groups.values())),
            'installed_application_headers': len(headers),
            'additional_inputs': sorted(paths), 'frozen_sources': frozen,
            'scope': 'Early configuration/input checks only; no build, behavior, '
                     'installed-role, integration or readiness gate is waived.'}


def _archive_file_sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inspect_archive_bindings(inventory, repository, build):
    """Check explicit inventory pins after build, without changing any pin/file.

    Shared manifest bytes and linked files are hashed once per invocation.
    Relative paths retain each test's registered WORKING_DIRECTORY semantics.
    This early check does not replace the test's own hash/behavior checks.
    """
    report = {'passed': False, 'tests_with_bindings': 0, 'manifests': [],
              'files': [], 'errors': []}
    groups, raw_cache, file_cache = {}, {}, {}
    repository, build = Path(repository).resolve(), Path(build).resolve()

    def argument(command, flag):
        found = []
        for index, value in enumerate(command):
            if value == flag:
                if index + 1 == len(command) or command[index + 1].startswith('--'):
                    raise ValueError('Missing value for ' + flag)
                found.append(command[index + 1])
            elif value.startswith(flag + '='):
                found.append(value.split('=', 1)[1])
        if len(found) > 1:
            raise ValueError('Duplicate option ' + flag)
        if found and not found[0]:
            raise ValueError('Empty value for ' + flag)
        return found[0] if found else None

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate manifest key: ' + key)
            result[key] = value
        return result

    try:
        if not isinstance(inventory, dict) or not isinstance(inventory.get('tests'), list):
            raise ValueError('Inventory must contain a tests list')
        for test in inventory['tests']:
            if not isinstance(test, dict) or not isinstance(test.get('command'), list) or not all(isinstance(s, str) for s in test['command']):
                raise ValueError('Inventory test command must be a string list')
            name = test.get('name', '<unnamed>')
            try:
                manifest = argument(test['command'], '--archive-bindings')
                expected = argument(test['command'], '--archive-bindings-sha256')
                if manifest is None and expected is None:
                    continue
                if manifest is None or expected is None:
                    raise ValueError('Both archive-bindings options are required')
                if not re.fullmatch('[0-9a-f]{64}', expected):
                    raise ValueError('Manifest SHA-256 must be lowercase hex64')
                properties = test.get('properties', [])
                if not isinstance(properties, list) or not all(isinstance(p, dict) for p in properties):
                    raise ValueError('Test properties must be a dictionary list')
                dirs = [p['value'] for p in properties if p.get('name') == 'WORKING_DIRECTORY']
                if len(dirs) > 1 or (dirs and not isinstance(dirs[0], str)):
                    raise ValueError('Invalid WORKING_DIRECTORY')
                cwd = Path(dirs[0]) if dirs else build
                cwd = cwd.resolve() if cwd.is_absolute() else (build / cwd).resolve()
                path = Path(manifest)
                path = path.resolve() if path.is_absolute() else (cwd / path).resolve()
                key = (str(path), expected)
                group = groups.setdefault(key, {'path': str(path), 'expected_sha256': expected,
                                               'uses': [], 'errors': []})
                group['uses'].append({'test': name, 'working_directory': str(cwd)})
                report['tests_with_bindings'] += 1
            except (ValueError, KeyError, TypeError) as error:
                report['errors'].append({'test': name, 'error': str(error)})
    except (ValueError, KeyError, TypeError) as error:
        report['errors'].append({'error': str(error)})
    for (name, expected), group in groups.items():
        try:
            path = Path(name)
            if name not in raw_cache:
                raw = path.read_bytes()
                raw_cache[name] = (hashlib.sha256(raw).hexdigest(), raw)
            actual, raw = raw_cache[name]
            group['actual_sha256'] = actual
            if actual != expected:
                raise ValueError('Manifest hash drift')
            mapping = json.loads(raw, object_pairs_hook=pairs)
            if not isinstance(mapping, dict) or not mapping or not all(
                isinstance(p, str) and p and isinstance(h, str) and re.fullmatch('[0-9a-f]{64}', h)
                for p, h in mapping.items()):
                raise ValueError('Manifest must be a nonempty path -> SHA-256 map')
            for cwd in sorted({use['working_directory'] for use in group['uses']}):
                for bound, wanted in mapping.items():
                    linked = Path(bound)
                    linked = linked.resolve() if linked.is_absolute() else (Path(cwd) / linked).resolve()
                    token = str(linked)
                    if token not in file_cache:
                        try:
                            file_cache[token] = {'path': token, 'actual_sha256': _archive_file_sha256(linked)}
                        except OSError as error:
                            file_cache[token] = {'path': token, 'error': str(error)}
                    observed = file_cache[token]
                    if observed.get('actual_sha256') != wanted:
                        group['errors'].append({'path': token, 'expected_sha256': wanted,
                                                **observed, 'error': observed.get('error', 'Linked file hash drift')})
        except (OSError, ValueError, UnicodeError) as error:
            group['errors'].append({'error': str(error)})
        if group['errors']:
            report['errors'].append({'manifest': name, 'errors': group['errors']})
        report['manifests'].append(group)
    report['files'] = list(file_cache.values())
    report['unique_manifests_checked'] = len(raw_cache)
    report['unique_files_checked'] = len(file_cache)
    report['passed'] = not report['errors']
    return report


def _archive_bindings_main():
    import argparse
    parser = argparse.ArgumentParser(description='Read-only post-build archive pin check')
    parser.add_argument('mode', choices=['archive-bindings'])
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        inventory = json.loads(args.inventory.read_text())
        report = inspect_archive_bindings(inventory, args.repository, args.build)
    except (OSError, ValueError) as error:
        report = {'passed': False, 'errors': [{'error': str(error)}]}
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))
    raise SystemExit(0 if report['passed'] else 1)


if __name__ == '__main__':
    _archive_bindings_main()
