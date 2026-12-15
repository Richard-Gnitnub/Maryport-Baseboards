"""Independent dimensions and regression controls for the two S1 joint treatments."""

import json
import os
import shutil
from math import radians, tan
from pathlib import Path

import FreeCAD as App
import Part
from r14.plan import digest, require
from r15 import design, native
from s1 import model
from s1.verify_s1 import CHANGED, ENDS, HIGH, LOW

V = App.Vector
dest = Path(os.environ["S1_OUT"])
identities = json.loads((dest / "Saved.json").read_text())


def opened(file, n, sha):
    p = Path.cwd() / file.name
    shutil.copyfile(file, p)
    require(digest(p) == sha, "Input hash " + str(p))
    return native.solve(p, n)


def close(a, b):
    return abs(a - b) < 1e-5


def cone(s, x, y, z1, z2, r):
    for f in s.Faces:
        if not isinstance(f.Surface, Part.Cone):
            continue
        b = f.BoundBox
        if (
            all(
                close(a, c)
                for a, c in zip(
                    (b.XMin, b.XMax, b.YMin, b.YMax, b.ZMin, b.ZMax),
                    (x - r, x + r, y - r, y + r, min(z1, z2), max(z1, z2)),
                )
            )
            and f.ParameterRange[1] - f.ParameterRange[0] > 6.28
        ):
            return True
    return False


def pilot(web, x, y, entry, sign):
    tip = entry + 26 * sign
    shoulder = tip - sign / tan(radians(59))
    return native.cylinders(web, V(x, y, 0), 1.0, *sorted([entry + sign * 12, shoulder])) and cone(
        web, x, y, shoulder, tip, 1.0
    )


def finger(w, s, x, y, z):
    block = Part.makeBox(12, 12, 12, V(x - 6, y - 6, z))
    if abs(block.cut(w).Volume) > 1e-5 or native.volume(s, block) > 1e-5:
        return False
    centre = V(x, y, z + 6)
    for offset in (V(9, 0, 0), V(0, 9, 0)):
        contact = Part.makeLine(centre - offset, centre + offset).common(s)
        if len(contact.Edges) != 2 or not all(close(e.Length, 2.9) for e in contact.Edges):
            return False
    return True


def socket(s, x, y, z):
    return Part.makeBox(16, 16, 12, V(x - 8, y - 8, z)).cut(s, 1e-6)


def transition(s, y, entry, style):
    top = [e for e in s.Edges if close(e.BoundBox.ZMin, entry) and close(e.BoundBox.ZMax, entry)]
    arcs = []
    diagonals = []
    for e in top:
        b = e.BoundBox
        if (
            b.XMin < 400
            or b.XMax > (462 if entry > 1400 else 439)
            or b.YMin < y - 70
            or b.YMax > y + 70
            or b.YMin < y + 10
            and b.YMax > y - 10
        ):
            continue
        if isinstance(e.Curve, Part.Circle):
            arcs.append(e)
        if b.XLength > 18 and b.YLength > 25 and isinstance(e.Curve, Part.Line):
            diagonals.append(e)
    radii = sorted(e.Curve.Radius for e in arcs)
    require(len(arcs) == 4 and min(radii) > 3.99999, "Shoulder arcs " + str(radii))
    if style == "rounded":
        require(not diagonals and min(radii) > 4.01, "Curved shoulders")
    else:
        require(len(diagonals) == 2 and all(close(r, 4.0) for r in radii), "R4 shoulders " + str(radii))
    for e in arcs:
        for t in e.ParameterRange:
            p = e.valueAt(t)
            for f in top:
                if f.isSame(e):
                    continue
                if any(
                    (f.valueAt(k) - p).Length < 1e-5
                    and f.tangentAt(k).cross(e.tangentAt(t)).Length < 1e-5
                    for k in f.ParameterRange
                ):
                    break
            else:
                raise ValueError("Discontinuous tangent at " + str(p))
    for dy in (-9, 9):
        chord = Part.makeLine(V(400, y + dy, entry), V(420, y + dy, entry)).common(s)
        require(close(chord.Length, 8.5), "Inside edge")
    return {"style": style, "radii_mm": radii, "tangent_ends": 8, "straight_diagonals": len(diagonals)}


def width(s, y, z):
    cut = Part.makeLine(V(385, y, z + 6), V(500, y, z + 6)).common(s)
    bounds = cut.BoundBox
    return bounds.XMin, bounds.XMax


def roots(web, y, end, contact):
    expected = [411.35 + 1.5875, end - 56 - 1.5875, end - 44 + 1.5875, end - 16 - 1.5875]
    for x in expected:
        fs = [
            f
            for f in web.Faces
            if isinstance(f.Surface, Part.Cylinder)
            and close(f.Surface.Radius, 1.5875)
            and close(f.Surface.Center.x, x)
            and close(f.Surface.Center.z, contact)
            and close(f.BoundBox.YLength, 12)
            and close(f.BoundBox.Center.y, y)
        ]
        require(
            fs and close(sum(f.Area for f in fs), 12 * 1.5875 * 3.141592653589793),
            "Root relief " + str(x),
        )
    return expected


def station(old, new, key, former, entry, sign):
    part, y, end, _ = ENDS[key]
    w, s = new[key], new[former]
    z = min(entry, entry + 12 * sign)
    profile = transition(s, y, entry, "rounded" if part == "09B-03" else "angled")
    a, b = width(old[former], y, z)
    c, d = width(s, y, z)
    require(close(b, d) and close(c, 411.5), "Outer face or pad extent")
    for x in (end - 10, end - 50):
        require(finger(w, s, x, y, z), "Finger or slot dimension " + str((part, x, entry)))
        original = socket(old[former], end - 10, y, z)
        original.translate(V(x - (end - 10), 0, 0))
        actual = socket(s, x, y, z)
        require(
            abs(original.cut(actual).Volume) + abs(actual.cut(original).Volume) < 1e-5,
            "Slot corner profile",
        )
    require(not finger(old[key], old[former], end - 50, y, z), "Missing joint accepted")
    x = end - 30
    require(
        native.cylinders(s, V(x, y, 0), 1.75, *sorted([entry + 1.35 * sign, entry + 12 * sign]))
        and cone(s, x, y, entry, entry + sign * 1.35, 3.1),
        "Countersink or through bore",
    )
    require(pilot(w, x, y, entry, sign), "Missing pilot")
    require(not pilot(old[key], x, y, entry, sign), "Missing pilot accepted")
    # Replace just the pilot with one 1 mm off the web centreline in an isolated copy.
    patch = Part.makeBox(6, 6, 15, V(x - 3, y - 3, min(entry + sign * 12, entry + sign * 27)))
    shifted = w.common(patch)
    shifted.translate(V(0, 1, 0))
    inner = Part.makeBox(6, 4, 15, V(x - 3, y - 2, min(entry + sign * 12, entry + sign * 27)))
    damaged = w.cut(inner).fuse(shifted.common(inner)).removeSplitter()
    require(
        damaged.isValid()
        and len(damaged.Solids) == 1
        and pilot(damaged, x, y + 1, entry, sign)
        and not pilot(damaged, x, y, entry, sign),
        "Misplaced pilot accepted",
    )
    return {
        "part": part,
        "former": former,
        "entry_z_mm": entry,
        "web_centre_y_mm": y,
        "original_width_mm": b - a,
        "final_width_mm": d - c,
        "fingers_x_mm": [end - 50, end - 10],
        "fixing_x_mm": x,
        "profile": profile,
        "relief_x_mm": roots(w, y, end, entry + sign * 12),
        "missing_joint": "REJECTED",
        "missing_pilot": "REJECTED",
        "pilot_shift_1mm": "REJECTED",
    }


require(App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Wrong toolchain")
ref = opened(design.CANDIDATE, 652, design.R15_SHA)
trial = opened(dest / "S1_Perimeter.FCStd", 10, identities["S1_Perimeter.FCStd"])
old, new = native.solids(ref), native.solids(trial)
for key in sorted(CHANGED):
    new[key].check(True)
    require(new[key].isValid() and len(new[key].Solids) == 1, "Invalid " + key)
results = []
for key in ENDS:
    for f, e, sg in ((HIGH, 1450, -1), (LOW, 1350, 1)):
        print("Checking", key, f, flush=True)
        results.append(station(old, new, key, f, e, sg))
# Separately regenerate from the retained master, then compare the saved trial.
model.assemble(ref)
for key in sorted(CHANGED):
    native.compare(new[key], ref.getObject(key).Shape, key)
for doc in (ref, trial):
    App.closeDocument(doc.Name)
with (dest / "Joints.json").open("x") as log:
    json.dump(
        {
            "status": "PASS",
            "source": design.R15_SHA,
            "saved": identities,
            "runtime_sha256": os.environ["S1_RUNTIME"],
            "commit": os.environ["S1_COMMIT"],
            "freecad": App.Version()[:3],
            "occt": Part.OCC_VERSION,
            "solids_checked": sorted(CHANGED),
            "regeneration": "PASS",
            "fingers": 8,
            "slot_width_mm": 12.2,
            "flush_height_mm": 12,
            "through_mm": 3.5,
            "countersink_mm": 6.2,
            "pilot_mm": 2,
            "pilot_including_tip_mm": 14,
            "joints": results,
        },
        log,
        indent=2,
        allow_nan=False,
    )
