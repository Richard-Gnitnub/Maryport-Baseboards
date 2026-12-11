"""Isolated tests for import integrity; never edit real reference files."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from project_checks import import_references


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.data = b'original reference'
        self.name = 'fixture.csv'
        self.archive = self.base / 'reference.zip'
        item = {'name': self.name, 'bytes': len(self.data), 'sha256': hashlib.sha256(self.data).hexdigest()}
        (self.base / 'reference_manifest.json').write_text(json.dumps({'reference_files': [item]}), encoding='utf-8')

    def make_archive(self, name, data):
        with ZipFile(self.archive, 'w') as archive:
            archive.writestr(name, data)

    def test_import_and_repeat(self):
        self.make_archive(self.name, self.data)
        import_references(self.archive, self.base)
        import_references(self.archive, self.base)
        self.assertEqual((self.base / 'references' / self.name).read_bytes(), self.data)

    def test_missing_reference(self):
        self.make_archive('other.csv', self.data)
        with self.assertRaises(ValueError):
            import_references(self.archive, self.base)
        self.assertFalse((self.base / 'references').exists())

    def test_same_length_corruption(self):
        self.make_archive(self.name, b'X' * len(self.data))
        with self.assertRaises(ValueError):
            import_references(self.archive, self.base)
        self.assertFalse((self.base / 'references').exists())

    def test_no_overwrite(self):
        self.make_archive(self.name, self.data)
        target = self.base / 'references' / self.name
        target.parent.mkdir()
        target.write_bytes(b'local changes')
        with self.assertRaises(ValueError):
            import_references(self.archive, self.base)
        self.assertEqual(target.read_bytes(), b'local changes')
