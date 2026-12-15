"""Independent FreeCAD replay for R15. Local probes never alter a saved part."""
import csv
from hashlib import sha256
from itertools import combinations
import json
import math
import os
from pathlib import Path
import sys
from zipfile import ZipFile

import FreeCAD as App
import Part

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from r15 import acceptance as check, design as d, geometry
from r14.geometry import openings
from r14.plan import digest, require, routes
from r13.web import plan as lap_plan

OUT = Path(os.environ['R15_OUT'])
V = App.Vector
UP = V(0, 0, 1)
EPS = .00001


def solve(path, count):
    doc = App.openDocument(str(path))
    for obj in doc.Objects:
        if obj.TypeId == 'Part::Feature':
            obj.touch()
    doc.recompute()
    require(len(doc.Objects) == count and all('Invalid' not in obj.State for obj in doc.Objects),
            'Bad document '+str(path))
    return doc


def solids(doc):
    items = {}
    for obj in doc.Objects:
        if obj.TypeId == 'Part::Feature' and obj.Role != 'Reference':
            require(obj.Placement.isSame(obj.getGlobalPlacement(), 1e-7), 'Moved parent '+obj.Name)
            items[obj.Name] = obj.Shape.copy()
    return items


def volume(a, b):
    if not a.BoundBox.intersect(b.BoundBox):
        return 0.
    return abs(a.common(b).Volume)


def compare(a, b, label):
    if a.exportBrepToString() != b.exportBrepToString():
        require(len(a.Faces) == len(b.Faces) and abs(a.Volume-b.Volume) < EPS and b.isValid() and
                abs(a.cut(b, 1e-6).Volume)+abs(b.cut(a, 1e-6).Volume) < EPS, 'Rebuild differs '+label)


def rebuild(source, candidate):
    geometry.build(source)
    temp = Path.cwd()/'rebuilt.FCStd'
    source.saveAs(str(temp))
    App.closeDocument(source.Name)
    rebuilt = solve(temp, 652)
    require({o.Name for o in candidate.Objects} == {o.Name for o in rebuilt.Objects}, 'Inventory changed')
    for o in rebuilt.Objects:
        other = candidate.getObject(o.Name)
        require(o.TypeId == other.TypeId, 'Type mismatch '+o.Name)
        if o.TypeId == 'Part::Feature':
            require(o.Role == other.Role, 'Role mismatch '+o.Name)
            compare(o.Shape, other.Shape, o.Name)
        elif hasattr(o, 'Group'):
            require([v.Name for v in o.Group] == [v.Name for v in other.Group], 'Altered group '+o.Name)
    App.closeDocument(rebuilt.Name)


def bearing(web, plate):
    def faces(s):
        return [f for f in s.Faces if f.BoundBox.ZLength < 1e-6 and abs(f.CenterOfMass.z-1356) < 1e-6]
    return sum(a.common(b).Area for a in faces(web) for b in faces(plate))


def cylinders(shape, p, radius, z0, z1):
    for face in shape.Faces:
        c = face.Surface
        if not isinstance(c, Part.Cylinder) or abs(c.Radius-radius) > 1e-6:
            continue
        lo, hi, a, b = face.ParameterRange
        if hi-lo < 6.28 or abs(c.Axis.z) < .9999999:
            continue
        mid = c.Center+c.Axis*((a+b)/2)
        if (mid-V(p.x, p.y, (z0+z1)/2)).Length < 1e-6 and abs(b-a-(z1-z0)) < 1e-6:
            return True
    return False


def register():
    data = d.ROOT/'sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review_Pack.zip'
    with ZipFile(data) as z:
        text = z.read('Verification/Maryport_R12_Closed_Perimeters_Fixing_Manifest.json')
    require(sha256(text).hexdigest() == '4713c3872ac8f669edc9c033320f4295d76dc9c1b8d368486ac4179375cf027f',
            'Unrecognised fixing reference')
    drivers, screws = {}, {}
    for j in json.loads(text)['joints']:
        if 'driver_access_mm' not in j:
            continue
        name = j['joint_id']
        p = V(*j['entry_xyz_mm'])
        n = V(*j['inward_xyz'])
        drivers[name] = Part.makeCylinder(4, 45, p, -n)
        screws[name] = Part.makeCylinder(j['nominal_screw_diameter_mm']/2, j['nominal_screw_length_mm'], p, n)
    require(len(drivers) == len(screws) == 386, 'Missing access envelopes')
    return drivers, screws


def clear(probe, items, label):
    for name, body in items.items():
        require(volume(body, probe) < EPS, label+' hits '+name)


def tongue(web, plate, centre, u, v):
    # Both full-width tongues must reach the exposed plane. Both sides of the
    # seat must fit between the centre cross and its open-ended outer notch.
    for start, end in [(7, 32), (56, 70)]:
        p = centre + V(u, v, 0)*((start+end)/2)
        half = (end-start)/2
        w, h = (half, 6) if u else (6, half)

        def box(extra):
            return Part.makeBox(2*(w+extra), 2*(h+extra), 6, p-V(w+extra, h+extra, 0))

        core = box(0)
        if (abs(volume(core, web)-core.Volume) > EPS or volume(box(.15), plate) > EPS or
                volume(box(.20), plate) < 1.):
            return False
    return True


def opening(candidate, web, p):
    # Analytic, coaxial cylinders and the actual conical walls cover the scheduled depths.
    tip = 1370-1/math.tan(math.radians(59))
    if not cylinders(candidate, p, 1.75, 1351.35, 1356) or not cylinders(web, p, 1, 1356, tip):
        return False
    for obj, r, start, end, angle in [(candidate, 3.1, 1350, 1351.35, 45), (web, 1, tip, 1370, 59)]:
        if not any(isinstance(f.Surface, Part.Cone) and
                   abs(abs(math.degrees(f.Surface.SemiAngle))-angle) < .00001 and
                   abs(f.BoundBox.ZMin-start) < 1e-6 and abs(f.BoundBox.ZMax-end) < 1e-6 and
                   math.hypot(f.CenterOfMass.x-p.x, f.CenterOfMass.y-p.y) < 1e-6 and
                   abs(f.BoundBox.XLength-2*r) < 1e-5 for f in obj.Faces):
            return False
    return True


def wall_gap(solid, wall):
    others = [f for f in solid.Faces if not f.isSame(wall) and not any(
        e.isSame(t) for e in wall.Edges for t in f.Edges)]
    require(len(others) == len(solid.Faces)-3, 'Unexpected opening boundary')
    return wall.distToShape(Part.makeCompound(others))[0]


def closest(plate, bodies):
    # Only discard a solid when even its bounding box cannot improve the current distance.
    box = plate.BoundBox

    def lower_bound(shape):
        other = shape.BoundBox
        return math.hypot(max(0., box.XMin-other.XMax, other.XMin-box.XMax),
                          max(0., box.YMin-other.YMax, other.YMin-box.YMax))

    distance = math.inf
    for shape in sorted(bodies, key=lower_bound):
        if lower_bound(shape) > distance:
            break
        distance = min(distance, plate.distToShape(shape)[0])
    return distance


def boundary_distances(doc, current):
    groups = {'cheeks': {'Module mating cheek'}, 'edges': {
        'Seam panel', 'Wall panel', 'Perimeter former', 'Fascia skin',
        'Door header', 'Door return', 'Corner closure'}}
    result = {}
    for key, roles in groups.items():
        bodies = [shape for name, shape in current.items() if doc.getObject(name).Role in roles]
        require(len(bodies) == (6 if key == 'cheeks' else 75), 'Incomplete boundary inventory')
        result[key] = {site: closest(current['Gusset'+site], bodies) for site in check.STATIONS}
        require(min(result[key].values()) > EPS, 'Boundary contact '+key)
    return result


def checks(prior, current):
    names = d.webs()
    reference = {frozenset((r['part'], r['mate'])): r['crossing'] for r in lap_plan().values()}
    drivers, screws = register()
    result, faults = {}, {}
    for site, (x, y, a, b) in check.STATIONS.items():
        centre = V(*d.SITES[site][:2], 1350)
        require(math.dist(reference[frozenset([a, b])], (x, y, 1400)) < .000001, 'Unregistered crossing')
        part = 'Gusset'+site
        item = current[part]
        require(item.isValid() and len(item.Solids) == 1 and
                abs(item.Volume-check.plate_volume()) < EPS and
                abs(item.BoundBox.ZMin-1350) < 1e-6 and abs(item.BoundBox.ZMax-1356) < 1e-6,
                'Plate not flush '+site)
        clear(item, drivers, site+' existing access')
        clear(item, screws, site+' installed fixing')
        # Use the largest plate section along the full 45 mm vertical insertion stroke.
        footprint = [f for f in item.Faces if abs(f.CenterOfMass.z-1356) < 1e-6 and f.BoundBox.ZLength < 1e-6]
        require(len(footprint) == 1, 'Plate bearing face')
        sweep = footprint[0].extrude(V(0, 0, -51))
        clear(sweep, {k: o for k, o in current.items() if k != part}, site+' insertion')
        result[site] = {}
        for key in (a, b):
            orig, web = prior[names[key]], current[names[key]]
            web.check(True)
            require(len(web.Solids) == 1 and web.isValid() and abs(web.cut(orig, 1e-6).Volume) < EPS,
                    'Added material '+key)
            holes = list(openings(web))
            require(holes, 'No retained openings '+key)
            # Nearest wall includes the tips of all new pilots and the cross-lap reliefs.
            # The entire 64 mm central span, including the old lap roots, stays as received.
            original_centre = orig.common(Part.makeBox(64, 64, 102, centre-V(32, 32, 1)))
            require(abs(original_centre.cut(web, 1e-6).Volume) < EPS, 'Changed half-lap '+key)
            removed = orig.cut(web, 1e-6)
            distances = []
            for c, _, _, _, face in holes:
                old = [f for p, _, _, _, f in openings(orig) if (p-c).Length < 1e-6]
                require(len(old) == 1, 'No matching R14 bore '+key)
                distances.append(dict(centre=list(c), original=wall_gap(orig, old[0]),
                                      final=wall_gap(web, face), new_cut=face.distToShape(removed)[0]))
            data = dict(contact=bearing(web, item), removed=orig.Volume-web.Volume,
                        clearances=distances, overlap=volume(web, item))
            result[site][key] = data
            print(site, key, data, flush=True)
        for arm, (u, v) in check.ARMS.items():
            key = b if u else a
            web = current[names[key]]
            p = centre+V(44*u, 44*v, 0)
            label = site+'-'+arm
            require(tongue(web, item, centre, u, v), 'Absent tongue or slot '+label)
            require(opening(item, web, p), 'Bore mismatch '+label)
            probe = Part.makeCylinder(4, 45, p, -UP)
            clear(probe, current, label+' driver')
            clear(probe, screws, label+' driver')
            clear(Part.makeCylinder(1.75, 20, p), screws, label+' screw')
            # Independent controls use actual displaced solids and the pre-seat R14 web.
            damaged = item.copy()
            damaged.translate(V(-v, u, 0))
            missing = not opening(item, prior[names[key]], p)
            shifted = not opening(damaged, web, p)
            jam = not tongue(web, damaged, centre, u, v)
            require(missing and shifted and jam and volume(prior[names[key]], item) > 500,
                    'Control escaped '+label)
            faults[label] = ['missing seat and pilot', 'shifted sink', 'shifted slot']
    check.joints(result)
    return result, faults


def wiring(prior, current):
    paths = routes()
    count = 0
    for rec in d.stock().values():
        if rec['role'] not in ('Module mating cheek', 'Seam panel', 'Half-lapped grid'):
            continue
        name = rec['cad_object']
        old, new = [list(openings(items[name])) for items in (prior, current)]
        require(len(old) == len(new), 'Lost wiring opening '+name)
        for c, n, r, length, _ in old:
            require(sum((p-c).Length < 1e-6 and n.cross(axis).Length < 1e-7 and abs(r-rad) < 1e-6
                        and abs(length-depth) < 1e-6 for p, axis, rad, depth, _ in new) == 1,
                    'Changed wiring bore '+name)
        count += len(old)
    require(count == 149 and len(paths) == 23, 'Route inventory')
    for label, points in paths.items():
        pts = [V(x, y, 1400) for x, y in points]
        for a, b in zip(pts, pts[1:]):
            clear(Part.makeCylinder(14.999, (b-a).Length, a, b-a), current, label)
        for t in pts[1:-1]:
            clear(Part.makeSphere(14.999, t), current, label)
    return count


def contacts(prior, current):
    edited = set(d.webs().values()) | (set(current)-set(prior))
    boxes = {n: s.BoundBox for n, s in current.items()}
    pairs = 0
    for a, b in combinations(sorted(current), 2):
        if a not in edited and b not in edited:
            continue
        pairs += 1
        if not boxes[a].intersect(boxes[b]):
            continue
        before = volume(prior[a], prior[b]) if a in prior and b in prior else 0.
        require(abs(before-volume(current[a], current[b])) < EPS, 'Changed interference '+a+' '+b)
    return pairs


def main():
    require(App.Version()[:3] == ['1', '1', '4'] and Part.OCC_VERSION == '7.8.1', 'Wrong runtime')
    require(digest(d.BASE) == d.R14_SHA and digest(OUT/d.MODEL) == d.R15_SHA, 'Wrong input')
    check.layout(d.SITES, (d.Z, d.THICK, d.HALF_SPAN, d.SEAT, d.SLOT_ALLOWANCE, d.CUTTER))
    rows = list(d.positions())
    check.fixings(rows)
    source, doc = solve(d.BASE, 648), solve(OUT/d.MODEL, 652)
    prior, current = solids(source), solids(doc)
    require(len(prior) == 339 and len(current) == 342 and
            set(current)-set(prior) == {'Gusset'+s for s in check.STATIONS},
            'Expected 341 parts and one door sweep')
    joints, faults = checks(prior, current)
    distances = boundary_distances(doc, current)
    pairs = contacts(prior, current)
    ports = wiring(prior, current)
    print('Clearance accepted', flush=True)
    rebuild(source, doc)
    print('Rebuild accepted', flush=True)
    geometry.export(doc, prior, OUT/'breps')
    with (OUT/'Fixings.csv').open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report = dict(status='PASS', source=d.R14_SHA, candidate=d.R15_SHA, manufacturing='BLOCKED',
                  physical=len(current)-1, objects=len(doc.Objects), guides=len(doc.WiringGuides.Group),
                  ports=ports, routes=len(routes()), joints=joints, controls=faults, fixings=rows,
                  pairs=pairs, boundary=distances, drivers=386, runtime=App.Version()[:3], occt=Part.OCC_VERSION)
    App.closeDocument(doc.Name)
    with (OUT/'assembly.json').open('x') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write('\n')


if __name__ == '__main__':
    main()
