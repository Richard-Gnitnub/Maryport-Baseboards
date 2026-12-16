"""Independent assembly access probes for item 4, in assembly millimetres."""

import itertools
import math

import FreeCAD as App
import Part
from flush.accept import RETIRED
from r15 import native
from r15.placement_native import access, index
from s1.verify_s1 import _new_access
from square_collar.criteria import FIXINGS, PARTS, REMOVED, SITES
from web07 import access as drivers07
from web07.limits import need

V = App.Vector
EPS = native.EPS


def _retained(before, now):
    drivers, screws = access()
    need(len(FIXINGS) == 4 and FIXINGS <= drivers.keys(), "Retired support fixings")
    for name in [*RETIRED, "C1-corner-02", "C2-corner-03", *sorted(FIXINGS)]:
        del drivers[name], screws[name]
    # The original library predates the approved Web 07 and Web 08 moves.
    # Restore both rear axes to their positions in the item 3a assembly.
    for name, origin, axis, shift in (
        ("C3-Web02-min", V(2250, 0, 1426.75), V(0, 1, 0), V(35, 0, 0)),
        ("C2-Web08-min", V(0, 667.5, 1426.75), V(1, 0, 0), V(0, 35.123312, 0)),
    ):
        for group, distance in ((drivers, -22.5), (screws, 12.5)):
            gauge = group[name]
            need(
                (gauge.CenterOfMass - origin - axis * distance).Length < EPS,
                "Rear gauge " + name,
            )
            gauge.translate(shift)
    _new_access(now, drivers, screws)
    need(drivers.keys() == screws.keys() and len(drivers) == 390, "Retained fixings")
    # Some old drivers require the original bare-frame assembly sequence.
    # Reject new or increased obstructions, and any change in engagement.
    # Include both bounding boxes so withdrawn stock cannot mask a lost screw.
    changed = index({name: now[name] for name in sorted(PARTS)})
    old_boxes = {name: before[name].BoundBox for name in PARTS}
    for name, driver in drivers.items():
        screw = screws[name]
        dbox, sbox = driver.BoundBox, screw.BoundBox
        for key, box, part in changed:
            if dbox.intersect(box):
                need(
                    native.volume(driver, part)
                    <= native.volume(driver, before[key]) + EPS,
                    "Driver obstruction " + name + " / " + key,
                )
            if sbox.intersect(box) or sbox.intersect(old_boxes[key]):
                need(
                    abs(native.volume(screw, part) - native.volume(screw, before[key]))
                    < EPS,
                    "Changed engagement " + name + " / " + key,
                )
    return drivers, screws


def _gauges(before):
    up = V(0, 0, 1)
    for module, (number, _, _, ref_x, y, sign) in SITES.items():
        prefix = "Module_" + module
        # Preserve the exact native extrusion datum behind the rounded station.
        x = before[prefix + "Leg" + number].BoundBox.Center.x - 49.9
        need(abs(x - ref_x) < 1e-6, "Leg datum " + module)
        for u, v in itertools.product((19, 75), (7, 63)):
            p = V(x + u, y + sign * v, 1434)
            # These are hole gauges. No fastener or head size is inferred.
            path = Part.makeCompound(
                [Part.makeCylinder(1.6, 4, p), Part.makeCylinder(1, 9, p + up * 4)]
            )
            yield f"{module} flange {u}/{v}", p, -up, path, prefix + "LowerFormer"
        for u, v, direction in ((22.8, 35, V(-1, 0, 0)), (47, 59.2, V(0, sign, 0))):
            for z in (1382, 1412):
                p = V(x + u, y + sign * v, z)
                yield (
                    f"{module} leg {u}/{z}",
                    p,
                    direction,
                    Part.makeCylinder(3.1, 4, p, -direction),
                    None,
                )


def _collars(before, now, drivers, screws):
    gauges = list(_gauges(before))
    paths = {label: path for label, _, _, path, _ in gauges}
    need(len(paths) == len(gauges) == 16, "Square collar access inventory")
    flange = blocked = legs = 0
    for label, p, direction, path, lower in gauges:
        native.clear(path, now, label + " fixing path")
        native.clear(path, screws, label + " vs retained screws")
        native.clear(path, drivers, label + " vs retained drivers")
        other = {k: v for k, v in paths.items() if k != label}
        native.clear(path, other, label + " vs collar paths")
        tool = Part.makeCylinder(4, 45, p, direction)
        native.clear(tool, now, label + " driver")
        native.clear(tool, screws, label + " driver vs screws")
        native.clear(tool, other, label + " driver vs collar paths")
        if lower is None:
            # The actual seated extrusion is included in now.
            legs += 1
            continue
        flange += 1
        # The local 45 mm gauge ends at Z1389, above the lower former.
        # Continue its straight insertion path to Z1350 to check assembly order.
        approach = Part.makeCylinder(4, 39, p + direction * 45, direction)
        native.clear(
            approach, {k: v for k, v in now.items() if k != lower}, label + " before B"
        )
        native.clear(approach, screws, label + " insertion vs screws")
        native.clear(approach, other, label + " insertion vs collar paths")
        need(
            abs(native.volume(approach, now[lower]) - math.pi * 16 * 12) < EPS,
            label + " expected blockage by B",
        )
        blocked += 1
    need(flange == blocked == legs == 8, "Incomplete tool sequence")
    return {"flange_drivers": flange, "blocked_after_B": blocked, "leg_drivers": legs}


def check(before, now):
    """Check dictionaries from r15.native.solids on the reopened parent and trial."""
    need(
        len(before) == 341
        and len(now) == 337
        and before.keys() - REMOVED == now.keys()
        and PARTS <= now.keys()
        and "DoorSweep" in now,
        "Assembly inventory",
    )
    drivers, screws = _retained(before, now)
    retained = len(drivers)
    axes = drivers07._curved(before, now, drivers, screws)
    need(
        len(axes) == 30 and drivers.keys() == screws.keys() and len(drivers) == 420,
        "Item 4 fixing inventory",
    )
    plates = drivers07._diamonds(now, drivers, screws)
    return {
        "status": "PASS",
        "retained": retained,
        "curved": len(axes),
        "total": len(drivers),
        "diamonds": len(plates),
        "arms": 4 * len(plates),
        "axes": axes,
        **_collars(before, now, drivers, screws),
    }
