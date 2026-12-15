"""Check original CAM package bytes and native file structure, not engineering."""
import hashlib
import io
import json
import stat
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'baselines/R12/holding_tabs_manifest.json'


def relative_path(value):
    path = PurePosixPath(value)
    if not value or path.is_absolute() or '..' in path.parts or '\\' in value or str(path) != value:
        raise ValueError(f'Unsafe package path: {value}')
    return path


def local_path(root, value):
    path = root
    for part in relative_path(value).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f'Symlink in package path: {value}')
    return path


def check_bytes(data, item, label):
    if len(data) != item['bytes'] or hashlib.sha256(data).hexdigest() != item['sha256']:
        raise ValueError(f'Package bytes changed: {label}')


def verify(root=ROOT):
    """Return the checked inventory; raise on any missing or changed source."""
    root = Path(root)
    manifest = json.loads(local_path(root, MANIFEST).read_text(encoding='utf-8'))
    archive = manifest['archive']
    if root.resolve() == ROOT:
        if (archive['sha256'] != '7a3505907e8a5c03b74cade0254a4a3137cdc0a19414d75e9ed341bb44cf68a4'
                or archive['path'] != 'sources/R12/nine-sheet-holding-tabs/Maryport_R12_Nine_Sheets_Holding_Tabs.zip'
                or manifest['extracted_root'] != 'sources/R12/nine-sheet-holding-tabs/files'):
            raise ValueError('Original R12 archive identity changed')
    archive_data = local_path(root, archive['path']).read_bytes()
    check_bytes(archive_data, archive, archive['path'])
    extracted = local_path(root, manifest['extracted_root'])
    expected = {}
    for item in manifest['files']:
        name = str(relative_path(item['path']))
        if name in expected:
            raise ValueError(f'Duplicate manifest path: {name}')
        expected[name] = item
    actual = set()
    for path in extracted.rglob('*'):
        if path.is_symlink():
            raise ValueError(f'Symlink in extracted package: {path.relative_to(extracted)}')
        if path.is_file():
            actual.add(path.relative_to(extracted).as_posix())
    if actual != set(expected):
        raise ValueError(f'Extracted inventory changed: missing={sorted(set(expected) - actual)}, extra={sorted(actual - set(expected))}')
    with ZipFile(io.BytesIO(archive_data)) as source:
        names = source.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise ValueError('Archive inventory differs from manifest')
        for name, item in expected.items():
            entry = source.getinfo(name)
            if entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError(f'Archive entry is not a regular source file: {name}')
            data = source.read(name)  # Reading every entry verifies ZIP CRCs.
            check_bytes(data, item, name)
            check_bytes(local_path(extracted, name).read_bytes(), item, name)
            if name.endswith('.FCStd'):
                with ZipFile(io.BytesIO(data)) as native:
                    if native.testzip() is not None or native.namelist().count('Document.xml') != 1:
                        raise ValueError(f'Invalid native document: {name}')
                    ET.fromstring(native.read('Document.xml'))
    inventory = {
        'files': len(expected),
        'freecad_documents': sum(name.endswith('.FCStd') for name in expected),
        'sheet_jobs': sum(name.startswith('Sheet_') and name.endswith('.FCStd') for name in expected),
        'trial_jobs': sum(name.startswith('Trials/') and name.endswith('.FCStd') for name in expected),
        'approved_breps': sum(name.startswith('Approved_Features/approved_breps/') and name.endswith('.brp') for name in expected),
    }
    if inventory != manifest['inventory']:
        raise ValueError('Package counts differ from manifest')
    return inventory


def main():
    try:
        inventory = verify()
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError, RuntimeError) as exc:
        print(f'BLOCKED/FAIL: CAM import integrity: {exc}')
        return 1
    print(f"PASS: original CAM archive and {inventory['files']} extracted files match SHA-256 manifest")
    print(f"PASS: {inventory['freecad_documents']} FreeCAD documents have valid ZIP CRCs and Document.xml")
    print('Import integrity only; CAD/CAM simulation NOT RUN and manufacturing release remains BLOCKED')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
