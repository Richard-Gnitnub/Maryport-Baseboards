"""Run the wiring candidate and bind its geometry, measurements and replacement jobs."""
import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from run_assembly_regression import verified_runtime, IMAGE_SHA256
from r14 import acceptance, plan, cam
from r14.plan import require, digest

CONSOLE = """import os, runpy, traceback
exec("try:\\n    runpy.run_path(os.environ['R14_SCRIPT'], run_name='__main__')\\n    ok = True\\nexcept Exception:\\n    traceback.print_exc()\\n    ok = False")
raise SystemExit(0 if ok else 1)
"""


def assembly(results, runtime):
    out = results / 'R14'
    out.mkdir()
    shutil.copyfile(plan.SOURCE / plan.MODEL, out / plan.MODEL)
    with tempfile.TemporaryDirectory(prefix='maryport-r14-') as temp:
        work = Path(temp)
        launcher = verified_runtime(runtime, work)
        env = dict(os.environ, HOME=temp, PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1',
                   QT_QPA_PLATFORM='offscreen', R14_OUT=str(out),
                   R14_SCRIPT=str(plan.ROOT / 'scripts/r14/native.py'))
        for key in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONOPTIMIZE', 'LD_LIBRARY_PATH'):
            env.pop(key, None)
        log = out / 'assembly.log'
        with log.open('xb') as stream:
            p = subprocess.run([launcher, 'freecadcmd', '-c'], cwd=work, env=env, input=CONSOLE.encode(),
                               stdout=stream, stderr=subprocess.STDOUT)
        require(not p.returncode and (out / 'assembly.json').is_file(),
                f'R14 FreeCAD failure {log.read_bytes()[-2000:]!r}')
    native_reports(out)


def native_reports(out):
    reports = {}

    def record(name):
        path = out / name
        require(path.is_file() and not path.is_symlink(), 'Missing R14 evidence '+name)
        reports[name] = digest(path)
        if name.endswith('.json'):
            return json.loads(path.read_bytes())

    record(plan.MODEL)
    record('wiring.csv')
    header = record('assembly.json')
    require(reports[plan.MODEL] == digest(plan.SOURCE/plan.MODEL) == plan.R14_SHA and
            header['candidate'] == plan.R14_SHA and header['source'] == digest(plan.BASE) == plan.R13_SHA and
            header['status'] == 'PASS' and header['manufacturing'] == 'BLOCKED' and
            (header['objects'], header['physical'], header['guides']) == (648, 338, 23) and
            header['runtime'] == ['1', '1', '4'] and header['occt'] == '7.8.1', 'Invalid R14 assembly')
    paths = header['routes']
    acceptance.connectivity(paths)
    require(paths == json.loads(json.dumps(plan.routes())), 'Changed R14 routing')
    ports = record('ports.json')
    acceptance.check_ports(ports)
    acceptance.check_changes([p for p in ports if p['changed']], paths)
    for p in ports:
        require(acceptance.distance(p['centre'], paths[p['path']]) < .001 and
                abs(p['centre'][2]-1400.) < .000001, 'R14 path disconnected')
    acceptance.sections(record('sections.json'))
    controls = record('faults.json')
    require(Counter((r['path'], r['part']) for r in controls) == Counter(acceptance.changes()) and
            all(r['missing'] > 100 and r['present'] < .00001 and r['shifted'] > 100 for r in controls),
            'R14 fault coverage')
    clearance = record('clearance.json')
    require(clearance['r13_obstructions'] ==
            {k: sorted(p for label, p in acceptance.changes() if k == label) for k in paths} and
            len(set(clearance['straight_east_conflicts'])) == 6, 'R14 reference cases')
    pairs = record('contacts.json')
    require(pairs['checked'] == 13293 and pairs['exact'] >= 380 and len(pairs['existing_mm3']) == 8 and
            all(abs(a-b) < .00001 and max(a, b) < .00068 for a, b in pairs['existing_mm3'].values()),
            'R14 interference change')
    for key in plan.schedule():
        record('breps/'+key+'.brep')
    return reports


def validate(results):
    out = results / 'R14'
    reports = native_reports(out)
    report = cam.validate(results/'R13', out/'breps', out/'cam')
    reports['cam/cam.json'] = digest(out/'cam/cam.json')
    for j in report['jobs']:
        reports['cam/'+j['path']] = j['sha256']
    # Tie every new and retained measured opening to an actual saved cut in sheet space.
    ports = json.loads((out/'ports.json').read_bytes())
    panels = plan.stock()
    gauges = [g for job in report['jobs'] for g in job['gauges']]
    for p in ports:
        matrix = panels[p['part']]['rigid_transform']
        xy = [sum(a*b for a, b in zip(t, p['centre']+[1])) for t in matrix[:2]]
        # The frozen R12 register stores the retained centres to exactly five decimals.
        # Match that representation, and check the actual sweep in full precision below.
        hits = [g for g in gauges if g['part'] == p['part'] and
                (math.dist(g['xy'], xy) < .000001 if p['changed'] else
                 g['xy'] == [round(x, 5) for x in xy]) and
                abs(g['diameter_mm']-p['diameter']) < .000001]
        require(len(hits) == 1, f"Missing R14 cut {p['part']} {p['path']}")
        cut = hits[0]
        error = math.dist(cut['xy'], xy) + acceptance.distance(p['centre'], plan.routes()[p['path']])
        cosine = max(abs(v) for v in p['normal'])
        # Inclined C3 face projects the gauge and adds the 12 mm through-stock drift.
        needed = 30/cosine + 12*math.tan(math.acos(cosine)) if p['part'] in acceptance.SKEW else 29.998
        require(cut['min_cut_mm'] - 2*error >= needed, 'Insufficient cut envelope '+p['part'])
        gauges.remove(cut)
    require(not gauges, 'Unmatched R14 cuts')
    return dict(reports=reports, manufacturing='BLOCKED', assembly_runtime_sha256=IMAGE_SHA256)


def jobs(results, workers):
    out = results/'R14'
    native_reports(out)
    cam.run(results/'R13', out/'breps', out/'cam', workers=workers)
    with (out/'verified.json').open('x') as stream:
        json.dump(validate(results), stream, indent=2, allow_nan=False)
        stream.write('\n')
    print('PASS: R14 assembly, 149 passages, 53 fault controls, 17 replacement sheets')
    print('BLOCKED: physical validation and manufacturing release')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--workers', type=int, choices=range(1, 9), default=min(5, os.cpu_count() or 1))
    parser.add_argument('--stage', choices=['assembly', 'jobs', 'all'], default='all')
    args = parser.parse_args()
    if args.stage in ('assembly', 'all'):
        assembly(args.results.resolve(), args.runtime.resolve())
    if args.stage in ('jobs', 'all'):
        jobs(args.results.resolve(), args.workers)
