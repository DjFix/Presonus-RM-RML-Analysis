#!/usr/bin/env python3
"""Bind an integrated CTest result to previously recorded, unchanged inputs."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--platform', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--test-union', type=Path, help='Explicit reviewed finite guard-only resume union')
    args = parser.parse_args()
    library = args.library.resolve()
    repository = args.repository.resolve()
    evidence = args.evidence.resolve()
    baseline = json.loads((args.baseline or library / 'validation/integration.json').read_text())
    for name, expected in baseline['files'].items():
        if digest(library / name) != expected:
            raise SystemExit(f'Integrated input changed: {name}; rebuild and record new inputs first')
    union_result = None
    if args.test_union:
        import sys
        sys.path.insert(0, str(library / 'tools/recovery'))
        from linux15_guard_resume import file_ref, load, verify_union
        union_ref = file_ref(repository, args.test_union.resolve())
        union_result = verify_union(repository, union_ref)
        if union_result['files'] != baseline['files'] or union_result['test_suites'] != baseline['test_suites']:
            raise SystemExit('Union baseline mismatch')
        union_document = load(repository, union_ref)
        union_review = load(repository, union_document['review'])
        log = repository / union_review['original_tests']['path']
    else:
        log = evidence / 'tests.log'
    match = re.search(r'^100% tests passed(?:, 0 tests failed)? out of (\d+)\s*$',
                      log.read_text(), re.MULTILINE)
    if union_result is None and (match is None or int(match[1]) != baseline['test_suites']):
        raise SystemExit('CTest log does not prove the expected suite count')
    report = dict(platform=args.platform, ctest_passed=True,
                  test_suites=baseline['test_suites'], files=baseline['files'],
                  test_log=str(log.relative_to(repository)), test_log_sha256=digest(log),
                  logs={str(path.relative_to(repository)): digest(path)
                        for path in ((log,) if union_result is not None else (evidence / 'configure.log', evidence / 'build.log', log))},
                  hardware_verified=False)
    if union_result is not None:
        # The original failed log remains raw; this is explicitly a verified union.
        report['test_result_mode'] = 'bounded_failed_test_resume'
        report['test_union'] = union_ref
        report['test_runs'] = {
            'original_commands': union_review['original_commands'],
            'original_tests': union_review['original_tests'],
            'retry_commands': union_review['retry_commands'],
            'retry_tests': union_review['retry_tests']}
        report['logs'] = {union_review['original_tests']['path']: union_review['original_tests']['sha256'],
                          union_review['retry_tests']['path']: union_review['retry_tests']['sha256']}
        if 'partial_retry' in union_review:
            report['test_runs']['partial_retry'] = union_review['partial_retry']
            partial_log=union_review['partial_retry']['tests']
            report['logs'][partial_log['path']]=partial_log['sha256']
            partial_detail=union_review['partial_retry']['last_test_log']
            final_detail=load(repository,union_review['retry_commands'])[0]['last_test_log']
            report['test_runs']['final_last_test_log']=final_detail
            report['logs'][partial_detail['path']]=partial_detail['sha256']
            report['logs'][final_detail['path']]=final_detail['sha256']
        for name in ('configure', 'build'):
            original = union_result['original_labels'][name]
            report['logs'][str((repository / union_review['original_commands']['path']).parent.relative_to(repository) / (name+'.log'))] = digest((repository / union_review['original_commands']['path']).parent / (name+'.log'))
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    (evidence / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(platform=args.platform, test_suites=baseline['test_suites'],
                          input_files=len(report['files']), inputs_unchanged=True)))


if __name__ == '__main__':
    main()
