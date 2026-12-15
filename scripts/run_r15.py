"""Rebuild and independently verify the R15 assembly and its supplemental setups."""
import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from r13.profile import CONSOLE
from r15 import acceptance, design, plate, web
from r14.plan import digest, require
from run_assembly_regression import verified_runtime, IMAGE_SHA256


def read(path):
    require(path.is_file() and not path.is_symlink(), 'Missing report '+str(path))
    return json.loads(path.read_bytes())


def native(results, runtime):
    out = results/'R15'
    out.mkdir()
    require(digest(design.CANDIDATE) == design.R15_SHA, 'Wrong R15 candidate')
    shutil.copyfile(design.CANDIDATE, out/design.MODEL)
    with tempfile.TemporaryDirectory(prefix='maryport-r15-') as temp:
        launcher = verified_runtime(runtime, Path(temp))
        env = dict(os.environ, HOME=temp, PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1',
                   QT_QPA_PLATFORM='offscreen', R15_OUT=str(out),
                   NATIVE=str(design.ROOT/'scripts/r15/native.py'))
        for key in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONOPTIMIZE', 'LD_LIBRARY_PATH'):
            env.pop(key, None)
        log = out/'assembly.log'
        with log.open('xb') as stream:
            p = subprocess.run([launcher, 'freecadcmd', '-c'], cwd=temp, env=env, input=CONSOLE.encode(),
                               stdout=stream, stderr=subprocess.STDOUT)
        require(not p.returncode and (out/'assembly.json').is_file(),
                f'R15 FreeCAD failure {log.read_bytes()[-2500:]!r}')
    native_evidence(out)


def native_evidence(out):
    data = read(out/'assembly.json')
    require(data['status'] == 'PASS' and data['manufacturing'] == 'BLOCKED' and
            data['source'] == design.R14_SHA == digest(design.BASE) and
            data['candidate'] == design.R15_SHA == digest(design.CANDIDATE) == digest(out/design.MODEL) and
            data['runtime'] == ['1', '1', '4'] and data['occt'] == '7.8.1', 'Wrong R15 assembly evidence')
    inventory = dict(physical=341, objects=652, guides=23, ports=149, routes=23, pairs=3033, drivers=386)
    require(all(data[k] == v for k, v in inventory.items()), 'Incomplete R15 inventory')
    acceptance.joints(data['joints'])
    acceptance.fixings(data['fixings'])
    require(data['fixings'] == list(design.positions()), 'R15 registration mismatch')
    with (out/'Fixings.csv').open(newline='') as stream:
        require(list(csv.DictReader(stream)) == [{k: str(v) for k, v in row.items()} for row in data['fixings']],
                'R15 drawing schedule differs')
    require(data['controls'] == {s+'-'+a: ['missing seat and pilot', 'shifted sink', 'shifted slot']
                                  for s in acceptance.STATIONS for a in acceptance.ARMS}, 'Missing R15 controls')
    for group in ('cheeks', 'edges'):
        values = data['boundary'][group]
        require(set(values) == set(acceptance.STATIONS) and min(values.values()) > 0, 'Boundary clearance')
    breps = {k+'.brep' for k in acceptance.STATIONS}
    for part in design.webs():
        breps.update((part+'.brep', part+'-R14.brep'))
    require({p.name for p in (out/'breps').iterdir()} == breps, 'R15 solid inventory')
    names = ['assembly.json', 'Fixings.csv', design.MODEL] + ['breps/'+n for n in sorted(breps)]
    require(all((out/n).is_file() and not (out/n).is_symlink() and (out/n).stat().st_size for n in names),
            'Empty or linked R15 evidence')
    return {name: digest(out/name) for name in names}


def match(fixings, positions, jobs):
    """Join plate operations and pilot setups to assembly axes independently by arm."""
    acceptance.fixings(fixings)
    slots = {(rec['site'], rec['arm']): rec['assembly'] for rec in positions}
    require(len(slots) == len(positions) == 12, 'Missing plate registration')
    pilots = {}
    for name, job in jobs.items():
        setup = job['setup']
        if setup['stage'] != 'Edge':
            continue
        part = setup['part']
        require(name == part+'-Edge.FCStd', 'Wrong edge job')
        for row in setup['pilots']:
            key = setup['site'], row['arm']
            require(key not in pilots, 'Duplicate pilot')
            pilots[key] = (part, row['x_mm'], row['y_mm'], row['entry_z_mm'], row['tip_z_mm'])
    for item in fixings:
        key = item['site'], item['arm']
        require(slots.get(key) == [item['x'], item['y'], item['face']] and
                pilots.get(key) == (item['part'], item['x'], item['y'], item['seat'], item['tip']),
                'Unmatched plate and pilot '+str(key))
    require(len(pilots) == 12, 'Extra pilot')


def sequence(results):
    """Keep the complete R14 sheet chain. Every new setup uses an isolated new work offset."""
    out = results/'R15'
    inherited = read(results/'R14/cam/cam.json')
    jobs = read(out/'web/web.json')['jobs']
    cuts = read(out/'plate/plate.json')
    match(read(out/'assembly.json')['fixings'], cuts['register'], jobs)
    sheets = {item['blank']: item for item in inherited['sequence']}
    require(len(sheets) == len(inherited['sequence']) == 32, 'Missing original R14 stages')
    steps = {}
    for part in sorted(design.webs()):
        sheet = sheets[part[:3]]
        originals = [j for j in inherited['jobs'] if j['path'] == sheet['sheet'] and part in j['parts']]
        require(len(originals) == 1 and sheet['stages'][-1] == 'profile_T1' and 'relief_T1' in sheet['stages']
                and digest(results/'R14/cam'/sheet['sheet']) == originals[0]['sha256'], 'Missing R14 web '+part)
        steps[part] = dict(sheet=sheet, sheet_sha256=originals[0]['sha256'],
                           setup=['separate_and_finish_tabs', 'register_face_T1', part+'-Face.FCStd',
                                  'park_stop_refixture_and_reset_T2', part+'-Edge.FCStd', 'park_stop_unload'])
    return dict(web=steps, plate=cuts['sequence'], plate_job=cuts['path'],
                predecessor=digest(results/'R14/cam/cam.json'), manufacturing='BLOCKED')


def validate(results):
    out = results/'R15'
    files = native_evidence(out)
    for name, module in [('web', web), ('plate', plate)]:
        hashes = module.validate(out/'breps', out/name)
        require(sum(k.endswith('.FCStd') for k in hashes) == (12 if name == 'web' else 1),
                'Missing R15 native CAM jobs')
        files.update({name+'/'+path: value for path, value in hashes.items()})
    require(read(out/'sequence.json') == sequence(results), 'R15 setup or handoff mismatch')
    files['sequence.json'] = digest(out/'sequence.json')
    return dict(reports=files, assembly_runtime_sha256=IMAGE_SHA256, manufacturing='BLOCKED')


def jobs(results):
    out = results/'R15'
    native_evidence(out)
    plate.run(out/'breps', out/'plate')
    web.run(out/'breps', out/'web')
    print('PASS: R15 web and plate CAM replay', flush=True)


def finish(results):
    for name, fn in [('sequence', sequence), ('verified', validate)]:
        with (results/'R15'/(name+'.json')).open('x') as stream:
            json.dump(fn(results), stream, indent=2, allow_nan=False)
            stream.write('\n')
    print('PASS: R15 three flush gussets, six webs, 12 fixing pairs, 13 native jobs')
    print('BLOCKED: production setup, physical qualification and manufacturing')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--stage', choices=['build', 'finish', 'all'], default='all')
    args = parser.parse_args()
    if args.stage != 'finish':
        native(args.results.resolve(), args.runtime.resolve())
        jobs(args.results.resolve())
    if args.stage != 'build':
        finish(args.results.resolve())
