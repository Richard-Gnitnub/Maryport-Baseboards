"""Place a trial joint on copies of native solids, never on the retained master."""
import json
import os
from pathlib import Path
import sys

import FreeCAD as App
import Part

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from r14.geometry import openings
from r14.plan import require, digest, routes, stock
from r15 import acceptance, crossings, design as d, geometry, native
from r15.placement import classify, filename

V, UP, EPS = App.Vector, App.Vector(0, 0, 1), native.EPS
OUT = Path(os.environ['R15_OUT'])
EDGES = {'Seam panel', 'Wall panel', 'Perimeter former', 'Fascia skin',
         'Door header', 'Door return', 'Corner closure'}


def index(items):
    return [(key, s.BoundBox, s) for key, s in items.items()]


def hits(probe, items):
    box = probe.BoundBox
    return sorted(k for k, b, s in items if box.intersect(b) and native.volume(probe, s) > EPS)


def access():
    drivers, screws = native.register()
    for site, (x, y, _, _) in acceptance.STATIONS.items():
        for arm, (u, v) in acceptance.ARMS.items():
            p = V(x+44*u, y+44*v, 1350)
            drivers[site+'-'+arm] = Part.makeCylinder(4, 45, p, -UP)
            screws[site+'-'+arm] = Part.makeCylinder(1.75, 20, p)
    return drivers, screws


def cable_probes():
    gauges = {}
    for label, points in routes().items():
        path = [V(x, y, 1400) for x, y in points]
        for i, (a, b) in enumerate(zip(path, path[1:])):
            gauges[label+' run '+str(i)] = Part.makeCylinder(14.999, (b-a).Length, a, b-a)
        for i, p in enumerate(path[1:-1]):
            gauges[label+' bend '+str(i)] = Part.makeSphere(14.999, p)
    return index(gauges)


def measure_web(start, revised, plate, centre, along_y, minimum):
    """Use the actual removed solid, including reliefs and the conical pilot ends."""
    require(len(revised.Solids) == 1 and revised.isValid(), 'Invalid revised web')
    require(abs(revised.cut(start, 1e-6).Volume) < EPS, 'Web gained material')
    old = list(openings(start))
    ports = list(openings(revised))
    require(len(old) == len(ports), 'Changed wiring inventory')
    removed = start.cut(revised, 1e-6)
    guards = []
    for p, n, r, length, wall in old:
        require(abs(r-15) < 1e-6 and abs(length-12) < 1e-6 and abs(p.z-1400) < 1e-6
                and sum((q-p).Length < 1e-6 and n.cross(axis).Length < 1e-6
                        and abs(r-rad) < 1e-6 and abs(length-h) < 1e-6
                        for q, axis, rad, h, _ in ports) == 1, 'Wiring bore changed')
        guards.append(dict(centre=list(p), gap=wall.distToShape(removed)[0]))
    middle = Part.makeBox(64, 64, 102, centre-V(32, 32, 1))
    missing = 0.
    for offset in (-72, 60):
        shift = V(-6, offset, 0) if along_y else V(offset, -6, 0)
        land = Part.makeBox(12, 12, 8, centre+shift)
        missing += abs(land.cut(revised).Volume)
    return dict(bores=guards, prior_min=minimum, removed=start.Volume-revised.Volume,
                central_loss=native.volume(removed, middle), missing_land=missing,
                bearing=native.bearing(revised, plate), interference=native.volume(revised, plate))


def save_trial(row, shapes):
    """A single full-length web pair and plate. No simultaneous installation implied."""
    target = OUT/filename(row)
    doc = App.newDocument('Trial')
    doc.Label = row['module']+' '+row['id']+' | Isolated joint review'
    doc.Comment = 'Review only. Inspect assembly access in the complete coverage record.'
    for key, shape in shapes.items():
        obj = doc.addObject('Part::Feature', key)
        obj.Label = {'GridX': row['a'], 'GridY': row['b'], 'Diamond': row['module']+' diamond'}[key]
        obj.Shape = shape.copy()
    doc.recompute()
    doc.saveAs(str(target))
    App.closeDocument(doc.Name)
    replay = native.solve(target, 3)
    for key, shape in shapes.items():
        native.compare(shape, replay.getObject(key).Shape, row['id']+' '+key)
    App.closeDocument(replay.Name)
    return digest(target)


def screen(row, model, original, names, boundaries, hardware, wires, reference, minimum):
    site = row['module']
    installed = row['installed']
    centre = V(row['x'], row['y'], 1350)
    pair = [names[row[k]] for k in ('a', 'b')]
    plate = reference.copy()
    plate.translate(centre)
    # Reproduce installed joints from the uncut R14 pair. Otherwise keep every
    # R15 solid, including seats at other crossings of the same member.
    scene = model.copy()
    if installed:
        actual = scene.pop('Gusset'+site)
        native.compare(plate, actual, site)
        plate = actual
    checks = {}
    for i, name in enumerate(pair):
        start = original[name] if installed else model[name]
        revised = geometry.web(start, centre, i == 0)
        if installed:
            native.compare(revised, model[name], name)
            revised = model[name]
        scene[name] = revised
        if (installed, name) not in minimum:
            minimum[installed, name] = min((native.wall_gap(start, f) for *_, f in openings(start)), default=None)
        checks[row['a' if i == 0 else 'b']] = measure_web(
            start, revised, plate, centre, i == 0, minimum[installed, name])
    drivers, screws = [index({k: s for k, s in group.items()
                             if not installed or k not in {site+'-'+a for a in acceptance.ARMS}})
                       for group in hardware]
    bodies = index(scene)
    require(len(bodies) == 342-installed and len(screws) == len(drivers) == 398-4*installed,
            'Incomplete scene')
    face, = [f for f in plate.Faces if abs(f.CenterOfMass.z-1356) < 1e-6 and f.BoundBox.ZLength < 1e-6]
    sweep = face.extrude(V(0, 0, -51))
    obstacles = dict(insertion=hits(sweep, bodies), installed_screw=hits(sweep, screws),
                     existing_access=hits(plate, drivers), routing=hits(plate, wires))
    arms = {}
    for arm, (u, v) in acceptance.ARMS.items():
        name = pair[1 if u else 0]
        web = scene[name]
        p = centre+V(44*u, 44*v, 0)
        driver = Part.makeCylinder(4, 45, p, -UP)
        screw = Part.makeCylinder(1.75, 20, p)
        arms[arm] = dict(point=list(p), tongue=native.tongue(web, plate, centre, u, v),
                         aligned=native.opening(plate, web, p),
                         driver_hits=hits(driver, bodies)+hits(driver, screws),
                         screw_hits=hits(screw, screws)+hits(screw, drivers)+
                         [key for key in hits(screw, bodies) if key != name])
    row.update(webs=checks, arms=arms, obstacles=obstacles,
               cheek_mm=native.closest(plate, boundaries[0]), edge_mm=native.closest(plate, boundaries[1]))
    row.update(classify(row))
    if row['status'] != 'excluded':
        # Damage each otherwise admissible site in memory. Confirm an uncut pair
        # cannot accept this plate and a lateral shift spoils both slot and bore.
        shifted = plate.copy()
        shifted.translate(V(0, 1, 0))
        east = centre+V(44, 0, 0)
        web = scene[pair[1]]
        require(native.volume(original[pair[1]], plate) > 500
                and not native.tongue(web, shifted, centre, 1, 0)
                and not native.opening(shifted, web, east), 'Damaged trial accepted '+row['id'])
        row['rejected'] = ['uncut web', 'shifted slot', 'shifted fixing']
        shapes = dict(GridX=scene[pair[0]], GridY=scene[pair[1]], Diamond=plate)
        row.update(trial=filename(row), sha256=save_trial(row, shapes))
    return row


def main():
    require(App.Version()[:3] == ['1', '1', '4'] and Part.OCC_VERSION == '7.8.1', 'Wrong runtime')
    require(digest(d.CANDIDATE) == d.R15_SHA and digest(d.BASE) == d.R14_SHA, 'Wrong assembly')
    prior, doc = native.solve(d.BASE, 648), native.solve(d.CANDIDATE, 652)
    original, model = native.solids(prior), native.solids(doc)
    names = {key: r['cad_object'] for key, r in stock().items() if r['role'] == 'Half-lapped grid'}
    require(len(original) == 339 and len(model) == 342 and len(names) == 48
            and all(doc.getObject(n).Role == 'Half-lapped grid' for n in names.values()),
            'Incomplete assembly')
    require(sum(len(list(openings(model[n]))) for n in names.values()) == 97, 'Grid bore inventory')
    boundaries = [[s for k, s in model.items() if doc.getObject(k).Role in roles]
                  for roles in ({'Module mating cheek'}, EDGES)]
    require(list(map(len, boundaries)) == [6, 75] and len(routes()) == 23, 'Incomplete obstacles')
    ref = geometry.plate()
    require(abs(ref.Volume-acceptance.plate_volume()) < EPS and ref.isValid(), 'Plate mismatch')
    hardware, wires, minimum = access(), cable_probes(), {}
    (OUT/'Trials').mkdir()
    rows = []
    for site in crossings.inventory():
        row = screen(site, model, original, names, boundaries, hardware, wires, ref, minimum)
        rows.append(row)
        print(row['module'], row['id'], row['status'], row['reasons'], flush=True)
    App.closeDocument(doc.Name)
    App.closeDocument(prior.Name)
    with (OUT/'measurements.json').open('x') as stream:
        json.dump(rows, stream, allow_nan=False, indent=2)


if __name__ == '__main__':
    main()
