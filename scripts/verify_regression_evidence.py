"""Bind independent regression reports to the tested revision before CI succeeds."""
import argparse
import hashlib
import json
import platform
from pathlib import Path

from engineering_integrity import LOCK, ROOT, check_inputs, git, require
from run_assembly_regression import MANIFEST, verify_reports
from verify_collar_evidence import validate_stock
from verify_collar_cam import verify as collar_verify


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(results):
    files = {}

    def report(name):
        path = results / name
        require(path.is_file() and not path.is_symlink(), f'Missing report: {name}')
        files[name] = digest(path)
        return json.loads(path.read_bytes())

    integrity = report('integrity.json')
    commit = git('rev-parse', 'HEAD').decode().strip()
    require(integrity['commit'] == commit and integrity['lock_sha256'] == digest(ROOT / LOCK),
            'Commit or input lock changed during replay')
    require(not git('status', '--porcelain'), 'Working tree changed during replay')
    tests = report('unit.json')
    required = check_inputs(base=integrity['base'])
    require(required <= set(tests['passed']) and len(set(tests['passed'])) == len(tests['passed']),
            'Required test evidence incomplete')
    native = report('Native_Voxel_Results.json')
    stock = report('Stock_Removal_Results.json')
    bore = report('Approved_Bore_Results.json')
    profiles = report('R12_Profile_Controls.json')
    require(native['complete'] and native['freecad_version'] == '1.0.0'
            and native['verified_full_solid_count'] == 255 and native['failed'] == 0
            and stock['passed'] and stock['verified_opening_count'] == 24
            and bore['passed'] and bore['verified_bore_count'] == bore['source_bore_count'] == 708
            and profiles['status'] == 'PASS', 'Incomplete R12 replay')
    manifest = json.loads((ROOT / 'baselines/R12/holding_tabs_manifest.json').read_bytes())
    hashes = {x['path']: x['sha256'] for x in manifest['files'] if x['path'].endswith('.FCStd')}
    require(len(hashes) == 35 and hashes == {name: row['sha256'] for name, row in native['files'].items()
                                             if row['result'] == 'pass'}, 'Native job identities changed')
    for result in (stock, bore, profiles):
        require(len(result['jobs']) == 35 and {j['path']: j['sha256'] for j in result['jobs']} == hashes,
                'Mismatched CAM inputs across reports')
    coverage = report('Collar_Pilot_Coverage.json')
    require(coverage == json.loads(json.dumps(collar_verify())), 'Stale collar coverage')
    validate_stock(coverage, report('Collar_Pilot_Stock.json'))
    assembly = report('assembly/Verified.json')
    require(digest(ROOT / MANIFEST) == assembly['manifest_sha256'], 'Assembly input changed')
    for name, expected in verify_reports(results / 'assembly', json.loads((ROOT / MANIFEST).read_bytes())).items():
        require(assembly['report_sha256'][name] == expected, 'Assembly report identity changed')
        files['assembly/' + name] = expected
    from run_r13 import validate, CANDIDATE_SHA256
    corrective = report('R13/verified.json')
    require(corrective['assembly_sha256'] == CANDIDATE_SHA256 and
            corrective['reports'] == validate(results / 'R13'), 'R13 evidence changed during replay')
    files.update({'R13/' + k: v for k, v in corrective['reports'].items()})
    from run_r14 import validate as verify_wiring
    wiring = report('R14/verified.json')
    require(wiring == verify_wiring(results), 'R14 assembly or CAM evidence changed during replay')
    files.update({'R14/' + k: v for k, v in wiring['reports'].items()})
    from run_r15 import validate as verify_gussets
    gussets = report('R15/verified.json')
    require(gussets == verify_gussets(results), 'R15 assembly or CAM evidence changed during replay')
    files.update({'R15/' + k: v for k, v in gussets['reports'].items()})
    from run_diamond_coverage import validate as verify_placements
    placements = verify_placements(results/'Diamonds', commit)
    files.update({'Diamonds/'+k: v for k, v in placements.items()})
    from run_s1 import validate as verify_s1
    from s1.sockets import audit
    files.update({'S1/'+k: v for k, v in verify_s1(results/'S1', commit).items()})
    historical = report('S1/Historical06B.json')
    require(historical == audit(results/'R13/profiles/Sheet_06/Maryport_R13_06B_Tabs.FCStd'),
            'S1 historical socket evidence changed')
    from run_s1_cam import validate as verify_sheet
    files.update({'Sheet06B/'+k: v for k, v in verify_sheet(results/'Sheet06B', commit).items()})
    from run_s1_finishing import validate as verify_finishing
    finishing = verify_finishing(results/'S1Finishing', results/'R14', commit)
    files.update({'S1Finishing/'+k: v for k, v in finishing.items()})
    from run_flush import validate as verify_flush
    files.update(verify_flush(results, results/'R14', commit))
    from run_curves import validate as verify_curves
    files.update(verify_curves(results, commit))
    from run_web07 import validate as verify_web07
    files.update({'Web07/' + k: v for k, v in verify_web07(results / 'Web07', commit).items()})
    from run_parallel_web import validate as verify_parallel
    files.update({'ParallelWeb/' + k: v for k, v in verify_parallel(results / 'ParallelWeb', commit).items()})
    from run_square_collar import validate as verify_square
    files.update({'SquareCollar/' + k: v for k, v in verify_square(results / 'SquareCollar', commit).items()})
    import ctypes
    geos = ctypes.CDLL('libgeos_c.so')
    geos.GEOSversion.restype = ctypes.c_char_p
    version = geos.GEOSversion().decode()
    require(version.startswith('3.14.'), f'Unqualified GEOS {version}')
    return {'commit': commit, 'base': integrity['base'], 'reports_sha256': files,
            'python': platform.python_version(), 'geos': version, 'unit_tests': len(tests['passed']),
            'cam_freecad': '1.0.0', 'assembly_freecad': '1.1.4',
            'digital_regression': 'PASS', 'manufacturing_release': 'BLOCKED'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    args = parser.parse_args()
    data = verify(args.results)
    with (args.results / 'verification.json').open('x') as output:
        json.dump(data, output, indent=2)
        output.write('\n')
    print(f"PASS: {len(data['reports_sha256'])} reports bound to {data['commit']}")
    print("BLOCKED: manufacturing release")
