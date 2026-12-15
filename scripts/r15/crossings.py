"""MP-GEO-002. Enumerate full internal laps before screening any plate placement."""
from hashlib import sha256
import json
import math
import re

from r14.plan import require, stock
from r15 import acceptance, design

MODULES = ('C1A', 'C1B', 'C2A', 'C2B', 'C3A', 'C3B', 'C4', 'S1', 'S3', 'S4', 'S5', 'S6')
END_WEBS = {'01D-07': 'S6', '05B-04': 'C3A'}
# tests/test_r13_web.py records the original 180 roots from 45 solid intersections.
ROOTS_SHA = 'e8ecb29e5a0963b33a920d10d95a6b2cc078505482f670924ef574fc0f8ff615'
EPS = 1e-6  # R15 station registration limit in mm


def _covers(part, x, y, axis):
    """Both edges of the mating web must project into this registered sheet part."""
    bounds = part['xy_bounds_mm']
    for edge in (-6., 6.):
        point = [x, y, 1400., 1.]
        point[1-axis] += edge
        for i, row in enumerate(part['rigid_transform'][:2]):
            value = sum(a*b for a, b in zip(row, point))
            if not bounds[i]-EPS <= value <= bounds[i+2]+EPS:
                return False
    return True


def _check_roots(rows):
    # Reconstruct the historical key for both ends of each relieved half-slot.
    roots = sorted((p, q, side, round(r['x'], 4), round(r['y'], 4), 1400.)
                   for r in rows for p, q in ((r['a'], r['b']), (r['b'], r['a'])) for side in (0, 1))
    require(len(rows) == 45 and sha256(json.dumps(roots).encode()).hexdigest() == ROOTS_SHA,
            'Crossing inventory differs from the R13 half-lap register')


def inventory():
    """Recover full-precision centres from the pinned R12 stock transforms."""
    axes = ({}, {})
    modules = {}
    for key, part in stock().items():
        if part['role'] != 'Half-lapped grid':
            continue
        match = re.fullmatch(r'(?:Frame|Module)_([A-Z0-9]+)Web[0-9]+(?:_1)?', part['cad_object'])
        require(match and match[1] in MODULES, 'Unknown grid module '+key)
        modules[key] = match[1]
        axis = part['stock_normal'].index(1.)
        require(axis in (0, 1) and part['cad_label'].startswith('XY'[axis]+' grid web')
                and part['z_bounds_mm'] == [-12, 0], 'Invalid grid axis or thickness '+key)
        # Sheet Z is zero on the positive face of the web. The assembly
        # midplane maps to sheet Z -6. The register planes have six decimals.
        centre = -part['rigid_transform'][2][3]-6.
        require(math.dist(part['register_planes_mm'], (centre-6, centre+6)) < EPS,
                'Wrong web midplane '+key)
        axes[axis][key] = part, centre
    require(len(modules) == 48 and set(modules.values()) == set(MODULES), 'Incomplete grid inventory')
    require(set(acceptance.STATIONS) == set(design.SITES) and len(design.SITES) == 3,
            'Incomplete installed plate register')
    rows = []
    installed = set()
    for a, (first, x) in axes[0].items():
        for b, (second, y) in axes[1].items():
            if not (_covers(first, x, y, 0) and _covers(second, x, y, 1)):
                continue
            module = modules[a]
            require(module == modules[b], 'Cross-module web pair')
            fitted = module in acceptance.STATIONS and (a, b) == acceptance.STATIONS[module][2:]
            if fitted:
                px, py, u, v = design.SITES[module]
                require((a, b) == (u, v) and math.dist((x, y), (px, py)) < EPS
                        and math.dist((px, py), acceptance.STATIONS[module][:2]) < EPS,
                        'Wrong installed plate '+module)
                x0, y0 = px, py
                installed.add(module)
            else:
                x0, y0 = x, y
            rows.append(dict(id=a+'/'+b, module=module, x=x0, y=y0, a=a, b=b, installed=fitted))
    require(installed == set(acceptance.STATIONS), 'Incomplete installed plate register')
    used = {r[k] for r in rows for k in ('a', 'b')}
    require({k: v for k, v in modules.items() if k not in used} == END_WEBS, 'End web inventory')
    _check_roots(rows)
    return sorted(rows, key=lambda r: (r['module'], r['x'], r['y'], r['id']))


def validate(rows):
    """Allow measured fields on each row, but require each registered site once."""
    pending = {row['id']: row for row in inventory()}
    for row in rows:
        require(isinstance(row, dict) and isinstance(row.get('id'), str), 'Missing crossing ID')
        key = row['id']
        require(key in pending, 'Duplicate or unknown crossing '+key)
        ref = pending.pop(key)
        require(all(row.get(k) == ref[k] for k in ('a', 'b', 'module'))
                and row.get('installed') is ref['installed'], 'Wrong crossing identity '+key)
        require(all(type(row.get(k)) in (int, float) for k in ('x', 'y'))
                and math.hypot(row['x']-ref['x'], row['y']-ref['y']) < EPS, 'Moved crossing '+key)
    require(not pending, 'Missing crossing '+', '.join(sorted(pending)))
