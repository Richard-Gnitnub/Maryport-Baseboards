"""Reproduce the complete R15 crossing screen outside the checkout."""
import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import tempfile

from engineering_integrity import git
from r13.profile import CONSOLE
from r14.plan import require, digest
from r15 import acceptance, crossings, design, placement
from run_assembly_regression import verified_runtime, IMAGE_SHA256

# The independently replayed R14/ports.json at c73e2ab supplies all 96 bores
# on the 46 crossing webs. The 97th belongs to an end web with no full lap.
PORTS = '4ff9b528e4bcea2c85a7dab3bc693c5cf14b09384c9a3af7231b5ddb988a1608'
FIELDS = ('id', 'module', 'a', 'b', 'x', 'y', 'installed', 'status', 'edge_mm', 'cheek_mm',
          'wiring_mm', 'a_prior_min_mm', 'a_cut_gap_mm', 'b_prior_min_mm', 'b_cut_gap_mm',
          'reduced_gap', 'notes', 'reasons', 'trial')
STATES = ('installed', 'candidate', 'excluded')


def summary(rows):
    results = {}
    for key in (*crossings.MODULES, 'total'):
        group = [r for r in rows if key == 'total' or r['module'] == key]
        counts = {s: sum(r['status'] == s for r in group) for s in STATES}
        counts['reduced_candidates'] = sum(r['status'] == 'candidate' and r['reduced_gap'] for r in group)
        results[key] = counts
    return results


def schedule(rows):
    out = StringIO(newline='')
    writer = csv.DictWriter(out, fieldnames=FIELDS, extrasaction='ignore')
    writer.writeheader()
    for row in rows:
        line = dict(row, notes=' | '.join(row['notes']), reasons=' | '.join(row['reasons']))
        for k in ('a', 'b'):
            web = row['webs'][row[k]]
            line[k+'_prior_min_mm'] = web['prior_min']
            line[k+'_cut_gap_mm'] = min((b['gap'] for b in web['bores']), default=None)
        writer.writerow(line)
    return out.getvalue().encode()


def evidence(rows, commit):
    return dict(commit=commit, source=design.R15_SHA, prior=design.R14_SHA,
                modules=list(crossings.MODULES), end_webs=crossings.END_WEBS,
                counts=summary(rows), rows=rows, runtime_sha256=IMAGE_SHA256,
                freecad='1.1.4', occt='7.8.1', physical='NOT RUN', manufacturing='BLOCKED',
                mode='One crossing per trial. All existing R15 joints retained.')


def check_witnesses(rows):
    """Independent R14/R15 sentinels for over-rejection and unsafe admission."""
    sites = {r['id']: r for r in rows}
    # Reflected S1 bay about the Y1670 cable axis. Same three R14 bore axes
    # on the second member, the same continuous X-grid web and no joint panel.
    twin = sites['03D-04/01C-02']
    require(twin['status'] == 'candidate'
            and abs(twin['y']+acceptance.STATIONS['S1'][1]-3340) < 1e-6,
            'Lost free S1 crossing')
    # S4 has a 60 mm centre spacing between its outer pair of Ø30 bores.
    # The proposed pilot reduces the 30 mm minimum but remains above 14.36.
    reduced = sites['04D-02/02C-01']
    require(reduced['status'] == 'candidate' and reduced['reduced_gap']
            and 14.36 <= reduced['wiring_mm'] < 30., 'Lost reduced-gap S4 candidate')
    # The C2A Y grid Web006 row meets the A/B joint at Y667.5. Its underside
    # cannot receive this diamond without touching a protected cheek.
    edge = sites['03D-02/01A-05']
    require(edge['status'] == 'excluded' and edge['cheek_mm'] <= .00001
            and 'Module_C2AMatingCheek' in edge['obstacles']['insertion'],
            'Missed C2A mating cheek')


def validate_rows(rows):
    crossings.validate(rows)
    ports = {}
    for row in rows:
        verdict = placement.classify(row)
        require(all(row.get(k) == v for k, v in verdict.items()), 'Stale verdict '+row['id'])
        for k in ('a', 'b'):
            key = row[k]
            web = row['webs'][key]
            coords = []
            for bore in web['bores']:
                centre = bore['centre']
                coords.append(tuple(round(float(x), 4) for x in centre))
                if abs(web['removed']-acceptance.web_volume()) < .001:
                    offset = centre[1]-row['y'] if k == 'a' else centre[0]-row['x']
                    require(abs(acceptance.clearance(abs(offset))-bore['gap']) < 1e-6,
                            'Wiring clearance differs from the independent section '+row['id'])
            coords.sort()
            require(ports.setdefault(key, coords) == coords, 'Inconsistent bore register '+key)
        if row['status'] == 'excluded':
            require(not {'trial', 'sha256', 'rejected'}.intersection(row), 'Excluded trial published')
        else:
            require(row['trial'] == placement.filename(row), 'Incorrect trial path')
            require(row['rejected'] == ['uncut web', 'shifted slot', 'shifted fixing'],
                    'Missing trial damage controls')
    keys = sorted((key, *xyz) for key in ports for xyz in ports[key])
    require(len(keys) == 96 and sha256(json.dumps(keys).encode()).hexdigest() == PORTS,
            'Missing or moved crossing-web bore')
    require(summary(rows)['total']['installed'] == 3, 'Lost existing R15 joint')
    check_witnesses(rows)


def file_hash(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size, 'Missing '+path.name)
    return digest(path)


def validate(folder, commit):
    report = json.loads((folder/'Coverage.json').read_bytes())
    rows = report['rows']
    require(report == evidence(rows, commit) and file_hash(design.CANDIDATE) == design.R15_SHA
            and file_hash(design.BASE) == design.R14_SHA, 'Stale coverage evidence')
    validate_rows(rows)
    require((folder/'Coverage.csv').read_bytes() == schedule(rows), 'Stale coverage CSV')
    require(not (folder/'Trials').is_symlink() and
            {p.name for p in (folder/'Trials').iterdir()} ==
            {Path(row['trial']).name for row in rows if 'trial' in row}, 'Wrong trial inventory')
    reports = {name: file_hash(folder/name) for name in ('Coverage.json', 'Coverage.csv')}
    for row in rows:
        if 'trial' in row:
            value = file_hash(folder/row['trial'])
            require(row['sha256'] == value, 'Changed trial '+row['id'])
            reports[row['trial']] = value
    return reports


def run(folder, runtime):
    commit = git('rev-parse', 'HEAD').decode().strip()
    require(not git('status', '--porcelain'), 'Use a clean committed checkout')
    require(not folder.is_relative_to(design.ROOT), 'Use a separate output directory')
    folder.mkdir()
    with tempfile.TemporaryDirectory(prefix='maryport-diamonds-') as temp:
        launcher = verified_runtime(runtime, Path(temp))
        env = dict(os.environ, HOME=temp, PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1',
                   QT_QPA_PLATFORM='offscreen', R15_OUT=str(folder),
                   NATIVE=str(design.ROOT/'scripts/r15/placement_native.py'))
        for k in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONOPTIMIZE', 'LD_LIBRARY_PATH'):
            env.pop(k, None)
        log = folder/'replay.log'
        with log.open('xb') as stream:
            worker = subprocess.run([launcher, 'freecadcmd', '-c'], cwd=temp, env=env, input=CONSOLE.encode(),
                                    stdout=stream, stderr=subprocess.STDOUT)
        raw = folder/'measurements.json'
        require(worker.returncode == 0 and raw.is_file(), f'FreeCAD failed {log.read_bytes()[-1800:]!r}')
        rows = json.loads(raw.read_bytes())
        validate_rows(rows)
        raw.unlink()
    require(git('rev-parse', 'HEAD').decode().strip() == commit and not git('status', '--porcelain'),
            'Checkout changed during trial')
    with (folder/'Coverage.json').open('x') as f:
        json.dump(evidence(rows, commit), f, indent=2, allow_nan=False)
        f.write('\n')
    (folder/'Coverage.csv').write_bytes(schedule(rows))
    validate(folder, commit)
    print('PASS: 45 isolated R15 diamond screens', summary(rows)['total'])
    print('BLOCKED: manufacturing release')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--runtime', type=Path, required=True)
    args = parser.parse_args()
    run(args.output.resolve(), args.runtime.resolve())
