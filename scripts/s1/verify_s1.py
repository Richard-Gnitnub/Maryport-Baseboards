"""Independent checks on the whole saved S1 trial in FreeCAD 1.1.4.

Call check(ref, doc) after opening and recomputing a byte-for-byte R15 copy
and a separate trial. All distances in mm. Numerical volume threshold 1e-5 mm³.
No model changes. The parent study checks the two local profiles separately.
"""

from itertools import combinations
from math import isfinite
from pathlib import Path

import FreeCAD as App
import Part
from r14.geometry import openings
from r14.plan import digest, require, routes
from r15 import acceptance, design, native
from r15 import placement_native as access

V = App.Vector
EPS = 1e-5
LOW, HIGH = "Frame_S1LowerFormer", "Frame_S1UpperFormer"
SKIN = "Frame_S1Perimeter01"
# Independent centres from the R12 drawing register and R15 native web endpoints.
ENDS = {
    "Frame_S1Web02": ("09B-03", 1558 + 1 / 3, 481.59659550805765, "S1TrackRiser08"),
    "Frame_S1Web03": ("01C-02", 1781 + 2 / 3, 481.5965283922572, "S1TrackRiser09"),
}
CHANGED = set(ENDS) | {LOW, HIGH}


def _inventory(ref, doc, before, now):
    require(
        len(ref.Objects) == len(doc.Objects) == 652
        and {o.Name for o in ref.Objects} == {o.Name for o in doc.Objects},
        "Different object inventory",
    )
    require(
        len(before) == 342 and now.keys() == before.keys() and "DoorSweep" in now,
        "Different solid inventory",
    )
    guides = groups = 0
    for old in ref.Objects:
        obj = doc.getObject(old.Name)
        require(obj.TypeId == old.TypeId and "Invalid" not in obj.State, "Invalid " + old.Name)
        if hasattr(old, "Group"):
            require(
                [m.Name for m in old.Group] == [m.Name for m in obj.Group], "Changed group " + old.Name
            )
            groups += 1
        if old.TypeId == "Part::Feature":
            require(obj.Role == old.Role, "Changed role " + old.Name)
            if old.Name not in CHANGED:
                native.compare(old.Shape, obj.Shape, old.Name)
            if old.Role == "Reference":
                guides += 1
    for n in CHANGED:
        require(now[n].isValid() and len(now[n].Solids) == 1, "Invalid revised part " + n)
    return {
        "objects": len(doc.Objects),
        "physical": len(now) - 1,
        "guides": guides,
        "groups": groups,
        "unchanged_physical": len(now) - 1 - len(CHANGED),
        "changed": sorted(CHANGED),
    }


def _pairs(before, now):
    old = {k: s.BoundBox for k, s in before.items()}
    current = {k: s.BoundBox for k, s in now.items()}
    inherited = []
    count = direct = 0
    for a, b in combinations(sorted(now), 2):
        if a not in CHANGED and b not in CHANGED:
            continue
        count += 1
        if not current[a].intersect(current[b]) and not old[a].intersect(old[b]):
            continue
        direct += 1
        prior = native.volume(before[a], before[b])
        trial = native.volume(now[a], now[b])
        require(
            isfinite(prior)
            and isfinite(trial)
            and (trial < EPS or (prior >= EPS and abs(prior - trial) < EPS)),
            f"Changed overlap {a} / {b} from {prior} to {trial} mm³",
        )
        if prior >= EPS:
            inherited.append({"pair": [a, b], "before_mm3": prior, "after_mm3": trial})
    require(count == 1358 and direct > 0, "Incomplete pair checks")
    return {
        "total": count,
        "bounding_box_rejections": count - direct,
        "compared": direct,
        "inherited": inherited,
        "new": 0,
    }


def _hardware(before, now, drivers, screws):
    # Changes must be confined to the facing side away from the seam joints,
    # wall fixings, half-laps, wiring and the R15 reinforcement plate.
    report = {}
    for name in sorted(CHANGED):
        old, new = before[name], now[name]
        delta = {}
        for label, part in [("added", new.cut(old, 1e-6)), ("removed", old.cut(new, 1e-6))]:
            volume = abs(part.Volume)
            require(isfinite(volume), "Undefined difference " + name)
            delta[label + "_mm3"] = volume
            if volume < EPS:
                continue
            for fragment in part.Solids:
                if abs(fragment.Volume) < EPS:
                    continue
                box = fragment.BoundBox
                require(
                    box.XMin > 350 and box.XMax < 505 and box.YMin > 1410 and box.YMax < 1930,
                    f"Change outside S1 work area {name} {label} {box}",
                )
                native.clear(fragment, drivers, label + " stock touches prior driver " + name)
                native.clear(fragment, screws, label + " stock touches prior screw " + name)
        require(
            sum(delta.values()) > EPS
            and abs(new.Volume - old.Volume - delta["added_mm3"] + delta["removed_mm3"]) < EPS,
            "Missing or inconsistent stock difference " + name,
        )
        report[name] = delta
    return report


def _gap(web, skin):
    dist, pts, _ = web.distToShape(skin)
    require(isfinite(dist) and dist > EPS and native.volume(web, skin) < EPS, "End touches facing")
    return {"gap_mm": dist, "closest": [list(x) for x in pts[0]]}


def _support(model, name, riser):
    def plane(s):
        return [
            f
            for f in s.Faces
            if isinstance(f.Surface, Part.Plane)
            and f.BoundBox.ZLength < 1e-5
            and abs(f.CenterOfMass.z - 1450) < 1e-5
        ]

    foot = plane(model[riser])
    # Both retained support members at Z1450 can meet the same foot. Measure
    # both. Riser design is intentionally deferred and is not a profile gate.
    return {
        n: sum(
            f.common(g).Area for f in foot for g in plane(model[n]) if f.BoundBox.intersect(g.BoundBox)
        )
        for n in (name, HIGH)
    }


def _ends(before, now):
    report = {}
    for name, (code, y, x, riser) in ENDS.items():
        old, web = before[name], now[name]
        require(
            abs(old.BoundBox.XMax - x) < 1e-6 and abs(old.BoundBox.Center.y - y) < 1e-6,
            "Unexpected reference " + name,
        )
        result = _gap(web, now[SKIN])
        require(
            abs(web.BoundBox.XMax - (x - 2)) < 1e-6 and abs(web.BoundBox.Center.y - y) < 1e-6,
            "Wrong axial setback " + name,
        )
        require(
            abs(web.BoundBox.YLength - 12) < 1e-6 and abs(web.BoundBox.ZLength - 100) < 1e-6,
            "Web section changed " + name,
        )
        control = Part.makeBox(2, 12, 76, V(x - 2, y - 6, 1362))
        require(
            abs(control.cut(old).Volume) < EPS and native.volume(control, web) < EPS,
            "Setback rectangle " + name,
        )
        try:
            _gap(Part.makeCompound([web, control]), now[SKIN])
        except ValueError as error:
            require(str(error) == "End touches facing", "Unexpected rejection " + name)
        else:
            raise ValueError("Restored tip accepted " + name)
        areas = [_support(m, name, riser) for m in (before, now)]
        holes = []
        prior = list(openings(old))
        current = list(openings(web))
        require(len(prior) == len(current) == 3, "Lost S1 openings " + name)
        for p, _, _, _, face in prior:
            (wall,) = [f for q, _, _, _, f in current if (p - q).Length < 1e-6]
            original, final = native.wall_gap(old, face), native.wall_gap(web, wall)
            require(final >= original - 1e-6, "Wiring gap reduced " + name)
            holes.append({"centre": list(p), "prior_mm": original, "final_mm": final})
        result.update(
            part=code,
            setback_mm=x - web.BoundBox.XMax,
            centre_y_mm=y,
            restored_tip="REJECTED",
            riser=riser,
            riser_bearing_advisory={
                "prior_by_part_mm2": areas[0],
                "final_by_part_mm2": areas[1],
                "prior_mm2": sum(areas[0].values()),
                "final_mm2": sum(areas[1].values()),
            },
            bores=holes,
        )
        report[name] = result
    return report


def _plate(now, drivers, screws):
    x, y, first, second = design.SITES["S1"]
    centre = V(x, y, 1350)
    names = design.webs()
    item = now["GussetS1"]
    (face,) = [
        f for f in item.Faces if f.BoundBox.ZLength < 1e-6 and abs(f.CenterOfMass.z - 1356) < 1e-6
    ]
    sweep = face.extrude(V(0, 0, -51))
    native.clear(sweep, {k: s for k, s in now.items() if k != "GussetS1"}, "S1 insertion")
    native.clear(
        sweep,
        {k: s for k, s in screws.items() if k not in {"S1-" + arm for arm in acceptance.ARMS}},
        "S1 insertion past screws",
    )
    contacts = {}
    for code in (first, second):
        area = native.bearing(now[names[code]], item)
        require(abs(area - acceptance.seat_area()) < 0.01, "S1 seat contact " + code)
        contacts[code] = area
    axes = {}
    for arm, (u, v) in acceptance.ARMS.items():
        p = centre + V(44 * u, 44 * v, 0)
        web = now[names[second if u else first]]
        require(
            native.opening(item, web, p) and native.tongue(web, item, centre, u, v),
            "S1 plate fit " + arm,
        )
        native.clear(drivers["S1-" + arm], now, "S1 driver " + arm)
        axes[arm] = list(p)
    return {"insertion_mm": 45, "contacts_mm2": contacts, "fixing_centres": axes}


def _new_access(now, drivers, screws):
    probes = {}
    for name, (_, y, x, _) in ENDS.items():
        for panel, z, sign in [(LOW, 1350, 1), (HIGH, 1450, -1)]:
            direction = V(0, 0, sign)
            p = V(x - 30, y, z)
            driver = Part.makeCylinder(4, 45, p, -direction)
            screw = Part.makeCylinder(1.75, 26, p, direction)
            key = name + "_" + panel
            probes[key] = (name, panel, p, driver, screw)
    to_bed = {}
    for key, (web, panel, p, driver, screw) in probes.items():
        if panel == HIGH:
            to_bed[web] = driver.distToShape(now["S1RaisedTrackBed02"])[0]
        native.clear(driver, now, key + " driver")
        native.clear(driver, screws, key + " driver vs old fixings")
        native.clear(screw, drivers, key + " fixing vs old access")
        native.clear(screw, screws, key + " fixing vs old fixings")
        native.clear(
            screw,
            {k: s for k, s in now.items() if k not in (web, panel)},
            key + " screw outside intended parts",
        )
        native.clear(
            screw, {k: v[4] for k, v in probes.items() if k != key}, key + " fixing vs new fixings"
        )
        native.clear(
            driver, {k: v[4] for k, v in probes.items() if k != key}, key + " driver vs new fixings"
        )
        drivers[key] = driver
        screws[key] = screw
    return {
        "driver_diameter_mm": 8,
        "approach_mm": 45,
        "shank_diameter_mm": 3.5,
        "length_envelope_mm": 26,
        "upper_driver_to_track_bed_mm": to_bed,
        "axes": {k: list(v[2]) for k, v in probes.items()},
    }


def check(ref, doc):
    """Check the candidate perimeter in its assembly against the retained R15."""
    require(App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Wrong toolchain")
    require(digest(Path(ref.FileName)) == design.R15_SHA, "Wrong retained R15 file")
    before, now = native.solids(ref), native.solids(doc)
    result = {
        "source": design.R15_SHA,
        "trial": digest(Path(doc.FileName)),
        "freecad": App.Version()[:3],
        "occt": Part.OCC_VERSION,
        "manufacturing": "BLOCKED",
    }
    result["inventory"] = _inventory(ref, doc, before, now)
    drivers, screws = access.access()
    require(len(drivers) == len(screws) == 398, "Incomplete access register")
    result["prior_fixings"] = len(screws)
    result["prior_drivers"] = len(drivers)
    result["ends"] = _ends(before, now)
    result["changes"] = _hardware(before, now, drivers, screws)
    result["new_access"] = _new_access(now, drivers, screws)
    result["plate"] = _plate(now, drivers, screws)
    result["openings"] = native.wiring(before, now)
    result["routes"] = len(routes())
    result["pairs"] = _pairs(before, now)
    result["status"] = "PASS"
    return result
