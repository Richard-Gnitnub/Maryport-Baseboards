"""Review register only. Carry all 1,276 existing cuts into the R13 comparison."""
from collections import Counter
import json
from pathlib import Path

from verify_collar_cam import verify
from . import web, finishing


def schedule():
    source = web.SOURCE / 'Approved_Features/FixingScheduleCoverage.json'
    cuts = json.loads(finishing._source(source, finishing.FIXINGS))['fixing_cuts']
    pilots = verify()
    collar = {j['blank_id']: j for j in pilots['jobs']}
    covered = {(p['joint_id'], p['part_id']) for j in collar.values() for p in j['pilots']}
    for row in cuts:
        tag = (row['joint_id'], row['part_id'])
        row['evidence'] = ('collar' if tag in covered else 'first_face'
                           if row['status'] == 'Covered by first-face through-bore plan' else 'BLOCKED')
    reliefs = {row['blank'] for row in web.plan().values()}
    blanks = []
    for fixture in json.loads((web.SOURCE / 'FixturePlan.json').read_bytes())['jobs']:
        if not fixture['path'].startswith('Sheet_'):
            continue
        key = fixture['blank_id']
        stages = ['fixture_T1', 'pause_secure_stock']
        if key in collar:
            stages += ['pause_change_to_T2', 'collar', 'pause_change_to_T1']
        if key in reliefs:
            stages += ['relief_T1', 'pause_after_park']
        stages.append('profile_T1')
        blanks.append(dict(blank=key, sheet=fixture['path'].replace('R12_', 'R13_'), stages=stages,
                           park=fixture['fixture_stage']['park_xyz_mm'],
                           collar_job=collar[key]['path'] if key in collar else None))
    return dict(manufacturing='BLOCKED', blanks=blanks, fixings=cuts)


def validate(actual):
    if actual != schedule() or actual['manufacturing'] != 'BLOCKED':
        raise ValueError('Changed schedule, fixing status or manual handoff')
    counts = Counter(r['evidence'] for r in actual['fixings'])
    keys = {(r['joint_id'], r['purpose']) for r in actual['fixings']}
    if counts != {'first_face': 350, 'collar': 42, 'BLOCKED': 884} or len(keys) != 1276:
        raise ValueError('Missing fixing or unsupported manufacturing credit')
    sequence = json.loads((Path(__file__).resolve().parents[2] /
                           'baselines/R12/collar_pilot_sequence.json').read_bytes())
    locked = {b['blank_id']: b for b in sequence['blanks']}
    blanks = actual['blanks']
    if len({r['blank'] for r in blanks}) != 32 or sum('relief_T1' in r['stages'] for r in blanks) != 16:
        raise ValueError('Incomplete sheet or relief schedule')
    if {r['blank'] for r in blanks if 'collar' in r['stages']} != set(locked):
        raise ValueError('Collar inventory changed')
    for row in blanks:
        stages = row['stages']
        if row['blank'] in locked:
            old = locked[row['blank']]
            if (stages[2:5] != ['pause_change_to_T2', 'collar', 'pause_change_to_T1']
                    or old['park_xyz_mm'] != row['park']
                    or old['collar_fcstd'] != Path(row['collar_job']).name):
                raise ValueError('Manual tool change or park missing')
        if stages[:2] != ['fixture_T1', 'pause_secure_stock'] or stages[-1] != 'profile_T1':
            raise ValueError('Workholding or profiling out of sequence')
