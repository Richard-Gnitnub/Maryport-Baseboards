"""Shared local development checks; not a CAD or CAM verification engine."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import engineering_integrity
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'baselines' / 'R12'
ORIGINS = {
    'https://github.com/Richard-Gnitnub/Maryport-Baseboards.git',
    'https://github.com/Richard-Gnitnub/Maryport-Baseboards',
    'git@github.com:Richard-Gnitnub/Maryport-Baseboards.git',
}


def import_references(archive, base=BASE):
    """Verify every original before writing; never replace existing files."""
    manifest = json.loads((base / 'reference_manifest.json').read_text(encoding='utf-8'))
    target = base / 'references'
    payloads = {}
    with ZipFile(archive) as source:
        names = source.namelist()
        for item in manifest['reference_files']:
            name = item['name']
            if Path(name).name != name or names.count(name) != 1:
                raise ValueError(f'Missing, unsafe or duplicate archive entry: {name}')
            if source.getinfo(name).file_size != item['bytes']:
                raise ValueError(f'Incorrect reference size: {name}')
            data = source.read(name)
            if hashlib.sha256(data).hexdigest() != item['sha256']:
                raise ValueError(f'Incorrect reference hash: {name}')
            path = target / name
            if path.is_symlink() or (path.exists() and path.read_bytes() != data):
                raise ValueError(f'Will not replace existing reference: {name}')
            payloads[path] = data
    if target.is_symlink():
        raise ValueError('Reference directory must not be a symlink')
    target.mkdir(parents=True, exist_ok=True)
    for path, data in payloads.items():
        if not path.exists():
            with path.open('xb') as stream:
                stream.write(data)
    print(f'PASS: {len(payloads)} reference files verified and present')


def reference_check():
    return subprocess.call([sys.executable, str(ROOT / 'scripts/verify_reference_import.py')], cwd=ROOT)


def doctor():
    failures = []
    if sys.version_info[:2] not in {(3, 12), (3, 13)}:
        failures.append('Use Python 3.12 (preferred) or 3.13')
    if sys.prefix == sys.base_prefix:
        failures.append('Activate the project virtual environment')
    if Path(sys.prefix).resolve() != (ROOT / '.venv').resolve():
        failures.append('Use the repository .venv interpreter')
    try:
        top = subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], cwd=ROOT, text=True).strip()
        remote = subprocess.check_output(['git', 'config', '--get', 'remote.origin.url'], cwd=ROOT, text=True).strip()
        if Path(top).resolve() != ROOT or remote not in ORIGINS:
            failures.append('Repository root or origin does not match Maryport-Baseboards')
    except (OSError, subprocess.CalledProcessError):
        failures.append('Git or origin unavailable')
    print(f'Python: {sys.version.split()[0]} | interpreter: {sys.executable}')
    print(f'FreeCAD executable detected: {bool(shutil.which("FreeCAD") or shutil.which("freecad") or shutil.which("FreeCADCmd") or shutil.which("freecadcmd"))}; adapter verification outstanding')
    print('Engineering Regression Framework: BLOCKED (no approved implementation pinned)')
    for failure in failures:
        print(f'BLOCKED: {failure}')
    print('PASS: local environment bootstrap only' if not failures else 'BLOCKED: local environment bootstrap')
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['doctor', 'test', 'references', 'cam', 'collar', 'import', 'release'])
    parser.add_argument('--report', type=Path)
    parser.add_argument('archive', nargs='?', type=Path)
    args = parser.parse_args()
    if args.command in {'import', 'references', 'cam', 'release'}:
        try:
            engineering_integrity.check_inputs()
        except (OSError, ValueError, KeyError) as exc:
            print(f'FAIL: {exc}', file=sys.stderr)
            return 1
    if args.command == 'import':
        if args.archive is None:
            parser.error('import requires the recovered reference ZIP path')
        try:
            import_references(args.archive)
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            print(f'FAIL: {exc}', file=sys.stderr)
            return 1
        return reference_check()
    if args.command == 'doctor':
        return doctor()
    if args.command == 'test':
        try:
            return engineering_integrity.run_tests(args.report)
        except (OSError, ValueError, KeyError) as exc:
            print(f'FAIL: {exc}', file=sys.stderr)
            return 1
    if args.command == 'references':
        return reference_check()
    if args.command == 'cam':
        # The R12 job import remains a historical requirement of its own.
        result = subprocess.call([sys.executable, str(ROOT / 'scripts/verify_cam_import.py')], cwd=ROOT)
        if result:
            return result
        from carry import register
        from eight_sheet.plan import verify
        try:
            schedule = verify()
            register.review_only(register.active())
            if args.report:
                with args.report.open('x', encoding='utf-8') as output:
                    json.dump(schedule, output, indent=2)
                    output.write('\n')
        except (KeyError, OSError, ValueError) as exc:
            print(f'FAIL: eight-sheet nesting: {exc}', file=sys.stderr)
            return 1
        print(f"PASS: historical {schedule['sheets']} sheets, {schedule['blanks']} blanks, "
              f"{schedule['parts']} CAM parts, {schedule['manual']} manual risers")
        print('PASS: 29 crossing and panel identities, station 16 removed and 20 retained')
        print('BLOCKED: 610 x 1220 mm primary stock, toolpaths and manufacturing')
        return 0
    if args.command == 'collar':
        return subprocess.call([sys.executable, str(ROOT / 'scripts/verify_collar_cam.py')], cwd=ROOT)
    reference_check()
    print('BLOCKED: unratified engineering baseline, unapproved framework and open manufacturing evidence')
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
