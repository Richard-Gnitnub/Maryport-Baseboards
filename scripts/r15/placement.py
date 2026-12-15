"""Independent acceptance of isolated trial measurements in assembly millimetres."""
import math

from r15 import acceptance
from r14.plan import require


def filename(row):
    return 'Trials/'+row['module']+'_'+row['a']+'_'+row['b']+'.FCStd'


def valid_distance(x):
    return type(x) in (float, int) and math.isfinite(x) and x >= 0


def check_record(row):
    require(set(row['webs']) == {row['a'], row['b']} and set(row['arms']) == set(acceptance.ARMS),
            'Missing web or fixing')
    require(set(row['obstacles']) == {'insertion', 'installed_screw', 'existing_access', 'routing'},
            'Missing obstruction check')
    require(all(valid_distance(row[k]) for k in ('cheek_mm', 'edge_mm')), 'Invalid boundary distance')
    lists = list(row['obstacles'].values())
    for arm, (u, v) in acceptance.ARMS.items():
        record = row['arms'][arm]
        require(math.dist(record['point'], (row['x']+44*u, row['y']+44*v, 1350)) < 1e-6,
                'Incorrect fixing station')
        require(isinstance(record['aligned'], bool) and isinstance(record['tongue'], bool),
                'Missing fit result')
        lists.extend([record['screw_hits'], record['driver_hits']])
    require(all(isinstance(group, list) and all(isinstance(name, str) and name for name in group)
                for group in lists), 'Invalid obstruction list')
    for data in row['webs'].values():
        require(all(valid_distance(data[k]) for k in ('central_loss', 'missing_land', 'bearing',
                                                       'removed', 'interference')), 'Invalid web measurements')
        require(isinstance(data['bores'], list) and (valid_distance(data['prior_min'])
                if data['bores'] else data['prior_min'] is None), 'Missing wiring comparison')
        for b in data['bores']:
            require(valid_distance(b['gap']) and len(b['centre']) == 3
                    and all(math.isfinite(x) for x in b['centre']), 'Invalid bore measurement')


def classify(row):
    check_record(row)
    reasons = []
    notes = []
    gaps = []
    for key in (row['a'], row['b']):
        web = row['webs'][key]
        checks = [('seat or pilot cut', abs(web['removed']-acceptance.web_volume()) < .001),
                  ('half-lap', web['central_loss'] < .00001),
                  ('reference land', web['missing_land'] < .0001),
                  ('seat contact', abs(web['bearing']-acceptance.seat_area()) < .01),
                  ('plate clash', web['interference'] < .00001)]
        reasons.extend(key+' · '+name for name, ok in checks if not ok)
        if web['bores']:
            closest = min(b['gap'] for b in web['bores'])
            gaps.append(closest)
            if closest < 14.36:
                reasons.append(key+' · new cut below 14.36 mm wiring gap')
            if closest < web['prior_min']-1e-6:
                # The owner allows reduced gaps in the candidate list only.
                # Installed R15 sites must retain their original web minimum.
                notes.append(key+' · reduced minimum wiring clearance')
    for arm in acceptance.ARMS:
        data = row['arms'][arm]
        for reason, failed in [('finger fit', not data['tongue']), ('fixing alignment', not data['aligned']),
                               ('driver obstruction', data['driver_hits']), ('screw collision', data['screw_hits'])]:
            if failed:
                reasons.append(arm+' · '+reason)
    for label in ('insertion', 'installed_screw', 'existing_access', 'routing'):
        if row['obstacles'][label]:
            reasons.append(label.replace('_', ' ')+' · '+', '.join(row['obstacles'][label]))
    for key in ('cheek_mm', 'edge_mm'):
        if row[key] <= .00001:
            reasons.append(key.split('_')[0]+' contact')
    require(not (row['installed'] and (reasons or notes)), 'Installed R15 joint failed '+str(reasons+notes))
    return dict(status='excluded' if reasons else ('installed' if row['installed'] else 'candidate'),
                reasons=reasons, notes=notes, reduced_gap=bool(notes), wiring_mm=min(gaps, default=None))
