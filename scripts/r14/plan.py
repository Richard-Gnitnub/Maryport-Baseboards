"""R14 wiring design in assembly millimetres, independent of the saved candidate."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'sources/R13/Maryport_R13_Corrective_Review.FCStd'
SOURCE = ROOT / 'sources/R14'
MODEL = 'Maryport_R14_Wiring_Review.FCStd'
R13_SHA = '2f8ab3053abcf559c66b1fdd3eadde39554abf76a72d05a8747f3c66a1f14283'
STOCK = ROOT / 'sources/R12/nine-sheet-holding-tabs/files/Approved_Features/Feature_Source_Alignment.json'
Z = 1400.
INNER = 333.128058913  # midpoint of the two measured west straight joint axes
WEST = 287.5
EAST = 2640.
CHEEKS = {'C1': ('06D-03', '06D-04'), 'C2': ('05D-05', '06D-01'), 'C3': ('02D-10', '02D-11')}
WEST_PARTS = ('08D-02 06D-01 05D-05 01A-05 03D-07 04D-07 06D-10 07D-01 09B-03 '
              '01C-02 06D-11 06D-09 04B-03 05D-09 03D-06 06D-03 06D-04 03D-01').split()
# Stay on the original outer run past the collars, returning to the same X in every bay.
EAST_BAYS = {
    'C3B': (170, 825, '05D-10 04D-06 02C-09'),
    'S4': (1110, 1550, '02C-01 02C-02'),
    'S5': (1790, 2230, '02C-05 02C-06'),
    'C4': (2480, 2855, '03C-08 05B-03'),
}
LINKS = {
    'C1A': ((170, 2561.25), (480, 2561.25), '01D-04 02D-03'),
    'C1B': ((778.75, 3060), (778.75, 3170), '07A-01'),
    'S1': ((170, 1670), (INNER, 1670), '03D-04'),
    'C2A': ((170, 778.75), (480, 778.75), '03D-02 02A-04'),
    'C2B': ((1001.25, 170), (1001.25, 280), '07A-03'),
    'S3': ((1444.25, 170), (1444.25, 280), '03C-05'),
    'C3A': ((1875, 170), (1875, 280), '03C-02'),
    'C3B': ((2375, 170), (2375, 280), '05D-10'),
    'S4': ((2470, 1335), (2580, 1335), '04D-02'),
    'S5': ((2470, 2005), (2580, 2005), '04D-05'),
    'C4': ((2475.25, 2715), (2580, 2715), '09B-02'),
    'S6': ((1410, 3060), (1410, 3170), '01D-07'),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def stock():
    require(digest(STOCK) == '180f3ac8824d1c2768c89a0600e14fb6fb290ed3bc841c9567fa71bfced1b3a7',
            'Unrecognised stock alignment')
    return {p['part_id']: p for p in json.loads(STOCK.read_bytes())['parts']}


def routes():
    paths = {
        'C1 outer': [(170, 1670), (170, 3170), (1485, 3170)],
        'C1 inner': [(INNER, 1670), (INNER, 3060), (1485, 3060)],
        'C2 outer': [(170, 1670), (170, 170), (1542.5, 170)],
        'C2 inner': [(INNER, 1670), (INNER, 280), (1542.5, 280)],
        'C3 outer': [(1542.5, 170), (2580, 170), (2580, 2855)],
        'C3 inner': [(1542.5, 280), (2470, 280), (2470, 2610), (2480, 2810), (2480, 2855)],
        'West auxiliary': [(INNER, 280), (WEST, 280), (WEST, 3060), (INNER, 3060)],
    }
    for module, (a, b, _) in LINKS.items():
        paths[module + ' transverse'] = [a, b]
    for module, (start, end, _) in EAST_BAYS.items():
        paths[module + ' auxiliary'] = [(2580, start), (EAST, start), (EAST, end)]
        if module != "C4":  # terminate in the open bay before the door
            paths[module + " auxiliary"].append((2580, end))
    return paths


def schedule():
    """Intersect each reference line with the registered stock mid-plane."""
    panels = stock()
    rows = defaultdict(list)

    def add(part, name, index, value, diameter=30.):
        a, b, c, d = panels[part]['rigid_transform'][2]
        centre = [0., 0., Z]
        centre[index] = value
        centre[1-index] = (-6 - d - c*Z - (a, b)[index]*value) / (a, b)[1-index]
        rows[part].append(dict(part=part, path=name, centre=centre, normal=[a, b, c], diameter=diameter))

    for corner, pair in CHEEKS.items():
        for part in pair:
            if corner == 'C3':
                add(part, 'C3 outer', 1, 170, 30.4)
                add(part, 'C3 inner', 1, 280, 30.4)
            else:
                add(part, corner + ' outer', 0, 170)
                add(part, corner + ' inner', 0, 333.12807310928457 if corner == 'C1' else 333.1280447166087)
    for module, (a, b, parts) in LINKS.items():
        index = 0 if a[0] == b[0] else 1
        for part in parts.split():
            add(part, module + ' transverse', index, a[index])
    for part in WEST_PARTS:
        add(part, 'West auxiliary', 0, WEST)
    for module, (_, _, parts) in EAST_BAYS.items():
        for part in parts.split():
            add(part, module + ' auxiliary', 0, EAST)
    return dict(rows)


R14_SHA = '6a953c3b63b36b4e1e850ac7c26c87ab4fb4ff949af549c4e1674649a6979e19'
