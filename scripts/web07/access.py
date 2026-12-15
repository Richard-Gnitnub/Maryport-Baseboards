"""Measure fixing engagement, access and diamond insertion on the reopened assembly."""

import FreeCAD as App
import Part
from curves.accept import INWARD, PITCH, former, web
from curves.accept_native import face, fixing, tip
from flush.accept import RETIRED
from r15 import acceptance, design, native
from r15.placement_native import access, hits, index
from s1.verify_s1 import _new_access
from web07.limits import AFFECTED, LAYERS, TARGETS, need

V = App.Vector
REAR = "C3-Web02-min"
EPS = native.EPS


def _retained(before, now):
    drivers, screws = access()
    for key in [*RETIRED, "C1-corner-02", "C2-corner-03"]:
        del drivers[key], screws[key]
    # Move only the rear joint with Web 02. Keep both original probes to measure
    # penetration against the original stock, including the pilot in the receiver.
    old_driver, old_screw = drivers[REAR], screws[REAR]
    start = V(2250, 0, 1426.75)
    shift = V(35, 0, 0)
    for register, centre in (
        (drivers, start - V(0, 22.5, 0)),
        (screws, start + V(0, 12.5, 0)),
    ):
        probe = register[REAR].copy()
        need((probe.CenterOfMass - centre).Length < EPS, "Rear reference " + REAR)
        probe.translate(shift)
        register[REAR] = probe
    _new_access(now, drivers, screws)
    need(
        drivers.keys() == screws.keys() and len(drivers) == 394,
        "Retained fixing register",
    )
    native.clear(drivers[REAR], now, REAR + " driver")
    for register, probe, label in (
        (drivers, screws[REAR], "screw vs drivers"),
        (screws, drivers[REAR], "driver vs screws"),
        (screws, screws[REAR], "screw vs screws"),
    ):
        native.clear(
            probe, {k: v for k, v in register.items() if k != REAR}, REAR + " " + label
        )
    receiver = web("C3B02")
    other = {
        n: s for n, s in now.items() if n not in (receiver, "Module_C3BPerimeter03_1")
    }
    native.clear(screws[REAR], other, REAR + " screw")
    need(native.volume(screws[REAR], now[receiver]) > EPS, "Missing receiver " + REAR)

    # Preserve the existing assembly sequence. Where a joined frame already
    # obstructs a tool, its overlap may not increase on any affected component.
    edits = index({n: now[n] for n in AFFECTED})
    for key, driver in drivers.items():
        original = old_driver if key == REAR else driver
        for name in hits(driver, edits):
            need(
                native.volume(driver, now[name])
                <= native.volume(original, before[name]) + EPS,
                "New driver obstruction " + key + " / " + name,
            )
    for key, screw in screws.items():
        original = old_screw if key == REAR else screw
        for name in AFFECTED:
            need(
                abs(
                    native.volume(original, before[name])
                    - native.volume(screw, now[name])
                )
                < EPS,
                "Changed screw engagement " + key + " / " + name,
            )
    moved = {REAR: {"old_entry_mm": list(start), "entry_mm": list(start + shift)}}
    return drivers, screws, moved


def _curved(before, now, drivers, screws):
    need(TARGETS.keys() == INWARD.keys() and len(TARGETS) == 15, "Curved web register")
    axes = {}
    for site, layers in TARGETS.items():
        name = web(site)
        inward = V(*INWARD[site], 0)
        for layer, (_, station, _) in zip(LAYERS, layers, strict=True):
            key = site + layer
            rail = former(site[:3], layer)
            z = 1450 if layer == "Upper" else 1350
            end = (
                V(2285, 684.960978, z)
                if site == "C3B02"
                else tip(before[name], site, z).CenterOfMass
            )
            need(
                (tip(now[name], site, z).CenterOfMass - end).Length < 1e-5,
                "Web tip " + key,
            )
            point = end + inward * station
            p = fixing(now[rail], now[name], point)
            if site in PITCH:
                old = fixing(before[rail], before[name], point)
                need((p - old).Length < 1e-6, "Retained screw axis " + key)
            direction = V(0, 0, 1 if z == 1350 else -1)
            driver = Part.makeCylinder(4, 45, p, -direction)
            screw = Part.makeCylinder(1.75, 26, p, direction)
            native.clear(driver, now, key + " driver")
            native.clear(driver, screws, key + " driver vs screws")
            native.clear(screw, drivers, key + " screw vs drivers")
            native.clear(screw, screws, key + " screw vs screws")
            other = {k: s for k, s in now.items() if k not in (name, rail)}
            native.clear(screw, other, key + " screw")
            need(key not in drivers and key not in screws, "Duplicate screw " + key)
            drivers[key], screws[key] = driver, screw
            axes[key] = {
                "seat_mm": list(p),
                "pilot_xy_mm": [p.x, p.y],
                "screw": (p - end).dot(inward),
                "access": "PASS",
            }
    return axes


def _diamonds(now, drivers, screws):
    plates = {}
    webs = design.webs()
    for site, (x, y, a, b) in design.SITES.items():
        key = "Gusset" + site
        plate = now[key]
        centre = V(x, y, 1350)
        sweep = face(plate, 1356).extrude(V(0, 0, -51))
        native.clear(
            sweep, {n: sh for n, sh in now.items() if n != key}, key + " insertion"
        )
        arms = {site + "-" + arm for arm in acceptance.ARMS}
        native.clear(
            sweep,
            {n: sh for n, sh in screws.items() if n not in arms},
            key + " insertion past screws",
        )
        for arm, (u, v) in acceptance.ARMS.items():
            member = now[webs[b if u else a]]
            p = centre + V(44 * u, 44 * v, 0)
            need(
                native.opening(plate, member, p)
                and native.tongue(member, plate, centre, u, v),
                key + " tongue " + arm,
            )
            native.clear(drivers[site + "-" + arm], now, key + " driver " + arm)
        plates[site] = {code: native.bearing(now[webs[code]], plate) for code in (a, b)}
        need(
            all(
                abs(area - acceptance.seat_area()) < 0.01
                for area in plates[site].values()
            ),
            "Changed bearing " + key,
        )
    need(len(plates) == 3 and len(acceptance.ARMS) == 4, "Diamond register")
    return plates


def check(before, now):
    """Compare Curves and Web 07 name-to-solid dictionaries in assembly coordinates."""
    need(
        before.keys() == now.keys() and len(now) == 341 and "DoorSweep" in now,
        "Layout solids",
    )
    drivers, screws, moved = _retained(before, now)
    retained = len(drivers)
    axes = _curved(before, now, drivers, screws)
    need(
        len(axes) == 30 and drivers.keys() == screws.keys() and len(drivers) == 424,
        "All fixings",
    )
    return {
        "status": "PASS",
        "retained": retained,
        "curved": len(axes),
        "total": len(drivers),
        "moved": moved,
        "axes": axes,
        "plates": _diamonds(now, drivers, screws),
    }
