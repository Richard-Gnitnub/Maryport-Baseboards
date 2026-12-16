"""Assembly-wide clearance between webs and parallel mating faces, in mm.

The plan limits below come from FreeCAD 1.1.4 on the saved and recomputed Web 07
assembly at 1d5e5c1. Only the approved C2A08 position changes (49377e6).
Each record holds the normal of the two broad faces and Xmin, Ymin, Xmax, Ymax.
C3's two mating cheeks are slightly skew. Their bounding rectangles alone
would falsely classify them as parallel to the vertical webs.
"""

from math import dist, isfinite

SOURCE = "9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6"
MINIMUM = 40
TARGET = 50
EPS = 1e-5
X, Y = (1, 0), (0, 1)
SKEW = (0.999872520046, -0.015966955150)
WEB = "Half-lapped grid"
CHEEK = "Module mating cheek"
SEAM = "Seam panel"
MOVED = "Module_C2AWeb08_1"
RETAINED = "Module_C1BWeb09_1"
FIXED = "Module_C2BWeb03_1"
ORIGINAL = (Y, 0, 661.5, 622.500038, 673.5)

WEBS = {
    "Module_C1AWeb01_1": (X, 216.5, 2005.0, 228.5, 2821.118523),
    "Module_C1AWeb02_1": (X, 439.0, 2087.25, 451.0, 2821.118523),
    "Module_C1AWeb06_1": (Y, 0.0, 2221.5, 509.323723, 2233.5),
    "Module_C1AWeb07_1": (Y, 0.0, 2444.0, 543.900054, 2456.0),
    "Module_C1AWeb08_1": (Y, 0.0, 2666.5, 538.026175, 2678.5),
    "Module_C1BWeb01_1": (X, 216.5, 2845.418523, 228.5, 3340.0),
    "Module_C1BWeb02_1": (X, 439.0, 2845.418523, 451.0, 3340.0),
    "Module_C1BWeb03_1": (X, 661.5, 2881.559656, 673.5, 3340.0),
    "Module_C1BWeb04_1": (X, 884.0, 2890.0, 896.0, 3340.0),
    "Module_C1BWeb05_1": (X, 1106.5, 2890.0, 1118.5, 3340.0),
    "Module_C1BWeb09_1": (Y, 0.0, 2889.0, 692.065922, 2901.0),
    "Module_C1BWeb10_1": (Y, 0.0, 3111.5, 1335.0, 3123.5),
    "Module_C2AWeb01_1": (X, 216.5, 646.773312, 228.5, 1335.0),
    "Module_C2AWeb02_1": (X, 439.0, 646.773312, 451.0, 1252.75),
    "Module_C2AWeb08_1": (Y, 0.0, 696.623312, 601.027027, 708.623312),
    "Module_C2AWeb09_1": (Y, 0.0, 884.0, 537.238876, 896.0),
    "Module_C2AWeb10_1": (Y, 0.0, 1106.5, 509.313106, 1118.5),
    "Module_C2BWeb01_1": (X, 216.5, 0.0, 228.5, 622.473312),
    "Module_C2BWeb02_1": (X, 439.0, 0.0, 451.0, 622.473312),
    "Module_C2BWeb03_1": (X, 661.5, 0.0, 673.5, 608.944398),
    "Module_C2BWeb04_1": (X, 884.0, 0.0, 896.0, 459.290367),
    "Module_C2BWeb05_1": (X, 1106.5, 0.0, 1118.5, 438.005052),
    "Module_C2BWeb06_1": (Y, 0.0, 216.5, 1335.0, 228.5),
    "Module_C2BWeb07_1": (Y, 0.0, 439.0, 925.995896, 451.0),
    "Module_C3AWeb01_1": (X, 1994.0, 0.0, 2006.0, 447.868712),
    "Module_C3AWeb04_1": (Y, 1750.0, 244.0, 2186.553257, 256.0),
    "Module_C3AWeb05_1": (Y, 2130.245736, 494.0, 2190.545505, 506.0),
    "Module_C3BWeb02_1": (X, 2279.0, 0.0, 2291.0, 684.960978),
    "Module_C3BWeb03_1": (X, 2494.0, 0.0, 2506.0, 1000.0),
    "Module_C3BWeb04_1": (Y, 2211.047983, 244.0, 2750.0, 256.0),
    "Module_C3BWeb05_1": (Y, 2215.040231, 494.0, 2750.0, 506.0),
    "Module_C3BWeb06_1": (Y, 2302.130128, 744.0, 2750.0, 756.0),
    "Frame_S1Web01": (X, 245.564037, 1335.0, 257.564037, 2005.0),
    "Frame_S1Web02": (Y, 0.0, 1552.333333, 479.596596, 1564.333333),
    "Frame_S1Web03": (Y, 0.0, 1775.666667, 479.596528, 1787.666667),
    "Frame_S3Web01": (X, 1536.5, 0.0, 1548.5, 450.0),
    "Frame_S3Web02": (Y, 1335.0, 219.0, 1750.0, 231.0),
    "Frame_S4Web01": (X, 2519.0, 1000.0, 2531.0, 1670.0),
    "Frame_S4Web02": (Y, 2300.0, 1217.333333, 2750.0, 1229.333333),
    "Frame_S4Web03": (Y, 2300.0, 1440.666667, 2750.0, 1452.666667),
    "Frame_S5Web01": (X, 2519.0, 1670.0, 2531.0, 2340.0),
    "Frame_S5Web02": (Y, 2300.0, 1887.333333, 2750.0, 1899.333333),
    "Frame_S5Web03": (Y, 2300.0, 2110.666667, 2750.0, 2122.666667),
    "Frame_S6Web01": (Y, 1335.0, 3109.0, 1517.75, 3121.0),
    "Frame_C4Web01": (X, 2519.0, 2340.0, 2531.0, 3221.338904),
    "Frame_C4Web02": (Y, 2357.272481, 2584.0, 2750.0, 2596.0),
    "Frame_C4Web03": (Y, 2455.58739, 2834.0, 2750.0, 2846.0),
    "Frame_C4Web04": (Y, 2489.067837, 3084.0, 2750.0, 3096.0),
}

CHEEKS = {
    "Module_C1AMatingCheek": (Y, 14.0, 2821.268523, 602.269664, 2833.268523),
    "Module_C1BMatingCheek": (Y, 14.0, 2833.268523, 602.269664, 2845.268523),
    "Module_C2AMatingCheek": (Y, 14.0, 634.623312, 649.247009, 646.623312),
    "Module_C2BMatingCheek": (Y, 14.0, 622.623312, 649.247009, 634.623312),
    "Module_C3AMatingCheek": (SKEW, 2183.033464, 13.999745, 2203.859177, 566.965327),
    "Module_C3BMatingCheek": (SKEW, 2195.031934, 13.808142, 2215.857647, 566.773723),
}

SEAMS = {
    "Module_C1AJoinC1_S1_1": (Y, 0.0, 2005.0, 503.128073, 2017.0),
    "Module_C1BJoinS6_C1_1": (X, 1323.0, 2890.0, 1335.0, 3340.0),
    "Module_C2AJoinS1_C2_1": (Y, 0.0, 1323.0, 503.128045, 1335.0),
    "Module_C2BJoinC2_S3_1": (X, 1323.0, 0.0, 1335.0, 450.0),
    "Module_C3AJoinS3_C3_1": (X, 1750.0, 0.0, 1762.0, 450.0),
    "Module_C3BJoinC3_S4_1": (Y, 2300.0, 988.0, 2750.0, 1000.0),
    "Frame_S1JoinC1_S1": (Y, 0.0, 1993.0, 503.128073, 2005.0),
    "Frame_S1JoinS1_C2": (Y, 0.0, 1335.0, 503.128045, 1347.0),
    "Frame_S3JoinC2_S3": (X, 1335.0, 0.0, 1347.0, 450.0),
    "Frame_S3JoinS3_C3": (X, 1738.0, 0.0, 1750.0, 450.0),
    "Frame_S4JoinC3_S4": (Y, 2300.0, 1000.0, 2750.0, 1012.0),
    "Frame_S4JoinS4_S5": (Y, 2300.0, 1658.0, 2750.0, 1670.0),
    "Frame_S5JoinS4_S5": (Y, 2300.0, 1670.0, 2750.0, 1682.0),
    "Frame_S5JoinS5_C4": (Y, 2300.0, 2328.0, 2750.0, 2340.0),
    "Frame_S6JoinS6_C1": (X, 1335.0, 2890.0, 1347.0, 3340.0),
    "Frame_C4JoinS5_C4": (Y, 2300.0, 2340.0, 2750.0, 2352.0),
}

REFERENCE = WEBS | CHEEKS | SEAMS
ROLES = (
    dict.fromkeys(WEBS, WEB) | dict.fromkeys(CHEEKS, CHEEK) | dict.fromkeys(SEAMS, SEAM)
)
CONTROLS = ("missing web", "skewed solid", "reverted Web 08", "poisoned report")


def _need(ok, reason):
    if not ok:
        raise ValueError(reason)


def grade(mm):
    """Apply the hard minimum to the unrounded material gap."""
    _need(type(mm) in (float, int) and isfinite(mm), "Invalid gap")
    _need(mm >= MINIMUM, "Below 40 mm")
    return "below target" if mm < TARGET else "at or above target"


def gap(web, panel):
    """Signed distance across broad faces. End-on joints and corners have no parallel span."""
    (i, j), x, y, u, v = web
    (k, l), a, b, c, d = panel
    if abs(i * l - j * k) > 1e-7:
        return None
    # Every web in the locked assembly lies on X or Y. The normal of
    # each broad face and its stock thickness are checked independently.
    if abs(i) > 0.5:
        overlap = min(v, d) - max(y, b)
        separation = max(x - c, a - u)
    else:
        overlap = min(u, c) - max(x, a)
        separation = max(y - d, b - v)
    return separation if overlap > 1e-7 else None


def survey(profiles):
    """Examine the full Cartesian product, retaining each facing pair once."""
    _need(profiles.keys() == REFERENCE.keys(), "Web or cheek inventory")
    gaps, local, below = {}, {}, {}
    for web in WEBS:
        for panel in (*CHEEKS, *SEAMS):
            mm = gap(profiles[web], profiles[panel])
            if mm is None:
                continue
            key = web + " / " + panel
            _need(isfinite(mm) and mm >= MINIMUM, f"Below 40 mm {key} ({mm:.6f})")
            gaps[key] = round(mm, 6)
            if panel.startswith(web.partition("Web")[0]):
                local[key] = gaps[key]
            if grade(gaps[key]) == "below target":
                below[key] = gaps[key]
    for name, (normal, *bounds) in REFERENCE.items():
        axis, *actual = profiles[name]
        _need(dist(axis, normal) < 1e-7 and dist(actual, bounds) < EPS, "Datum " + name)
    _need(len(gaps) == 204 and len(local) == 47, "Parallel coverage")
    _need(
        below.keys() == {RETAINED + " / Module_C1BMatingCheek"},
        "Unexpected target shortfall",
    )
    return {
        "status": "PASS",
        "source_sha256": SOURCE,
        "minimum_mm": MINIMUM,
        "target_mm": TARGET,
        "webs": len(WEBS),
        "cheeks": len(CHEEKS),
        "seam_panels": len(SEAMS),
        "combinations": len(WEBS) * (len(CHEEKS) + len(SEAMS)),
        "parallel_overlaps": len(gaps),
        "same_frame": len(local),
        "smallest_gap_mm": min(gaps.values()),
        "gaps_mm": gaps,
        "same_frame_mm": local,
        "below_target_mm": below,
    }


def validate(report):
    """Reconcile the serialised evidence with all approved positions and the native controls."""
    expected = survey(REFERENCE)
    expected["controls"] = list(CONTROLS)
    _need(report.keys() == expected.keys(), "Missing spacing evidence")
    for key, wanted in expected.items():
        found = report[key]
        if isinstance(wanted, dict):
            _need(
                isinstance(found, dict) and found.keys() == wanted.keys(),
                "Missing pairs " + key,
            )
            for name, mm in wanted.items():
                _need(
                    grade(found[name]) == grade(mm) and abs(found[name] - mm) < EPS,
                    "Gap evidence " + name,
                )
        else:
            _need(found == wanted, "Spacing evidence " + key)


def _measure(name, shape):
    """Read the outward normals of the largest opposite vertical planes, including skew."""
    import Part

    _need(
        not shape.isNull() and len(shape.Solids) == 1 and shape.isValid(),
        "Solid " + name,
    )
    sides = sorted(
        (
            f
            for f in shape.Faces
            if isinstance(f.Surface, Part.Plane) and abs(f.Surface.Axis.z) < 1e-7
        ),
        key=lambda f: f.Area,
        reverse=True,
    )
    _need(len(sides) >= 2, "Broad faces " + name)
    left, right = sides[:2]
    n = left.normalAt(0, 0)
    width = (left.CenterOfMass - right.CenterOfMass).dot(n)
    b = shape.BoundBox
    _need(
        (n + right.normalAt(0, 0)).Length < 1e-7
        and abs(width - 12) < EPS
        and abs(b.ZMin - 1350) < EPS
        and abs(b.ZMax - 1450) < EPS,
        "Stock " + name,
    )
    if (n.x if abs(n.x) > 0.5 else n.y) < 0:
        n = -n
    return ((n.x, n.y), b.XMin, b.YMin, b.XMax, b.YMax)


def _objects(doc):
    items = {}
    for obj in doc.Objects:
        role = getattr(obj, "Role", None)
        if obj.Name not in ROLES and role not in (WEB, CHEEK, SEAM):
            continue
        _need(
            obj.Name not in items
            and ROLES.get(obj.Name) == role
            and obj.TypeId == "Part::Feature",
            "Role " + obj.Name,
        )
        _need(
            obj.Placement.isSame(obj.getGlobalPlacement(), 1e-7), "Parent " + obj.Name
        )
        items[obj.Name] = obj
    _need(items.keys() == ROLES.keys(), "Web or cheek inventory")
    return items


def check(doc):
    """Measure the opened assembly. Destructive controls operate only on copies."""
    import FreeCAD as App

    objects = _objects(doc)
    profiles = {name: _measure(name, obj.Shape) for name, obj in objects.items()}
    report = survey(profiles)
    rejected = []

    def reject(label, prefix, function, data):
        try:
            function(data)
        except ValueError as error:
            _need(str(error).startswith(prefix), "Wrong rejection " + str(error))
            rejected.append(label)
        else:
            raise ValueError("Accepted " + label)

    reject(
        "missing web",
        "Web or cheek inventory",
        survey,
        {key: row for key, row in profiles.items() if key != FIXED},
    )
    skew = objects[FIXED].Shape.copy()
    skew.rotate(skew.BoundBox.Center, App.Vector(0, 0, 1), 0.1)
    reject(
        "skewed solid",
        "Datum " + FIXED,
        survey,
        {**profiles, FIXED: _measure(FIXED, skew)},
    )
    reject(
        "reverted Web 08", "Below 40 mm " + MOVED, survey, {**profiles, MOVED: ORIGINAL}
    )
    poisoned = {**report["gaps_mm"], RETAINED + " / Module_C1BMatingCheek": TARGET}
    reject(
        "poisoned report",
        "Gap evidence",
        validate,
        {**report, "gaps_mm": poisoned, "controls": list(CONTROLS)},
    )
    report["controls"] = rejected
    validate(report)
    return report
