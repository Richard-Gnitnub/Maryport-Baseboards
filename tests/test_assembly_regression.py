"""Exercise the R12 source and evidence gates without requiring FreeCAD."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from run_assembly_regression import ARCHIVE, ASSEMBLY, MANIFEST, ROOT, SOURCE, stage_inputs, verify_reports


class AssemblyRegressionTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.temp = Path(scratch.name)
        self.root = self.temp / 'project'
        self.work = self.temp / 'staging'
        self.work.mkdir()
        self.inputs = self.root / SOURCE
        self.manifest = self.root / MANIFEST
        self.manifest.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / MANIFEST, self.manifest)
        shutil.copytree(ROOT / SOURCE, self.inputs)

    def test_verified_assembly_inputs(self):
        manifest = stage_inputs(self.root, self.work)
        self.assertEqual((self.work / ASSEMBLY).read_bytes(), (self.inputs / ASSEMBLY).read_bytes())
        self.assertEqual(manifest['manufacturing_release'], 'BLOCKED')
        actual = {path.relative_to(self.work).as_posix() for path in self.work.rglob('*') if path.is_file()}
        self.assertEqual(actual, set(manifest['fixture_members']) | {
            ASSEMBLY, 'Source/verify_perimeters.py',
            'Verification/Maryport_R12_Closed_Perimeters_Fixing_Manifest.json',
        })

    def test_missing_assembly_rejected(self):
        (self.inputs / ASSEMBLY).unlink()
        with self.assertRaisesRegex(ValueError, 'Assembly source inventory changed'):
            stage_inputs(self.root, self.work)

    def test_corrupt_assembly_rejected(self):
        with (self.inputs / ASSEMBLY).open('r+b') as stream:
            stream.write(b'XX')
        with self.assertRaisesRegex(ValueError, 'Package bytes changed'):
            stage_inputs(self.root, self.work)

    def test_replaced_manifest_rejected(self):
        damaged = (self.inputs / ASSEMBLY).read_bytes()[::-1]
        (self.inputs / ASSEMBLY).write_bytes(damaged)
        manifest = json.loads(self.manifest.read_bytes())
        manifest['files'][ASSEMBLY]['sha256'] = hashlib.sha256(damaged).hexdigest()
        self.manifest.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Unexpected assembly manifest digest'):
            stage_inputs(self.root, self.work)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_missing_report_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Missing fresh assembly report'):
            verify_reports(self.work, json.loads(self.manifest.read_bytes()))

    def test_corrupt_report_rejected(self):
        # Keep the expected number of findings but change which fault was detected.
        with ZipFile(self.inputs / ARCHIVE) as archive:
            good = archive.read('Verification/Perimeter_Verification.json')
            old = json.loads(archive.read('Verification/Old_Open_Negative.json'))
        old['failures'][0] = 'Different failure'
        (self.work / 'Perimeter_Verification.json').write_bytes(good)
        (self.work / 'Old_Open_Negative.json').write_text(json.dumps(old, indent=2) + '\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'differs from pinned evidence: Old_Open_Negative'):
            verify_reports(self.work, json.loads(self.manifest.read_bytes()))
