"""Check the approved square shoulder and all existing leg interfaces on a native document.

The caller opens the candidate and checks recomputation. The reference is item 4,
before either shoulder was added. Dimensions are in assembly millimetres.
"""

import json
import math
import tempfile
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import FreeCAD as App
import Part
from carry.register import frame_counts, sites as diamond_sites
from curves.accept_native import support
from parallel_web.preserve import equivalent
from r13 import interfaces
from r15 import native
from square_collar import criteria as spec
from square_collar import gauges as g
from web07.limits import ROOT, need
from western.check_retained import reject

V, UP = App.Vector, App.Vector(0, 0, 1)
SIGNS = tuple(product((-1, 1), repeat=2))
HARDWARE = {"Open collar": 20, "4040 leg": 22, "Square collar": 2}
# Both hands in the reviewed Collar-chamfer.svg, probe.json SHA-256
# 3b953162b66604e1a1f2cf82ab35f8b8eef3d7fc476fdebd20c748a1119fb229.
ADDED = 388.084715566


def inventory(roles, expected):
    need(not roles.keys() & spec.REMOVED, "Retired supports or packing")
    need(roles == expected, "Unclassified or missing physical part")
    need(
        Counter(v for v in roles.values() if v in HARDWARE) == HARDWARE,
        "Collar or leg inventory",
    )


def retained(old, new, name):
    need(
        equivalent(
            old.exportBrepToString().encode(), new.exportBrepToString().encode()
        ),
        "Changed collar or leg " + name,
    )


def pilots(doc):
    path = (
        ROOT
        / "sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review_Pack.zip"
    )
    with ZipFile(path) as archive:
        raw = archive.read(
            "Verification/Maryport_R12_Closed_Perimeters_Fixing_Manifest.json"
        )
    need(
        sha256(raw).hexdigest()
        == "4713c3872ac8f669edc9c033320f4295d76dc9c1b8d368486ac4179375cf027f",
        "Pilot schedule",
    )
    all_rows = interfaces.pilots(json.loads(raw)["joints"])
    kept = [p for p in all_rows if p["joint_id"] not in spec.PILOTS]
    readings = interfaces.entries(doc, kept)
    need(
        len(all_rows) == 126
        and len(kept) == len(readings) == 114
        and all(0 <= v <= 1e-7 for v in readings.values()),
        "Legacy collar pilots",
    )
    return len(readings)


def envelope(x, y, relief=4.8, height=2):
    """Trim a rectangular band with four independent 45 degree half-planes."""
    d = 24.2 + height
    p = V(x, y, 1434 - height)
    ring = Part.makeBox(2 * d, 2 * d, height, p - V(d, d, 0)).cut(
        Part.makeBox(48.4, 48.4, height + 2, p - V(24.2, 24.2, 1))
    )
    for axis in (V(1, 0, 0), V(-1, 0, 0), V(0, 1, 0), V(0, -1, 0)):
        cross = axis.cross(UP) * 35
        o = p + axis * 24.2 - cross
        pts = [o, o + axis * 4, o + axis * 4 + UP * 4, o]
        ring = ring.cut(Part.Face(Part.makePolygon(pts)).extrude(cross * 2))
    if relief:
        ring = ring.cut(
            [Part.makeCylinder(relief, 5, p + V(i * 28, j * 28, -1)) for i, j in SIGNS]
        )
    return ring


def transition(gain, expected, x, y):
    need(
        not gain.isNull() and len(gain.Solids) == 1 and gain.isValid(),
        "Missing shoulder",
    )
    g.fit(gain.BoundBox.ZMin, 1432, "Shoulder start")
    g.fit(gain.BoundBox.ZMax, 1434, "Shoulder end")
    gaps = []
    for u, v in SIGNS:
        p = V(x + 28 * u, y + 28 * v, 1434)
        driver = Part.makeCylinder(4, 45, p, -UP)
        gap = g.gap(gain, driver)
        g.fit(gap, 0.8, "Driver relief")
        g.fit(g.gap(gain, Part.makeCylinder(1.6, 4, p)), 3.2, "Hole setback")
        gaps.append(gap)
    need(
        not gain.cut(expected).Solids and not expected.cut(gain).Solids,
        "Incorrect shoulder section",
    )
    g.fit(gain.Volume, ADDED, "Added volume")
    return min(gaps)


def margins(body, panel, web):
    cheek, grid = g.gap(body, panel), g.gap(body, web)
    g.fit(cheek, 2, "Cheek gap")
    g.fit(grid, 2.25, "Web gap")
    return {"cheek_mm": cheek, "web_mm": grid}


def site(key, before, now, rejected):
    number, joint, _, ref_x, ref_y, hand = spec.SITES[key]
    prefix = "Module_" + key
    name = prefix + "Collar" + number
    old = before[name].Shape
    c = now[name]
    leg, a, b, j, w = [
        now[prefix + k]
        for k in ("Leg" + number, "UpperFormer", "LowerFormer", joint, "Web02_1")
    ]
    x, y, _ = leg.BoundBox.Center
    g.fit(x, ref_x + 47, "Leg X")
    g.fit(y, ref_y + 35 * hand, "Leg Y")
    need(
        len(c.Solids) == 1 and c.isValid() and not old.cut(c).Solids,
        name + " changed original sleeve",
    )
    gain = c.cut(old)
    expected = envelope(x, y)
    radial = transition(gain, expected, x, y)
    native.clear(
        gain, {n: s for n, s in now.items() if n != name}, name + " added stock"
    )
    row = margins(c, j, w)
    for z in (1350, 1362):
        g.square(b, z, 41.2, V(x, y, z))
    for z in (1362, 1438):
        g.square(c, z, 40.4, V(x, y, z))
    g.fit(g.gap(leg, c), 0.2, "Leg to sleeve")
    g.fit(g.gap(leg, b), 0.6, "Leg to lower former")
    g.fit(g.contact(c, b, 1362), 645.12, "Lower bearing")
    g.fit(
        g.contact(c, a, 1438), 66**2 - 40.4**2 - 4 * math.pi * 1.6**2, "Flange bearing"
    )
    # The old cheek wings and their blind pilots are retired.
    for z in (1376, 1394, 1412):
        probe = Part.makeCylinder(0.999, 8.39, V(ref_x + 9, ref_y, z), V(0, -hand, 0))
        g.fit(native.volume(probe, j), probe.Volume, "Retired cheek pilot")
    for u, v in SIGNS:
        p = V(x + 28 * u, y + 28 * v, 1434)
        g.cylinder(c, p, UP, 1.6, 4, "Flange bore")
        g.cylinder(a, p + UP * 4, UP, 1, 9, "Pilot")
        native.clear(Part.makeCylinder(4, 45, p, -UP), now, "Flange driver")
        approach = Part.makeCylinder(4, 39, p - UP * 45, -UP)
        native.clear(
            approach,
            {n: s for n, s in now.items() if n != prefix + "LowerFormer"},
            "Insertion before lower former",
        )
        g.fit(
            native.volume(approach, b), math.pi * 16 * 12, "Blocked after lower former"
        )
    for direction in (V(-1, 0, 0), V(0, hand, 0)):
        for z in (1382, 1412):
            p = V(x, y, z) + direction * 24.2
            g.cylinder(c, p, -direction, 3.1, 4, "Leg bolt")
            native.clear(Part.makeCylinder(4, 45, p, direction), now, "Bolt driver")
    # Exercise the same gauges with damaged solids, never edit the document.
    for case, trial, msg in [
        ("missing shoulder", old.cut(old), "Missing shoulder"),
        ("unrelieved shoulder", envelope(x, y, 0), "Driver relief"),
        ("undersized relief", envelope(x, y, 4.4), "Driver relief"),
        ("short shoulder", envelope(x, y, height=1.7), "Shoulder start"),
    ]:
        reject(lambda trial=trial: transition(trial, expected, x, y), msg)
        rejected.append(key + " " + case)
    p = V(x + 28, y + 28, 1434)
    plug = c.fuse(Part.makeCylinder(1.6, 4, p)).removeSplitter()
    reject(lambda: g.cylinder(plug, p, UP, 1.6, 4, "Flange bore"), "Flange bore")
    rejected.append(key + " plugged flange bore")
    shifted = c.copy()
    shifted.translate(V(0, -hand * 0.5, 0))
    reject(lambda: margins(shifted, j, w), "Cheek gap")
    rejected.append(key + " reduced cheek gap")
    row.update(
        added_mm3=gain.Volume,
        min_driver_clearance_mm=radial,
        flange_bores=4,
        leg_bolts=4,
        blocked_after_lower=4,
    )
    return row


def inspect(doc, reference):
    old, parts = interfaces.physical(reference), interfaces.physical(doc)
    expected = {k: o.Role for k, o in old.items()}
    need(len(expected) == 336, "Original physical inventory")
    if frame_counts(doc) == (674, 398):
        expected.update(
            {r["name"]: "Internal gusset" for r in diamond_sites().values() if not r["existing"]}
        )
        need(len(expected) == 362, "Reinforced frame inventory")
    roles = {k: o.Role for k, o in parts.items()}
    inventory(roles, expected)
    now = {n: o.Shape for n, o in parts.items()}
    for name, role in roles.items():
        if role in HARDWARE:
            need(
                parts[name]
                .getGlobalPlacement()
                .isSame(old[name].getGlobalPlacement(), 1e-7),
                "Hardware placement " + name,
            )
            if role != "Square collar":
                retained(old[name].Shape, now[name], name)
    missing = roles.copy()
    del missing["Module_C1ACollar02"]
    leg = "Module_C2ALeg04"
    displaced = now[leg].copy()
    displaced.translate(V(0, 1, 0))
    rejected = []
    for case, call, msg in (
        (
            "missing square collar",
            lambda: inventory(missing, expected),
            "Unclassified or missing",
        ),
        (
            "additional square collar",
            lambda: inventory({**roles, "NewPart": "Square collar"}, expected),
            "Unclassified or missing",
        ),
        (
            "reintroduced support",
            lambda: inventory(
                {**roles, "Module_C1APerimeter04_1": "Local collar support"}, expected
            ),
            "Retired supports",
        ),
        (
            "displaced leg",
            lambda: retained(old[leg].Shape, displaced, leg),
            "Changed collar or leg",
        ),
    ):
        reject(call, msg)
        rejected.append(case)
    sites = {key: site(key, old, now, rejected) for key in spec.SITES}
    need(len(set(rejected)) == len(rejected) == 16, "Collar defect coverage")
    bearing = support(doc)
    need(bearing == {"legs": 22, "corner_risers": 70}, "Leg or riser bearing")
    return {
        "square": sites,
        "open": 20,
        "bearing": bearing,
        "retained_pilots": pilots(doc),
        "retired_supports": sorted(spec.REMOVED),
        "rejected_controls": rejected,
        "reference_sha256": spec.CANDIDATE,
    }


def check(doc):
    data = spec.MODEL.read_bytes()
    need(sha256(data).hexdigest() == spec.CANDIDATE, "Wrong item 4 reference")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "CollarReference.FCStd"
        path.write_bytes(data)
        ref = App.openDocument(str(path))
        try:
            ref.recompute()
            return inspect(doc, ref)
        finally:
            App.closeDocument(ref.Name)
