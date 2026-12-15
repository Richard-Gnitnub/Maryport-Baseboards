"""R15 local joint dimensions. All coordinates are in assembly mm."""

from r14.plan import ROOT, SOURCE, MODEL as R14_MODEL, R14_SHA, digest, require, stock

BASE = SOURCE / R14_MODEL
MODEL = 'Maryport_R15_Internal_Gussets.FCStd'
CANDIDATE = ROOT / 'sources/R15' / MODEL
R15_SHA = "289f12fb8aa29f99838d9b6e1262b6f18038cfe2de8656fe41391ca5185330e0"
# First member runs parallel to Y, second to X. Coordinates refer to the original midplanes.
SITES = {
    'S1': (251.5640365546422, 1558.3333333333333, '03D-04', '09B-03'),
    'C2A': (222.5, 890., '03D-02', '03D-07'),
    'C3B': (2500., 500., '01D-02', '04D-06'),
}
DIRECTIONS = {'E': (1, 0), 'N': (0, 1), 'W': (-1, 0), 'S': (0, -1)}
Z = 1350.
THICK = 6.
HALF_SPAN = 80.
SEAT = (32., 56.)
SLOT_ALLOWANCE = .15
CUTTER = 3.175
STATION = 44.
THROUGH = 3.5
HEAD = 6.2
PILOT = 2.
PILOT_DEPTH = 14.
POINT = 118.


def webs():
    parts = stock()
    return {key: parts[key]['cad_object'] for _, _, a, b in SITES.values() for key in (a, b)}


def positions():
    for site, (x, y, a, b) in SITES.items():
        for arm, (u, v) in DIRECTIONS.items():
            yield dict(site=site, arm=arm, part=b if u else a,
                       x=x+u*STATION, y=y+v*STATION, face=Z, seat=Z+THICK,
                       tip=Z+THICK+PILOT_DEPTH, clearance=THROUGH, head=HEAD,
                       sink=(HEAD-THROUGH)/2, pilot=PILOT, point=POINT)
