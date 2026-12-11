"""Integrity checks must reject lost, modified or redirected original sources."""
import hashlib
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from verify_cam_import import MANIFEST, verify


class CamImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.extracted = self.root / 'sources/files'
        self.extracted.mkdir(parents=True)
        self.archive = self.root / 'sources/original.zip'
        self.manifest = self.root / MANIFEST
        self.manifest.parent.mkdir(parents=True)
        self.make_package()

    def make_package(self, xml=b'<Document SchemaVersion="4"/>'):
        native = io.BytesIO()
        with ZipFile(native, 'w') as archive:
            archive.writestr('Document.xml', xml)
        payloads = {'Sheet_01/job.FCStd': native.getvalue(), 'README.md': b'Original source'}
        items = []
        with ZipFile(self.archive, 'w') as archive:
            for name, data in payloads.items():
                archive.writestr(name, data)
                target = self.extracted / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                items.append({'path': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        data = self.archive.read_bytes()
        self.manifest.write_text(json.dumps({
            'archive': {'path': 'sources/original.zip', 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()},
            'extracted_root': 'sources/files', 'files': items,
            'inventory': {'files': 2, 'freecad_documents': 1, 'sheet_jobs': 1, 'trial_jobs': 0, 'approved_breps': 0},
        }), encoding='utf-8')

    def test_original_package(self):
        self.assertEqual(verify(self.root)['freecad_documents'], 1)

    def test_archive_changed(self):
        self.archive.write_bytes(b'X' * self.archive.stat().st_size)
        with self.assertRaisesRegex(ValueError, 'Package bytes changed'):
            verify(self.root)

    def test_extracted_source_changed(self):
        (self.extracted / 'README.md').write_bytes(b'X' * len(b'Original source'))
        with self.assertRaisesRegex(ValueError, 'Package bytes changed'):
            verify(self.root)

    def test_dropped_native_source(self):
        (self.extracted / 'Sheet_01/job.FCStd').unlink()
        with self.assertRaisesRegex(ValueError, 'Extracted inventory changed'):
            verify(self.root)

    def test_extra_source(self):
        (self.extracted / 'untracked.FCStd').write_bytes(b'unapproved')
        with self.assertRaisesRegex(ValueError, 'Extracted inventory changed'):
            verify(self.root)

    def test_symlink_source(self):
        path = self.extracted / 'README.md'
        outside = self.root / 'outside.md'
        outside.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, 'Symlink'):
            verify(self.root)

    def test_parent_symlink(self):
        moved = self.root / 'moved-sources'
        (self.root / 'sources').rename(moved)
        (self.root / 'sources').symlink_to(moved, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'Symlink'):
            verify(self.root)

    def test_invalid_native_xml_even_with_matching_hash(self):
        self.make_package(xml=b'<Document>')
        with self.assertRaises(ET.ParseError):
            verify(self.root)

    def test_unsafe_manifest_path(self):
        manifest = json.loads(self.manifest.read_text(encoding='utf-8'))
        manifest['extracted_root'] = '../outside'
        self.manifest.write_text(json.dumps(manifest), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Unsafe package path'):
            verify(self.root)
