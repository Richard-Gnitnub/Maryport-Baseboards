"""Controls for disappearing requirements, tests and acceptance evidence."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import engineering_integrity as guard


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.lock = json.loads(guard.read(guard.ROOT, guard.LOCK))
        self.features = json.loads(guard.read(guard.ROOT, guard.FEATURES))
        self.ids = self.lock['requirement_ids']

    def test_intact_contract(self):
        self.assertEqual(guard.check_lock(guard.ROOT, self.lock), self.ids)
        self.assertEqual(len(self.ids), 10)
        cases = guard.check_features(self.features, self.ids)
        self.assertTrue(cases)
        guard.check_results(list(cases), cases, list(cases))

    def test_deleted_register(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / guard.REGISTER
            path.parent.mkdir()
            path.write_text('{"requirements": []}')
            with self.assertRaisesRegex(ValueError, 'Retained input changed'):
                guard.check_lock(root, self.lock)

    def test_coedited_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'baselines/R12/holding_tabs_manifest.json'
            path.parent.mkdir(parents=True)
            register = root / guard.REGISTER
            register.parent.mkdir()
            register.write_bytes(guard.read(guard.ROOT, guard.REGISTER))
            manifest = json.loads(guard.read(guard.ROOT, 'baselines/R12/holding_tabs_manifest.json'))
            manifest['archive']['sha256'] = '0' * 64
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Retained input changed: .*holding_tabs_manifest'):
                guard.check_lock(root, self.lock)

    def test_lost_or_skipped_tests(self):
        cases = ['inventory', 'drill']
        for found, passed in [([], []), (['inventory'], ['inventory']), (cases, ['drill']),
                              (cases, ['drill', 'drill']), (cases * 2, cases * 2)]:
            with self.subTest(found=found, passed=passed), self.assertRaises(ValueError):
                guard.check_results(found, set(cases), passed)

    def test_feature_requires_three_distinct_cases(self):
        for role in guard.ROLES:
            with self.subTest(role=role):
                candidate = copy.deepcopy(self.features)
                del candidate[0]['tests'][role]
                with self.assertRaisesRegex(ValueError, 'distinct'):
                    guard.check_features(candidate, self.ids)
        self.features[0]['tests']['corrupt'] = self.features[0]['tests']['present']
        with self.assertRaisesRegex(ValueError, 'distinct'):
            guard.check_features(self.features, self.ids)

    def test_unregistered_engineering_change(self):
        for name in ['sources/R13/model.zip', 'cad/NewPart.FCStd', 'scripts/build_drills.py',
                     'requirements/new_feature.json']:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'lacks new'):
                guard.check_features(self.features, self.ids, self.features, [name])

    def test_feature_removal_or_substitution(self):
        with self.assertRaisesRegex(ValueError, 'removed'):
            guard.check_features(self.features[:-1], self.ids, self.features)
        changed = copy.deepcopy(self.features)
        changed[0]['description'] = 'A different design'
        with self.assertRaisesRegex(ValueError, 'Retained feature changed'):
            guard.check_features(changed, self.ids, self.features)
