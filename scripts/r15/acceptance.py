"""Independent R15 station card and analytic checks. No import of the CAD builder."""
import math

from r14.plan import require

# Cross-check against the R12 stock registration and the three reviewed internal crossings.
STATIONS = {
    'S1': (251.564037, 1558.333333, '03D-04', '09B-03'),
    'C2A': (222.5, 890, '03D-02', '03D-07'),
    'C3B': (2500, 500, '01D-02', '04D-06'),
}
ARMS = dict(E=(1, 0), N=(0, 1), W=(-1, 0), S=(0, -1))
R = 1.5875
PI = math.pi


def layout(sites, geometry):
    require(set(sites) == set(STATIONS), 'Gusset inventory')
    for site, (x, y, a, b) in STATIONS.items():
        p, q, first, second = sites[site]
        require((a, b) == (first, second) and math.hypot(x-p, y-q) < .000001, 'Wrong crossing '+site)
    require(geometry == (1350, 6, 80, (32, 56), .15, 3.175), 'Finger or recess dimensions')


def fixings(rows):
    remaining = {(s, a) for s in STATIONS for a in ARMS}
    for rec in rows:
        key = rec['site'], rec['arm']
        require(key in remaining, 'Unexpected or duplicate fixing')
        remaining.remove(key)
        x, y, first, second = STATIONS[key[0]]
        u, v = ARMS[key[1]]
        require(rec['part'] == (second if u else first) and
                math.dist((rec['x'], rec['y']), (x+44*u, y+44*v)) < 1e-6,
                'Fixing off axis')
        expected = dict(face=1350, seat=1356, tip=1370, clearance=3.5, head=6.2,
                        sink=1.35, pilot=2, point=118)
        require(all(abs(rec[k]-value) < 1e-7 for k, value in expected.items()), 'Fixing depth or diameter')
    require(not remaining, 'Missing fixing')


def plate_volume():
    # Cross and four tip slots include two half-circle overruns at each closed end.
    cross = 2*64.3*12.3 - 12.3**2 + 4*PI*R**2
    notch = 12.3*(80-55.85) - 6.15**2 + PI*R**2
    net = 12800 - cross - 4*notch
    sink = PI*1.35/3 * (3.1**2+3.1*1.75+1.75**2)
    return 6*net - 4*(sink+4.65*PI*1.75**2)


def web_volume():
    # Two 24 mm ledges plus four semi-circular reliefs. No cut at the lap.
    profile = 48*6 + 2*PI*R**2
    pilot = PI*(14 - 2/(3*math.tan(math.radians(59))))
    return 12*profile + 2*pilot


def seat_area():
    # Two 12 mm strips, excluding the T-bone reliefs and clearance bores.
    return 24*(24-4*R) - 2*PI*1.75**2


def clearance(offset):
    """Shortest distance in web elevation from a Ø30 wall to the new features."""
    # Distances to the floor, two circular root reliefs and the drill tip flank.
    lateral = abs(offset-44)
    rise = 1 / math.tan(math.radians(59))
    t = max(0., min(1., (lateral-30*rise)/(1+rise**2)))
    return min(math.hypot(44, max(32-offset, 0, offset-56)),
               math.hypot(44, offset-54.4125)-R,
               math.hypot(44, offset-33.5875)-R,
               math.hypot(lateral-t, 30+t*rise))-15


def joints(measurements):
    require(set(measurements) == set(STATIONS), 'Incomplete seats')
    for k, pair in measurements.items():
        require(set(pair) == set(STATIONS[k][2:]), 'Missing web seat')
        for part, data in pair.items():
            along_y = part == STATIONS[k][2]
            require(abs(data['contact']-seat_area()) < .01, 'Web seat contact')
            require(abs(data['removed']-web_volume()) < .001, 'Missing profile or pilot')
            require(data['overlap'] < .00001, 'Plate interference')
            # Preserve each web minimum and the inherited 8.432 mm C3 inner relief.
            # Separately enforce the 14.36 mm wiring floor against all newly removed material.
            require(len(data['clearances']) == (1 if along_y else 3), 'Missing web bore')
            gaps = data['clearances']
            require(min(g['final'] for g in gaps) >= min(g['original'] for g in gaps)-1e-6,
                    'Reduced web minimum')
            for gap in gaps:
                axis = 1 if along_y else 0
                target = clearance(abs(gap['centre'][axis]-STATIONS[k][axis]))
                require(abs(gap['new_cut']-target) < 1e-6 and
                        abs(gap['final']-min(gap['original'], target)) < 1e-6,
                        'Unexpected wiring clearance')
                require(gap['new_cut'] >= 14.36, 'Pilot or seat too close to wiring')
