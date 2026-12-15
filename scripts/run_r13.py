"""Replay the corrective candidate under separate locked FreeCAD runtimes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from engineering_integrity import ROOT, require
from run_assembly_regression import stage_inputs, verified_runtime, IMAGE_SHA256, WHEEL_SHA256

CANDIDATE = 'Maryport_R13_Corrective_Review.FCStd'
CANDIDATE_SHA256 = '2f8ab3053abcf559c66b1fdd3eadde39554abf76a72d05a8747f3c66a1f14283'
CODE = ROOT / 'scripts/r13'
CONSOLE = """import os, runpy, sys, traceback
sys.dont_write_bytecode = True
exec("try:\\n    runpy.run_path(os.environ['R13_SCRIPT'], run_name='__main__')\\n    ok = True\\nexcept Exception:\\n    traceback.print_exc()\\n    ok = False")
raise SystemExit(0 if ok else 1)
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(out):
    """Reconcile the identities and inventories across native and CAM reports."""
    expected = {}

    def read(name):
        path = out / name
        require(path.is_file() and not path.is_symlink(), f'Missing R13 evidence {name}')
        expected[name] = digest(path)
        return json.loads(path.read_bytes())

    require(digest(out / CANDIDATE) == digest(ROOT / 'sources/R13' / CANDIDATE) == CANDIDATE_SHA256,
            'Unexpected R13 assembly')
    build, detail = read('rebuild.json'), read('corrections.json')
    whole, perimeter = read('assembly.json'), read('perimeter.json')
    require(build['objects'] == len(build['identity']) == 624 and build['physical'] == 338 and
            whole['saved_native_sha256'] == CANDIDATE_SHA256 and whole['passed'] and not whole['failures']
            and whole['checks']['solid_clashes']['part_solids_checked'] == 338 and perimeter['passed']
            and perimeter['layers_checked'] == 24 and perimeter['modules_checked'] == 12, 'Incomplete R13 assembly')
    require(detail['status'] == detail['mounts']['status'] == detail['mount_controls']['status'] == 'PASS'
            and len(detail['mounts']['mounts']) == 8 and len(detail['mount_controls']['rejected']) == 4
            and detail['webs']['crossings'] == 45 and detail['webs']['samples'] == 360
            and detail['webs']['reliefs'] == 180 and len(detail['rejected']) == 5
            and len(detail['obstructed_if_assembled']) == 36 and len(detail['r12_pilot_residuals_mm3']) == 6
            and len(detail['r12_unsupported_feet']) == 7, 'Incomplete native controls')
    from r13.interfaces import accept_wire, accept_pilots, accept_feet, accept_access
    measured = read('interfaces.json')
    accept_wire(measured['wiring_mm3'])
    accept_pilots(measured['entries_mm3'].values())
    accept_feet(measured['contacts']['feet'])
    accept_access(measured['access']['before_joining'])
    finishing = detail['finishing']
    holds = read('finishing/finishing_holds.json')
    from r13 import finishing as controls, sequence
    controls.check_schedule(holds)
    require(len(holds['steps']) == 7 and len(holds['pilots']) == 6
            and finishing['candidate_panels_checked'] == 8
            and expected['finishing/finishing_holds.json'] == finishing['schedule_sha256'],
            'Missing stock or local datum controls')
    template = 'finishing/' + finishing['template']
    expected[template] = digest(out / template)

    require(expected[template] == finishing['opening']['sha256'] and
            holds['dimensions'] == finishing['opening'], 'Finishing wire differs from the measured contour')
    order = read('sequence.json')
    sequence.validate(order)
    profile = read('profiles/profile.json')
    stock = read('profiles/profile-stock.json')
    remains = read('profiles/profile-holds.json')
    require(profile['stock_sha256'] == expected['profiles/profile-stock.json']
            and profile['holds_sha256'] == expected['profiles/profile-holds.json']
            and profile['wheel_sha256'] == WHEEL_SHA256 and profile['witnesses'] == 50
            and remains['saved_material_points'] == 50 and len(remains['exterior_residuals']) == 6,
            'Incomplete historical profile controls')
    require(len(profile['breps']) == 97 and profile['breps'] == {
        str(p.relative_to(out / 'breps')): digest(p) for p in (out / 'breps').rglob('*.brep')},
        'Missing or different R13 part solids')
    jobs = {j['path']: j['sha256'] for j in profile['jobs']}
    require(len(profile['jobs']) == len(stock['jobs']) == len(jobs) == 32
            and all(j['passed'] for j in stock['jobs'])
            and jobs == {j['path']: j['sha256'] for j in stock['jobs']}
            and remains['sha256'].items() <= jobs.items()
            and len({p['part'] for j in profile['jobs'] for p in j['profiles']}) == 255,
            'Profile and stock identities disagree')
    for path, sha in jobs.items():
        require(digest(out / 'profiles' / path) == sha, f'Sheet changed after replay {path}')
    webs = read('webs.json')
    require(set(jobs) == {b['sheet'] for b in order['blanks']}, 'Missing scheduled sheets')
    require({b['blank']: b['park'] for b in order['blanks'] if 'relief_T1' in b['stages']} ==
            {j['blank']: j['park_xyz_mm'] for j in webs['jobs']}, 'Incorrect web park or handoff')
    fit = webs['fit']
    require(sum(len(job['material']) for job in webs['jobs']) == 46
            and len(webs['jobs']) == 16 and webs['shifted_plunge_rejected']
            and sum(len(job['cycles']) for job in webs['jobs']) == 180 and
            (fit['crossings'], fit['samples'], fit['failed_crossings'], fit['interference_samples'],
             fit['uncut_roots']) == (45, 360, 0, 0, 0), 'Incomplete web stock evidence')
    for job in webs['jobs']:
        require(digest(out / 'webs' / job['path']) == job['sha256'], 'Relief job changed after replay')
    for item in (profile, stock, remains, webs, detail, finishing):
        require(item['status'] == 'PASS' and item['manufacturing'] == 'BLOCKED', 'Unexpected R13 disposition')
    return expected


def run(results, runtime, workers):
    out = results.resolve() / 'R13'
    out.mkdir(parents=True)
    shutil.copyfile(ROOT / 'sources/R13' / CANDIDATE, out / CANDIDATE)
    require(digest(out / CANDIDATE) == CANDIDATE_SHA256, 'R13 native source changed')
    with tempfile.TemporaryDirectory(prefix='maryport-r13-') as directory:
        work = Path(directory)
        stage_inputs(ROOT, work)
        launcher = verified_runtime(runtime, work)
        # Each FreeCAD process has a separate preferences and recovery directory.
        def native(stage):
            home = work / stage
            home.mkdir()
            cam = stage == 'webs'
            env = dict(os.environ, HOME=str(home), PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1',
                       QT_QPA_PLATFORM='offscreen', R13_RESULTS=str(out), R13_STAGE=stage,
                       R13_SCRIPT=str(CODE / ('replay_webs.py' if cam else 'assembly.py')))
            for key in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONOPTIMIZE', 'LD_LIBRARY_PATH'):
                env.pop(key, None)
            command = [env['FREECAD_CMD'], '-c'] if cam else [launcher, 'freecadcmd', '-c']
            log = out / (stage + '.log')
            with log.open('xb') as stream:
                process = subprocess.run(command, env=env, cwd=work, input=CONSOLE.encode(),
                                         stdout=stream, stderr=subprocess.STDOUT)
            if process.returncode:
                raise RuntimeError(f'{stage} failed: {log.read_bytes()[-1600:]!r}')

        native('build')
        require((out / 'rebuild.json').is_file(), 'Missing fresh R13 construction evidence')
        with ThreadPoolExecutor(2) as pool:
            complete = pool.submit(native, 'whole')
            controls = pool.submit(native, 'inspect')
            subprocess.run([sys.executable, '-B', CODE / 'profile.py', '--breps', out / 'breps',
                            '--wheel', work / 'shapely.whl', '--output', out / 'profiles',
                            '--workers', str(workers)], check=True)
            native('webs')
            complete.result()
            controls.result()
    from r13.sequence import schedule
    (out / 'sequence.json').write_text(json.dumps(schedule(), indent=2, allow_nan=False) + '\n')
    summary = dict(assembly_sha256=CANDIDATE_SHA256, assembly_runtime_sha256=IMAGE_SHA256,
                   shapely_sha256=WHEEL_SHA256, reports=validate(out), manufacturing='BLOCKED')
    (out / 'verified.json').write_text(json.dumps(summary, indent=2) + '\n')
    print('PASS: rebuilt R13, assembly, submitted and damaged interfaces, 32 sheets and 16 relief jobs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--workers', type=int, choices=range(1, 9), default=min(5, os.cpu_count() or 1))
    args = parser.parse_args()
    run(args.results, args.runtime, args.workers)
