"""Rebuild and verify the saved R14 frame in the pinned assembly kernel."""
import csv
import json
import math
from itertools import combinations
import os
from pathlib import Path
import sys

import FreeCAD as App
import Part

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from r14 import acceptance, geometry, plan
from r14.plan import require, digest

V = App.Vector
OUT = Path(os.environ['R14_OUT'])
REF = plan.stock()
PANELS = {k: p['cad_object'] for k, p in REF.items() if p['role'] in
          ('Module mating cheek', 'Seam panel', 'Half-lapped grid')}
CHANGES = plan.schedule()
PATHS = plan.routes()
EPS = .00001  # cubic mm, numerical overlap threshold


def save(name, data):
    with (OUT/name).open('x') as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write('\n')


def solve(path, count):
    doc = App.openDocument(str(path))
    for item in doc.Objects:
        if item.TypeId == 'Part::Feature':
            item.touch()
    doc.recompute()
    require(len(doc.Objects) == count and all('Invalid' not in item.State for item in doc.Objects),
            'Invalid native document '+str(path))
    return doc


def shapes(doc):
    physical = {}
    for item in doc.Objects:
        if item.TypeId == 'Part::Feature':
            require(item.Placement.isSame(item.getGlobalPlacement(), 1e-7), item.Name+' nested transform')
            if item.Role not in ('Reference', 'Door sweep'):
                physical[item.Name] = item.Shape.copy()
    require(len(physical) == 338, 'Physical part inventory')
    return physical


def compare(expected, actual, label):
    if expected.exportBrepToString() == actual.exportBrepToString():
        return
    require(len(expected.Faces) == len(actual.Faces) and abs(expected.Volume-actual.Volume) < EPS
            and actual.isValid(), 'Unexpected geometry '+label)
    require(abs(expected.cut(actual, 1e-6).Volume)+abs(actual.cut(expected, 1e-6).Volume) < EPS,
            'Material difference '+label)


def rebuild(doc, candidate):
    geometry.build(doc)
    dest = Path.cwd()/'rebuilt.FCStd'
    doc.saveAs(str(dest))
    App.closeDocument(doc.Name)
    rebuilt = solve(dest, 648)
    require({o.Name for o in rebuilt.Objects} == {o.Name for o in candidate.Objects}, 'Object inventory')
    for item in rebuilt.Objects:
        saved = candidate.getObject(item.Name)
        require(item.TypeId == saved.TypeId, 'Type mismatch '+item.Name)
        if item.TypeId == 'Part::Feature':
            require(item.Role == saved.Role, 'Role mismatch '+item.Name)
            compare(item.Shape, saved.Shape, item.Name)
        elif hasattr(item, 'Group'):
            require([o.Name for o in item.Group] == [o.Name for o in saved.Group], 'Group mismatch '+item.Name)
    App.closeDocument(rebuilt.Name)


def other_faces(s):
    result = []
    for f in s.Faces:
        c = f.Surface
        if isinstance(c, Part.Cylinder) and c.Radius < 14.9:
            _, _, a, b = f.ParameterRange
            loc = c.Center + c.Axis*((a+b)/2)
            result.append(tuple(round(x, 6) for x in [c.Radius, *loc, *c.Axis, f.Area]))
    return sorted(result)


def min_gap(s, f):
    walls = [t for t in s.Faces if not t.isSame(f) and
             not any(e.isSame(q) for e in t.Edges for q in f.Edges)]
    require(len(walls) == len(s.Faces)-3, 'Unexpected breakout')
    return f.distToShape(Part.makeCompound(walls))[0]


def ports(original, candidate):
    rows = []
    retained = []
    for key, name in PANELS.items():
        old, s = original[name], candidate[name]
        originals = list(geometry.openings(old))
        if key in CHANGES:
            s.check(True)
            require(s.isValid() and len(s.Solids) == 1 and other_faces(old) == other_faces(s),
                    'Dowel, fixing or relief differs '+key)
        else:
            compare(old, s, key)
        for c, n, r, depth, face in geometry.openings(s):
            normal = V(*REF[key]['rigid_transform'][2][:3])
            require(abs(depth-12) < 1e-6 and n.cross(normal).Length < 1e-7 and
                    abs(c.z-1400) < 1e-6, 'Unexpected bore depth or orientation '+key)
            # Associate with a finite, in-plane route segment, not an infinite construction line.
            hits = []
            for path, points in PATHS.items():
                for a, b in zip(points, points[1:]):
                    d = V(b[0]-a[0], b[1]-a[1], 0)
                    if abs(d.normalize().dot(n)) > .9998 and acceptance.distance(c, (a, b)) < .001:
                        hits.append(path)
            # At S3 both gauges terminate inside the same web. Count it once.
            if key == '07D-08':
                require(len(hits) == 2 and {h[:2] for h in hits} == {'C2', 'C3'}, 'S3 continuity')
                hits = [h for h in hits if h.startswith('C2')]
            require(len(set(hits)) == 1, f'Off route {key} {c} {hits}')
            match = [t for t in originals if (t[0]-c).Length < 1e-6 and abs(t[2]-r) < 1e-6 and
                     t[1].cross(n).Length < 1e-7]
            changed = not match
            if changed:
                gap = min_gap(s, face)
                # Regression floors specific to the measured proposal, not allowed design stresses.
                limit = 10.91 if key in acceptance.SKEW else 14.36
                require(gap >= limit, f'Ligament regression {key} {gap}')
            else:
                retained.append(key)
            rows.append(dict(part=key, object=name, role=REF[key]['role'], centre=list(c), normal=list(n),
                             diameter=2*r, path=hits[0], changed=changed, gap_mm=gap if changed else None))
    require(len(retained) == 96 and len(rows) == 149, 'Missing retained or additional opening')
    acceptance.check_ports(rows)
    acceptance.check_changes([r for r in rows if r['changed']], PATHS)
    return rows


def gauges(path, radius=14.999):
    points = [V(x, y, 1400) for x, y in path]
    for a, b in zip(points, points[1:]):
        yield Part.makeCylinder(radius, (b-a).Length, a, b-a)
    for p in points[1:-1]:
        yield Part.makeSphere(radius, p)


def overlaps(gauge, shape):
    if not gauge.BoundBox.intersect(shape.BoundBox):
        return 0.
    return abs(gauge.common(shape).Volume)


def clearance(reference, actual):
    mapping = {name: key for key, name in PANELS.items()}
    failure = {}
    for label, points in PATHS.items():
        blocked = set()
        if label in ('C3 inner', 'C3 outer'):
            # A full gauge across both angled panels, with no numerical reduction.
            probe = next(gauges(points, radius=15.))
            for part in acceptance.SKEW:
                require(overlaps(probe, actual[PANELS[part]]) < EPS, 'C3 full gauge '+part)
        for gauge in gauges(points):
            for name, s in actual.items():
                require(overlaps(gauge, s) < EPS, f'Blocked {label} at {name}')
                if overlaps(gauge, reference[name]) > EPS:
                    blocked.add(mapping.get(name, name))
        failure[label] = sorted(blocked)
        require(blocked == {p for k, p in acceptance.changes() if k == label},
                f'Historical case mismatch {label} {blocked}')
        print('Clear', label, flush=True)
    # Negative control for collapsing the bypass onto a single line behind the collars.
    straight = next(gauges([(2640, 170), (2640, 2855)]))
    conflicts = sorted(k for k, s in actual.items() if overlaps(straight, s) > EPS)
    require(len(conflicts) >= 6, 'Lost eastern joint exclusions')
    return dict(r13_obstructions=failure, straight_east_conflicts=conflicts)


def fault_tests(reference):
    tests = []
    for k, features in CHANGES.items():
        blank = geometry.blank(k, reference[PANELS[k]])
        for row in features:
            p, n = V(*row['centre']), V(*row['normal'])
            d = V(1, 0, 0) if abs(n.x) > .9 else V(0, 1, 0)
            offset = n.cross(V(0, 0, 1))*3
            probe = Part.makeCylinder(15 if k in acceptance.SKEW else 14.999, 20, p-d*10, d)
            # Displace only the selected opening. Compare within a local stock volume.
            region = blank.common(Part.makeBox(48, 48, 48, p-V(24, 24, 24)))
            good = geometry.cut(region, row)
            wrong = geometry.cut(region, dict(row, centre=list(p+offset)))
            values = [overlaps(probe, x) for x in (region, good, wrong)]
            require(values[0] > 100 and values[1] < EPS and values[2] > 100,
                    f'Fault not detected at {k} {values}')
            if k in acceptance.SKEW:
                normal = geometry.cut(region, dict(row, diameter=30))
                require(overlaps(probe, normal) > 1, 'Undersize C3 control accepted')
            tests.append(dict(part=k, path=row['path'], missing=values[0], present=values[1], shifted=values[2]))
    return tests


def contacts(original, candidate):
    edited = {PANELS[key] for key in CHANGES}
    count = near = 0
    residuals = {}
    for a, b in combinations(sorted(candidate), 2):
        if not edited.intersection((a, b)):
            continue
        count += 1
        if not any(m[a].BoundBox.intersect(m[b].BoundBox) for m in [original, candidate]):
            continue
        near += 1
        before, after = (abs(m[a].common(m[b]).Volume) for m in (original, candidate))
        require(abs(before-after) < EPS, f'Changed intersection {a} {b} {before} {after}')
        if max(before, after) > EPS:
            residuals[a+' / '+b] = [before, after]
    return dict(checked=count, exact=near, existing_mm3=residuals)


def web_sections(rows, original, actual):
    measurements = []
    for row in rows:
        if not row['changed'] or row['role'] != 'Half-lapped grid':
            continue
        p, d = V(*row['centre']), V(*row['normal'])
        corners = [p + d*u + V(0, 0, v) for u, v in
                   [(-8, -60), (8, -60), (8, 60), (-8, 60), (-8, -60)]]
        plane = Part.Face(Part.makePolygon(corners))
        result = dict(part=row['part'], path=row['path'])
        for prefix, model in [('original_', original), ('', actual)]:
            section = model[row['object']].common(plane)
            require(section.Area > 0 and (prefix or len(section.Faces) == 2), 'Missing web section')
            centroid = sum(f.CenterOfMass.z*f.Area for f in section.Faces)/section.Area
            result[prefix+'centroid_z'] = centroid
            result[prefix+'area'] = section.Area
            result[prefix+'I'] = sum(d.dot(f.MatrixOfInertia.multVec(d)) +
                                     f.Area*(f.CenterOfMass.z-centroid)**2 for f in section.Faces)
        measurements.append(result)
    acceptance.sections(measurements)
    return measurements


def main():
    require((App.Version()[:3], Part.OCC_VERSION) == (['1', '1', '4'], '7.8.1'), 'Wrong CAD runtime')
    require(digest(plan.BASE) == plan.R13_SHA and digest(OUT/plan.MODEL) == plan.R14_SHA, 'Unexpected model')
    acceptance.connectivity(PATHS)
    acceptance.check_changes(sum(CHANGES.values(), []), PATHS)
    source, doc = solve(plan.BASE, 624), solve(OUT/plan.MODEL, 648)
    original, actual = shapes(source), shapes(doc)
    require(original.keys() == actual.keys() and len(doc.WiringGuides.Group) == 23, 'Physical inventory')
    rebuild(source, doc)
    print('Rebuild accepted', flush=True)
    geometry.export(doc, OUT/'breps')
    rows = ports(original, actual)
    save('ports.json', rows)
    with (OUT/'wiring.csv').open('x', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['Panel', 'Object', 'Route', 'X mm', 'Y mm', 'Z mm', 'Diameter mm', 'Changed',
                         'New ligament mm', 'Sheet X mm', 'Sheet Y mm'])
        for row in rows:
            xy = [sum(a*b for a, b in zip(t, (*row['centre'], 1))) for t in REF[row['part']]['rigid_transform'][:2]]
            writer.writerow([row['part'], row['object'], row['path'], *row['centre'], row['diameter'],
                             row['changed'], row['gap_mm'], *xy])
    save('sections.json', web_sections(rows, original, actual))
    save('clearance.json', clearance(original, actual))
    save('faults.json', fault_tests(original))
    save('contacts.json', contacts(original, actual))
    save('assembly.json', dict(status='PASS', source=plan.R13_SHA, candidate=plan.R14_SHA,
                               physical=len(actual), objects=len(doc.Objects), guides=len(doc.WiringGuides.Group),
                               routes=PATHS, runtime=App.Version()[:3], occt=Part.OCC_VERSION, manufacturing='BLOCKED'))
    App.closeDocument(doc.Name)


if __name__ == '__main__':
    main()
