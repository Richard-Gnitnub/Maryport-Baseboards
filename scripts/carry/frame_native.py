"""Reconstruct the selected diamond cuts on a detached copy of the clean frame."""

import math

import FreeCAD as App
import Part
from carry.register import parent_seats
from flush.accept import RETIRED
from r13.profile_checks import same_brep
from r14.plan import require, stock
from r15 import acceptance, crossings, geometry, native
from r15.placement_native import hits, index
from square_collar.criteria import FIXINGS

V = App.Vector
UP = V(0, 0, 1)
# Historical station order. Keep the excluded crossing in this list so that
# neither filtering nor a different register order renumbers subsequent plates.
ORDER = """
01D-04/04B-03 01D-04/05D-09 01D-04/03D-06 07D-12/07A-01 07D-05/07A-01
01C-04/07A-01 01C-06/07A-01 01C-07/07A-01 03D-02/03D-07 03D-02/04D-07
01A-06/07A-03 01A-06/08D-02 01A-07/07A-03 01A-07/08D-02 02A-03/07A-03
02A-03/08D-02 01C-03/07A-03 03C-01/07A-03 02C-10/03C-02 01D-02/05D-10
01D-02/04D-06 01D-02/02C-09 09B-02/03C-08 03D-04/01C-02 03D-04/09B-03
07D-08/03C-05 04D-02/02C-01 04D-02/02C-02 04D-05/02C-05 04D-05/02C-06
""".split()  # noqa: SIM905
SITES = {k: f"{i:02}" for i, k in enumerate(ORDER, 1) if i != 16}


def _register(doc, refs):
    require(len(SITES) == 29 and set(refs) == set(SITES), "Diamond station selection")
    grid = {r["id"]: r for r in crossings.inventory()}
    plate_ids = {
        o.Name for o in doc.Objects if getattr(o, "Role", None) == "Internal gusset"
    }
    expected = {}
    for pair, number in SITES.items():
        site = grid[pair]
        module = site["module"]
        name = (
            "Gusset" + module
            if site["installed"]
            else "Trial_" + module + "_" + pair.replace("-", "_").replace("/", "_")
        )
        pos = [site["x"], site["y"], 1350]
        ref = refs[pair]
        require(
            ref.get("name") == name
            and name in plate_ids
            and len(ref.get("assembly", [])) == 3
            and math.dist(ref["assembly"], pos) < 1e-6,
            "Wrong diamond register " + pair,
        )
        obj = doc.getObject(name)
        require(
            getattr(obj, "StationNumber", None) == number
            and getattr(obj, "Site", None) == module
            and getattr(obj, "WebPair", "").replace(" ", "") == pair,
            "Wrong installed diamond " + pair,
        )
        expected[pair] = (name, V(*pos), site["installed"])
    require(plate_ids == {row[0] for row in expected.values()}, "Unexpected diamond")
    return expected


def _same(expected, actual, name):
    if not same_brep(
        expected.cleaned().exportBrepToString(),
        actual.cleaned().exportBrepToString(),
    ):
        native.compare(expected, actual, name)


def _rebuild(doc, base, register, webs):
    added = {name for name, _, installed in register.values() if not installed}
    previous = {o.Name for o in base.Objects}
    require(
        {o.Name for o in doc.Objects} == previous | added | {"Trial29"}
        and len(added) == 26
        and {o.Name for o in doc.Trial29.Group} == added,
        "Changed frame inventory",
    )
    shapes = {name: base.getObject(name).Shape.copy() for name in webs.values()}
    changed = set()
    cuts = 0
    for pair, (_, centre, installed) in register.items():
        if installed:
            continue
        for axis, key in enumerate(pair.split("/")):
            name = webs[key]
            old = shapes[name]
            shapes[name] = geometry.web(old, centre, axis == 0)
            require(
                abs(old.Volume - shapes[name].Volume - acceptance.web_volume()) < 0.001,
                "Invalid cut " + pair,
            )
            changed.add(name)
            cuts += 1
    require(cuts == 52 and len(changed) == 36, "Changed cut inventory")
    # Rebuilding from the three-plate source excludes orphan seats and pilot
    # holes at station 16 even though both of its webs still carry other plates.
    for old in base.Objects:
        obj = doc.getObject(old.Name)
        require(old.TypeId == obj.TypeId, "Changed type " + old.Name)
        if old.TypeId == "Part::Feature":
            require(
                old.Role == obj.Role
                and old.getGlobalPlacement().isSame(obj.getGlobalPlacement(), 1e-7),
                "Changed part " + old.Name,
            )
            _same(
                shapes[old.Name] if old.Name in changed else old.Shape,
                obj.Shape,
                old.Name,
            )
    return cuts


def _existing_access():
    """Apply the approved S1, corner and rear-axis changes to the original schedule."""
    drivers, screws = native.register()
    for key in [*RETIRED, "C1-corner-02", "C2-corner-03", *sorted(FIXINGS)]:
        del drivers[key], screws[key]
    for key, offset in [
        ("C3-Web02-min", V(35, 0, 0)),
        ("C2-Web08-min", V(0, 35.123312, 0)),
    ]:
        for gauges in (drivers, screws):
            gauges[key].translate(offset)
    for key, coords in parent_seats().items():
        p = V(*coords)
        axis = UP if key.endswith("Lower") else -UP
        drivers[key] = Part.makeCylinder(4, 45, p, -axis)
        screws[key] = Part.makeCylinder(1.75, 26, p, axis)
    require(
        drivers.keys() == screws.keys() and len(drivers) == 408,
        "Retained access inventory",
    )
    return index(drivers), index(screws)


def check(doc, base, refs):
    require(
        len(base.Objects) == 647
        and len(doc.Objects) == 674
        and all("Invalid" not in o.State for d in (doc, base) for o in d.Objects),
        "Invalid diamond frame",
    )
    register = _register(doc, refs)
    webs = {
        k: r["cad_object"]
        for k, r in stock().items()
        if r["role"] == "Half-lapped grid"
    }
    require(
        len(webs) == 48
        and set(webs.values())
        == {
            o.Name
            for o in doc.Objects
            if getattr(o, "Role", None) == "Half-lapped grid"
        },
        "Changed grid inventory",
    )
    cuts = _rebuild(doc, base, register, webs)
    solids = native.solids(doc)
    require(len(solids) == 363, "Incomplete physical assembly")
    prototype = geometry.plate()
    require(
        abs(prototype.Volume - acceptance.plate_volume()) < native.EPS, "Diamond volume"
    )
    gauges = {
        pair + arm: centre + V(44 * u, 44 * v, 0)
        for pair, (_, centre, _) in register.items()
        for arm, (u, v) in acceptance.ARMS.items()
    }
    screws = {key: Part.makeCylinder(1.75, 20, p) for key, p in gauges.items()}
    require(len(screws) == 116, "Missing diamond fixing")
    access, retained = _existing_access()
    rows = {}
    for pair, (name, centre, _) in register.items():
        plate = solids[name]
        expected = prototype.copy()
        expected.translate(centre)
        _same(expected, plate, name)
        others = index({n: s for n, s in solids.items() if n != name})
        require(not hits(plate, others), "Diamond clash " + pair)
        top = [
            f
            for f in plate.Faces
            if abs(f.CenterOfMass.z - 1356) < 1e-6 and f.BoundBox.ZLength < 1e-6
        ]
        require(len(top) == 1, "Diamond seating face " + pair)
        sweep = top[0].extrude(V(0, 0, -51))
        nearby = index({k: s for k, s in screws.items() if k[:-1] != pair})
        require(
            not hits(sweep, others)
            and not hits(sweep, nearby)
            and not hits(sweep, retained)
            and not hits(plate, access),
            "Blocked insertion " + pair,
        )
        arms = {}
        for arm, (u, v) in acceptance.ARMS.items():
            key = pair + arm
            member = webs[pair.split("/")[1 if u else 0]]
            p = gauges[key]
            driver = Part.makeCylinder(4, 45, p, -UP)
            require(native.opening(plate, solids[member], p), "Diamond pilot " + key)
            require(
                not hits(driver, others)
                and not hits(driver, nearby)
                and not hits(driver, retained)
                and not hits(screws[key], access)
                and not hits(screws[key], retained)
                and not hits(screws[key], nearby)
                and hits(screws[key], others) == [member],
                "Diamond fixing clearance " + key,
            )
            arms[arm] = list(p)
        rows[pair] = {"station": SITES[pair], "name": name, "axes": arms}
    return {
        "sites": len(rows),
        "additional_cuts": cuts,
        "changed_webs": 36,
        "fixings": len(screws),
        "retained_access": len(access),
        "rows": rows,
    }
