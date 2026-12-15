"""Check retained inputs and require independent acceptance cases before replay."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

# A CI preflight may stream the base revision of this file over stdin.
ROOT = Path.cwd() if __file__ == '<stdin>' else Path(__file__).resolve().parents[1]
LOCK = 'baselines/R12/regression_lock.json'
LOCK_DIGEST = 'e493ad6cf51d599a329a9d82a2bc0b80c89fc6bda7443bb7093f852ad9622862'
FEATURES = 'requirements/feature_acceptance.json'
REGISTER = 'requirements/requirements.json'
ORIGINAL = '35affeaf60448ee318c11ed7c054eb86f1bcd14c'
ROLES = {'present', 'missing', 'corrupt'}
ENGINEERING = {'.fcstd', '.fcmacro', '.step', '.stp', '.brep', '.brp', '.dxf',
               '.stl', '.3mf', '.nc', '.gcode', '.scad', '.iges', '.igs'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read(root, name):
    path = root
    require(name and not Path(name).is_absolute() and '..' not in Path(name).parts,
            f'Invalid controlled path {name}')
    for part in Path(name).parts:
        path = path / part
        require(not path.is_symlink(), f'Linked controlled input {name}')
    return path.read_bytes()


def check_lock(root, lock):
    require(lock['source_commit'] == ORIGINAL and lock['release'] == 'BLOCKED',
            'Incorrect R12 provenance or release state')
    require(REGISTER in lock['sha256'] and 'baselines/R12/holding_tabs_manifest.json' in lock['sha256'],
            'Missing retained manifest')
    for name, expected in lock['sha256'].items():
        require(hashlib.sha256(read(root, name)).hexdigest() == expected,
                f'Retained input changed: {name}')
    requirements = json.loads(read(root, REGISTER))['requirements']
    ids = [row['id'] for row in requirements]
    require(ids and len(set(ids)) == len(ids) and sorted(ids) == lock['requirement_ids'],
            'Missing, duplicate or unknown R12 requirement')
    tests = lock['required_tests']
    require(tests and len(set(tests)) == len(tests), 'Invalid retained test inventory')
    return sorted(ids)


def git(*args):
    return subprocess.check_output(['git', '--no-replace-objects', *args], cwd=ROOT)


def compare_base(base):
    """Compare to GitHub's event base, never a commit chosen by the candidate."""
    require(re.fullmatch('[0-9a-f]{40}', base) and int(base, 16), 'Need exact base commit')
    names = git('ls-tree', '-r', '--name-only', '-z', base).decode().split('\0')
    require(LOCK in names or base == ORIGINAL, 'No trusted regression lock on comparison base')
    changed = git('diff', '--no-ext-diff', '--no-textconv', '--no-renames', '--diff-filter=MDT',
                  '--name-only', '-z', base, 'HEAD', '--', 'baselines', 'sources', 'tests',
                  REGISTER, '.github/CODEOWNERS')
    require(not changed, f'Reviewed inputs changed relative to {base}: {changed!r}')
    prior = json.loads(git('show', f'{base}:{FEATURES}')) if FEATURES in names else []
    changes = git('diff', '--no-ext-diff', '--no-textconv', '--no-renames',
                  '--name-only', '-z', base, 'HEAD').decode().split('\0')
    return prior, set(filter(None, changes))


def check_features(features, requirements, prior=(), changed=()):
    ids = set()
    tests = set()
    covered = set()
    old = {f['id']: f for f in prior}
    require(features, 'No engineering acceptance cases registered')
    for feature in features:
        key = feature['id']
        require(key and key not in ids, f'Duplicate or empty feature ID: {key}')
        ids.add(key)
        require(feature['requirement'] in requirements, f'{key}: missing requirement')
        require(feature['description'].strip() and feature['paths'], f'{key}: missing acceptance scope')
        roles = feature['tests']
        require(set(roles) == ROLES and all(roles.values()) and len(set(roles.values())) == 3,
                f'{key}: require distinct present, missing and corrupt cases')
        require(not tests.intersection(roles.values()), f'{key}: reused acceptance case')
        tests.update(roles.values())
        if key in old:
            require(old[key] == feature, f'Retained feature changed: {key}')
        else:
            covered.update(feature['paths'])
    require(set(old) <= ids, 'Retained feature removed')
    for name in changed:
        if (name.startswith(('sources/', 'scripts/build_', 'requirements/')) or
                Path(name).suffix.lower() in ENGINEERING) and name != FEATURES:
            require(name in covered, f'Engineering change lacks new independent acceptance cases: {name}')
    return tests


def check_inputs(root=ROOT, base=None):
    prior, changed = compare_base(base) if base else ([], set())
    raw = read(root, LOCK)
    require(hashlib.sha256(raw).hexdigest() == LOCK_DIGEST, 'R12 regression lock replaced')
    lock = json.loads(raw)
    ids = check_lock(root, lock)
    features = json.loads(read(root, FEATURES))
    cases = check_features(features, ids, prior, changed)
    if prior:
        old_ids = {row['id'] for row in prior}
        for row in features:
            if row['id'] not in old_ids:
                for case in row['tests'].values():
                    module = case.split('.')[0]
                    require(f'tests/{module}.py' in changed,
                            f"{row['id']}: supply new independent tests for {case}")
    for feature in features:
        for name in feature['paths']:
            read(root, name)
    return set(lock['required_tests']) | cases


class RecordingResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.append(test.id())


def test_ids(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_ids(item)
        else:
            yield item.id()


def check_results(discovered, required, passed):
    require(discovered, 'No tests discovered')
    require(len(discovered) == len(set(discovered)), 'Duplicate discovered test ID')
    missing = required.difference(discovered)
    require(not missing, f'Retained tests missing: {sorted(missing)}')
    require(Counter(discovered) == Counter(passed), 'Not all discovered tests ran and passed exactly once')


def run_tests(report=None):
    required = check_inputs()
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
    discovered = list(test_ids(suite))
    result = unittest.TextTestRunner(verbosity=2, resultclass=RecordingResult).run(suite)
    require(result.wasSuccessful() and not result.skipped and not result.expectedFailures,
            'Failed, skipped or expected-failure test in mandatory suite')
    check_results(discovered, required, result.passed)
    if report:
        report.write_text(json.dumps({'passed': sorted(result.passed),
                                      'features': json.loads(read(ROOT, FEATURES))}, indent=2) + '\n')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    require(not git('status', '--porcelain', '--untracked-files=normal'),
            'Exact-commit evidence requires a clean checkout')
    tests = check_inputs(base=args.base)
    data = {'commit': git('rev-parse', 'HEAD').decode().strip(), 'base': args.base,
            'lock_sha256': hashlib.sha256(read(ROOT, LOCK)).hexdigest(),
            'required_tests': sorted(tests), 'manufacturing': 'BLOCKED'}
    if args.report:
        args.report.write_text(json.dumps(data, indent=2) + '\n')
    print(f"PASS: retained inputs, {len(tests)} mandatory cases registered for {data['commit']}")
    print('BLOCKED: engineering baseline approval and manufacturing')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f'FAIL: {exc}')
