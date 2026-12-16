"""Measure both faces of every C1–C3 cheek end seat and both S1 joints.

Use the saved assembly after reopening and recomputation. All lengths in mm.
"""

import FreeCAD as App
import Part
from square_ends import check_stock as s1
from square_ends.check_stock import EPS, need
from western.check_retained import reject

V = App.Vector
GAP = 0.012
LAYERS = {"Upper": 1438, "Lower": 1350}
# Front body ends and setbacks from the independent item 5 plan survey
# (799a138, test_plan_profiles.py). Rear X stations on C1/C2 are retained
# from ApprovedEnds (9d3b80f). The C3 rear datum is in square_ends/verify.py.
DATUM = {
    "C1": ((602.269664, 2833.268523), (40, 69)),
    "C2": ((649.247009, 634.623312), (38, 67)),
    "C3": ((2203.85917652756, 566.7737234257359), (45, 77)),
}
CHEEKS = {"Module_" + c + h + "MatingCheek" for c in DATUM for h in "AB"}
FORMERS = {
    "Module_" + c + h + l + "Former" for c in DATUM for h in "AB" for l in LAYERS
} | s1.FORMERS.keys()


def inventory(roles):
    need(
        {k for k, v in roles.items() if v == "Module mating cheek"} == CHEEKS,
        "Changed cheek inventory",
    )
    need(
        all(roles.get(k) == "Perimeter former" for k in FORMERS),
        "Missing reciprocal former",
    )
    need(all(roles.get(k) == "Seam panel" for k in s1.PANELS), "Missing S1 joint")


def land(faces, origin, normal, across, width, label):
    """Require one full straight-sided rectangular stop, including both skins."""
    centre = origin + across * (width / 2) + V(0, 0, 6)
    found = [f for f in faces if (f.CenterOfMass - centre).Length < EPS]
    need(len(found) == 1, "Missing land " + label)
    f = found[0]
    need(
        isinstance(f.Surface, Part.Plane)
        and (f.normalAt(0, 0) - normal).Length * 12 <= EPS
        and len(f.Edges) == 4
        and all(isinstance(e.Curve, Part.Line) for e in f.Edges),
        "Skew land " + label,
    )
    points = [v.Point for v in f.Vertexes]
    for u in (0, width):
        for h in (0, 12):
            corner = origin + across * u + V(0, 0, h)
            need(
                min((pt - corner).Length for pt in points) <= EPS,
                "Land corner " + label,
            )
    return f


def stations(pair, side):
    front, stops = DATUM[pair]
    if pair == "C3":
        axis = V(0.01596695514965222, 0.9998725200460552, 0)
        rear = (2195.0319339102994, 13.999745040091938)
        back = (23, 47)
    else:
        axis = V(1, 0, 0)
        rear, back = (0, front[1]), (36, 60)
    across = V(-axis.y, axis.x, 0)
    if (side == "A") == (pair == "C1"):
        across = -across
    for i, (layer, z) in enumerate(LAYERS.items()):
        yield layer, "front", V(*front, z) - axis * stops[i], axis, across
        yield layer, "rear", V(*rear, z) + axis * back[i], -axis, across


def check(doc):
    roles = {o.Name: getattr(o, "Role", "") for o in doc.Objects}
    inventory(roles)
    faces = {k: doc.getObject(k).Shape.Faces for k in CHEEKS | FORMERS}
    gaps = {}
    for pair in DATUM:
        for side in "AB":
            prefix = "Module_" + pair + side
            for layer, end, pt, normal, across in stations(pair, side):
                label = pair + side + " " + layer + " " + end
                cheek = land(
                    faces[prefix + "MatingCheek"], pt, normal, across, 12, label
                )
                seat = land(
                    faces[prefix + layer + "Former"],
                    pt + normal * GAP,
                    -normal,
                    across,
                    12 + GAP,
                    label,
                )
                gaps[label] = cheek.distToShape(seat)[0]
                need(abs(gaps[label] - GAP) <= EPS, "Seat gap " + label)
    need(len(gaps) == 24, "Corner seat count")
    # S1 has flush contact. Each layer has a tip and two notch shoulders
    # at each seam. Reuse the approved full-face tests for both components.
    count = 0
    for key in s1.PANELS.keys() | s1.FORMERS.keys():
        planes = s1.reference(key)[2]
        s1.check_planes(doc.getObject(key).Shape, planes)
        if key in s1.FORMERS:
            count += len(planes)
    need(count == 12, "S1 seat count")
    return {
        "cheeks": len(CHEEKS),
        "formers": len(FORMERS),
        "corner_seats": len(gaps),
        "s1_seats": count,
        "gaps_mm": gaps,
        "rejected_controls": controls(doc, roles, faces),
    }


def controls(doc, roles, faces):
    missing = dict(roles)
    del missing["Module_C2BLowerFormer"]
    extra = {**roles, "NewPair": "Module mating cheek"}
    _, _, pt, n, v = next(stations("C3", "A"))
    seat = land(
        faces["Module_C3AUpperFormer"], pt + n * GAP, -n, v, 12 + GAP, "C3A"
    ).copy()
    seat.rotate(seat.CenterOfMass, V(0, 0, 1), 0.3)
    key = "Frame_S1LowerFormer"
    shifted = doc.getObject(key).Shape.copy()
    shifted.translate(V(0.2, 0, 0))
    return [
        reject(lambda: inventory(missing), "Missing reciprocal former"),
        reject(lambda: inventory(extra), "Changed cheek inventory"),
        reject(lambda: land([seat], pt + n * GAP, -n, v, 12 + GAP, "C3A"), "Skew land"),
        reject(
            lambda: s1.check_planes(shifted, s1.reference(key)[2]),
            "Missing square land",
        ),
    ]
