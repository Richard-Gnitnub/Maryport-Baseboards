"""Independent expectations for the R13 frame inventory and R14 wiring proposal."""
from collections import Counter
import math

from .plan import require

# R13 end and grid identities on each run, plus the matching A/B panels.
MAIN = {
    'C1': '01C-02 01C-04 01C-05 01C-06 01C-07 02C-07 03D-01 03D-06 04B-03 05D-09 '
          '06D-03 06D-04 06D-09 06D-11 07D-05',
    'C2': '01A-05 01A-07 01C-03 01C-08 02A-03 03C-01 03D-07 04D-07 05D-05 06D-01 '
          '06D-10 07D-01 07D-06 07D-08 08D-02 09B-03',
    'C3': '01C-09 01C-10 02A-02 02C-01 02C-02 02C-03 02C-04 02C-05 02C-06 02C-08 '
          '02C-09 02C-10 02D-10 02D-11 03C-08 04D-06 05B-03 07D-07 07D-13 07D-15',
}
OUTER = {'C1': '07A-01 07D-12', 'C2': '01A-06 07A-03', 'C3': '01D-02 05D-10'}
CROSS = {'C1A': '01D-04 02D-03', 'C1B': '07A-01', 'C2A': '02A-04 03D-02', 'C2B': '07A-03',
         'C3A': '03C-02', 'C3B': '05D-10', 'C4': '09B-02', 'S1': '03D-04', 'S3': '03C-05',
         'S4': '04D-02', 'S5': '04D-05', 'S6': '01D-07'}
AUX = {'West': '06D-03 06D-09 04B-03 05D-09 03D-06 06D-04 03D-01 05D-05 06D-10 '
               '01A-05 03D-07 04D-07 06D-01 08D-02 06D-11 07D-01 09B-03 01C-02',
       'C3B': '05D-10 04D-06 02C-09', 'S4': '02C-01 02C-02',
       'S5': '02C-05 02C-06', 'C4': '03C-08 05B-03'}
# Mid-plane X values measured independently on R13. Compare with intersections
# calculated by the builder from the sheet transformations.
SKEW = {'02D-10': (2191.522335581, 2193.278924577), '02D-11': (2203.523865536, 2205.280454532)}
PAIRS = ('06D-03 06D-04', '05D-05 06D-01', '02D-10 02D-11', '06D-09 06D-11',
         '06D-10 07D-01', '01C-05 02C-07', '01C-08 07D-06', '01C-09 07D-07',
         '01C-10 07D-13', '07D-15 02C-03', '02C-04 02C-08')


def expected():
    runs = {k+' inner': v for k, v in MAIN.items()}
    runs.update({k+' outer': MAIN[k]+' '+v for k, v in OUTER.items()})
    runs.update({k+' transverse': v for k, v in CROSS.items()})
    runs.update({k+' auxiliary': v for k, v in AUX.items()})
    return {(k, part) for k, v in runs.items() for part in v.split()}


def changes():
    cheeks = set('06D-03 06D-04 05D-05 06D-01 02D-10 02D-11'.split())
    return {(name, part) for name, part in expected()
            if part in cheeks or name.endswith(('transverse', 'auxiliary'))}


def distance(point, path):
    distances = []
    for a, b in zip(path, path[1:]):
        dx, dy = b[0]-a[0], b[1]-a[1]
        t = ((point[0]-a[0])*dx + (point[1]-a[1])*dy)/(dx*dx+dy*dy)
        t = min(1., max(0., t))
        distances.append(math.hypot(point[0]-a[0]-t*dx, point[1]-a[1]-t*dy))
    return min(distances)


def connectivity(paths):
    require(set(paths) == {k for k, _ in expected()}, 'Route inventory')
    for side, y, x in [('outer', 3170, 2580), ('inner', 3060, 2480)]:
        a, b, c = [paths[k+' '+side] for k in MAIN]
        require(a[0] == b[0] and b[-1] == c[0] and tuple(a[-1]) == (1485, y)
                and tuple(c[-1]) == (x, 2855), 'Disconnected main run')
    require([tuple(p) for p in paths['C3 inner'][-3:]] == [(2470, 2610), (2480, 2810), (2480, 2855)],
            'Lost doorway offset')
    for key in CROSS:
        line = paths[key+' transverse']
        for side in ('inner', 'outer'):
            # The two extended links reach the next bay past the inner run.
            p = (333.128059, line[0][1]) if side == 'inner' and key in ('C1A', 'C2A') else None
            require(any(distance(pt, paths[m+' '+side]) < .001 and distance(pt, line) < .001
                        for pt in ([p] if p else line) for m in MAIN), 'Disconnected cross-passage '+key)
    for key in AUX:
        link = paths[key+' auxiliary']
        if key == 'West':
            require([tuple(p) for p in link[1:-1]] == [(287.5, 280), (287.5, 3060)]
                    and all(distance(p, paths[k+' inner']) < .001 for p, k in zip((link[0], link[-1]), ['C2', 'C1'])),
                    'Disconnected west run')
        else:
            require(distance(link[0], paths['C3 outer']) < .001 and
                    (tuple(link[-1]) == (2640, 2855) if key == 'C4' else
                     distance(link[-1], paths['C3 outer']) < .001), 'Disconnected east bypass')


def check_changes(rows, paths):
    require(Counter((r['path'], r['part']) for r in rows) == Counter(changes()), 'Changed port inventory')
    for r in rows:
        key, name = r['part'], r['path']
        x, y, z = r['centre']
        if key in SKEW:
            i = int(name == 'C3 inner')
            require(abs(r['diameter']-30.4) < 1e-6 and abs(x-SKEW[key][i]) < 1e-6 and
                    abs(y-(170, 280)[i]) < 1e-6 and
                    abs(abs(r['normal'][1])-.01596695515) < 1e-7, 'C3 normal bore mismatch')
        else:
            require(abs(r['diameter']-30) < 1e-6, 'Wrong passage diameter')
        if name.endswith('auxiliary'):
            require(abs(x-(287.5 if name.startswith('West') else 2640)) < 1e-6, 'Y web line mismatch')
        require(abs(z-1400) < 1e-6 and distance((x, y), paths[name]) < .001, 'Off route '+key)


def check_ports(rows):
    require(Counter((r['path'], r['part']) for r in rows) == Counter(expected()), 'Whole layout inventory')
    require(sum(r['role'] == 'Half-lapped grid' for r in rows) == 97, 'Web coverage')
    for pair in PAIRS:
        a, b = [[r for r in rows if r['part'] == p] for p in pair.split()]
        require(len(a) == len(b) and len(a) in (2, 3), 'Joint inventory')
        for r in a:
            mates = [v for v in b if v['path'] == r['path']]
            require(len(mates) == 1, 'Unmatched paired path')
            v = mates[0]
            # A skew pair admits the global gauge even though its panel-normal axes differ.
            i = int(abs(r['normal'][0]) > .9)
            require(abs(r['centre'][i]-v['centre'][i]) < .001 and
                    abs(r['centre'][2]-v['centre'][2]) < .001, 'Cheek or seam mismatch')


def sections(rows):
    """Geometry-only screens using the full-width R13 sections and the proposed Ø30 cut."""
    joint_panels = {part for pair in PAIRS for part in pair.split()}
    expected_webs = [(name, p) for name, p in changes() if p not in joint_panels]
    require(Counter((r['path'], r['part']) for r in rows) == Counter(expected_webs), 'Web section inventory')
    for r in rows:
        area, moment = {'01A-05': (946.51, 503762.), '03D-01': (1148.77, 895772.)}.get(
            r['part'], (1200., 1000000.))
        require(abs(r['original_area']-area) < .01 and abs(r['original_I']-moment) < 1 and
                abs(r['original_area']-r['area']-360) < .00001, 'Web section area')
        # Independently subtract the mid-section rectangle from the R13 area
        # and inertia. The two stepped blanks also move the composite centroid.
        z = r['original_centroid_z']
        centre = (r['original_area']*z - 360*1400)/(r['original_area']-360)
        expected_i = (r['original_I'] + r['original_area']*(z-centre)**2 -
                      12*30**3/12 - 360*(1400-centre)**2)
        require(abs(r['centroid_z']-centre) < .000001 and abs(r['I']-expected_i) < .001,
                'Web second moment')
