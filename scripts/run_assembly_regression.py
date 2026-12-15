"""Verify and replay the R12 review assembly and its independent negative controls."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from verify_cam_import import check_bytes, local_path, relative_path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'sources/R12/assembly-review'
MANIFEST = 'baselines/R12/assembly_manifest.json'
MANIFEST_SHA256 = 'bf9a330969be36450a781ecf51cd72db4e3a39f326719dcf2ec6d3b14cedd82d'
ASSEMBLY = 'Maryport_R12_Closed_Perimeters_Review.FCStd'
ARCHIVE = 'Maryport_R12_Closed_Perimeters_Review_Pack.zip'
FIXTURES = 'Maryport_R12_Regression_Fixtures.zip'
IMAGE_SHA256 = 'f6dc6ba676e5ac96a565ebc8d657232f94c6158e85b4352141bd1a46f6b43434'
WHEEL_SHA256 = '136ab87b17e733e22f0961504d05e77e7be8c9b5a8184f685b4a91a84efe3c26'


def stage_inputs(root, work):
    """Validate retained bytes before staging only the files used by the checkers."""
    raw = local_path(root, MANIFEST).read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError('Unexpected assembly manifest digest')
    manifest = json.loads(raw)
    inputs = local_path(root, SOURCE)
    files = manifest['files']
    if {p.name for p in inputs.iterdir()} != set(files):
        raise ValueError('Assembly source inventory changed')
    for name, expected in files.items():
        data = local_path(inputs, name).read_bytes()
        check_bytes(data, expected, name)
        if name == ASSEMBLY:
            (work / name).write_bytes(data)
            continue
        members = manifest['review_members' if name == ARCHIVE else 'fixture_members']
        with ZipFile(io.BytesIO(data)) as archive:
            if name == FIXTURES and set(archive.namelist()) != set(members):
                raise ValueError('Unexpected fixture inventory')
            for member, item in members.items():
                if archive.namelist().count(member) != 1:
                    raise ValueError(f'Missing or duplicate assembly member: {member}')
                payload = archive.read(member)
                check_bytes(payload, item, member)
                if member == ASSEMBLY:
                    if item != files[ASSEMBLY]:
                        raise ValueError('Assembly differs from review pack')
                    continue
                # The historical results are expectations only. Do not stage them.
                if name == ARCHIVE and member.startswith('Verification/') and not member.endswith('_Manifest.json'):
                    continue
                path = work / relative_path(member)
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as stream:
                    stream.write(payload)
    return manifest


def verified_runtime(runtime, work):
    """Extract only the checksum-pinned AppImage and matching CPython wheel."""
    for name, digest in [('freecad.AppImage', IMAGE_SHA256), ('shapely.whl', WHEEL_SHA256)]:
        target = work / name
        shutil.copyfile(local_path(runtime, name), target)
        with target.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                raise ValueError(f'Assembly dependency digest mismatch: {name}')
    with ZipFile(work / 'shapely.whl') as wheel:
        wheel.extractall(work / 'wheel')
    app = work / 'freecad.AppImage'
    app.chmod(0o700)
    subprocess.run([app, '--appimage-extract'], cwd=work, check=True, stdout=subprocess.DEVNULL)
    return work / 'squashfs-root/AppRun'


def verify_reports(results, manifest):
    """Reject silent exits and require the full results, including negative diagnostics."""
    expected = {
        name: manifest['review_members']['Verification/' + name]['sha256']
        for name in ('Perimeter_Verification.json', 'Old_Open_Negative.json', 'Assembly_Regression.json')
    }
    expected['Negative_Controls.json'] = manifest['fixing_controls_sha256']
    for name, digest in expected.items():
        path = local_path(results, name)
        if not path.is_file():
            raise ValueError(f'Missing fresh assembly report: {name}')
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Assembly report differs from pinned evidence: {name}')
    return expected


def run(runtime, output):
    results = output / 'assembly'
    results.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='maryport-assembly-') as tmp:
        work = Path(tmp)
        manifest = stage_inputs(ROOT, work)
        launcher = verified_runtime(runtime, work)
        fresh = work / 'results'
        fresh.mkdir()
        env = dict(os.environ, HOME=tmp, PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1',
                   MARYPORT_ASSEMBLY_RESULTS=str(fresh),
                   MARYPORT_ASSEMBLY_SCRIPT=str(ROOT / 'scripts/assembly_native.py'))
        env.pop('PYTHONPATH', None)
        # FreeCAD runs an interactive console. Propagate exceptions explicitly and
        # independently validate all reports even when its process returns zero.
        console = """import os, runpy, traceback
exec("try:\\n    runpy.run_path(os.environ['MARYPORT_ASSEMBLY_SCRIPT'], run_name='__main__')\\n    passed = True\\nexcept Exception:\\n    traceback.print_exc()\\n    passed = False")
raise SystemExit(0 if passed else 1)
"""
        try:
            subprocess.run([launcher, 'freecadcmd', '-c'], cwd=work, env=env,
                           input=console, text=True, check=True)
            reports = verify_reports(fresh, manifest)
        finally:
            for path in fresh.glob('*.json'):
                shutil.copyfile(path, results / path.name)
    summary = {
        'manifest_sha256': MANIFEST_SHA256,
        'assembly_sha256': manifest['files'][ASSEMBLY]['sha256'],
        'appimage_sha256': IMAGE_SHA256, 'shapely_wheel_sha256': WHEEL_SHA256,
        'report_sha256': reports, 'manufacturing_release': 'BLOCKED',
    }
    (results / 'Verified.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print('PASS: 12 modules, 24 former layers, 11 P02 pairs, 1,276 fixing cuts, '
          '496 clash pairs, lift-out and track datums')
    print('PASS: old assembly reproduced 88 failures, intact coupon passed, four defects rejected')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    parser.add_argument('--runtime', type=Path, required=True)
    args = parser.parse_args()
    run(args.runtime, args.results)
