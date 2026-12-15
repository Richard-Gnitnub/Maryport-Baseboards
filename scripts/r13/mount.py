"""R13 review geometry for the eight lift-out bearing mounts, in millimetres.

FreeCAD functions use the assembly frame. Positive distance runs from each
header face into the opening. All fasteners are provisional fit envelopes.
"""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import zipfile

PACK = Path(__file__).resolve().parents[2] / "sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review_Pack.zip"
FIXINGS = "Verification/Maryport_R12_Closed_Perimeters_Fixing_Manifest.json"
GROUP = "R13BearingMounts"
REAR = ("Frame_S6Collar01", "Frame_S6Leg01", "Frame_C4Collar02", "Frame_C4Leg02")
LENGTH_EPS = 1e-5
VOLUME_EPS = 1e-4


def sites():
    """Read the independently locked R12 axes without executing any archive code."""
    with zipfile.ZipFile(PACK) as archive:
        raw = archive.read(FIXINGS)
    if hashlib.sha256(raw).hexdigest() != "4713c3872ac8f669edc9c033320f4295d76dc9c1b8d368486ac4179375cf027f":
        raise ValueError("R12 lift-out fixing source changed")
    return json.loads(raw)["liftout_mount_bores"]


@dataclass(frozen=True)
class Envelope:
    start: float
    end: float
    od: float
    id: float = 0.


def envelopes():
    """Nominal candidate. The adhesive layer ends at the header face."""
    items = {}
    for index in range(1, 9):
        items[f"R13Stud{index:02d}"] = Envelope(-11, 13, 5)
        items[f"R13Bond{index:02d}"] = Envelope(-11, 0, 5.5, 5)
        items[f"R13Nut{index:02d}"] = Envelope(6, 11.5, 11, 5)
    return items


def check_envelopes(items):
    """Independent fit limits for the proposed R13 arrangement."""
    expected = {f"R13{kind}{i:02d}" for i in range(1, 9) for kind in ("Stud", "Bond", "Nut")}
    if set(items) != expected:
        raise ValueError(f"Wrong mount inventory {sorted(set(items) ^ expected)}")
    for i in range(1, 9):
        stud = items[f"R13Stud{i:02d}"]
        bond = items[f"R13Bond{i:02d}"]
        nut = items[f"R13Nut{i:02d}"]
        # Require 1 mm rear clearance, a 24 mm stud and 1.5 mm front projection.
        limits = {
            "Stud": (12 + stud.start - 1, stud.end - stud.start - 24, stud.od - 5, stud.id),
            "Bond": (bond.start - stud.start, bond.end, bond.od - 5.5, bond.id - stud.od),
            "Nut": (nut.start - 6, stud.end - nut.end - 1.5, nut.od - 11, nut.id - stud.od),
        }
        for kind, residuals in limits.items():
            if not all(abs(delta) <= LENGTH_EPS for delta in residuals):
                raise ValueError(f"R13{kind}{i:02d} outside provisional mount limits")


def apply(doc):
    """Add distinct solids to the candidate. Never change the existing holes."""
    import FreeCAD as App
    import Part

    items = envelopes()
    check_envelopes(items)
    axes = sites()
    if doc.getObject(GROUP) or any(doc.getObject(name) for name in items):
        raise ValueError("Existing R13 bearing mounts")
    group = doc.addObject("App::DocumentObjectGroup", GROUP)
    group.Label = "R13 • Provisional bearing mounts • Fit only"
    for name, item in items.items():
        row = axes[int(name[-2:]) - 1]
        direction = App.Vector(*row["axis"])
        start = App.Vector(*row["centre"]) + direction * item.start
        height = item.end - item.start
        shape = Part.makeCylinder(item.od / 2, height, start, direction)
        if item.id:
            shape = shape.cut(Part.makeCylinder(item.id / 2, height, start, direction))
        obj = doc.addObject("Part::Feature", name)
        group.addObject(obj)
        kind = name[3:-2].lower()
        obj.addProperty("App::PropertyString", "Role", "Mount")
        obj.Role = f"Provisional {kind}"
        obj.Label = f"{row['bearing']} {name[-2:]} • {obj.Role} envelope"
        obj.Shape = shape
    doc.recompute()
    return {"group": GROUP, "solids_added": len(items), "hardware_approval": "BLOCKED"}


def _measure(name, shape, point, axis):
    """Read native cylinder faces, axial end planes and volume after recomputation."""
    import Part

    if not shape.isValid() or len(shape.Solids) != 1:
        raise ValueError(f"{name} invalid solid")
    radii, ends = [], []
    for face in shape.Faces:
        surface = face.Surface
        if isinstance(surface, Part.Cylinder):
            if (surface.Center - point).cross(axis).Length > LENGTH_EPS:
                raise ValueError(f"{name} off centre")
            radii.append(surface.Radius)
        elif isinstance(surface, Part.Plane):
            ends.append((surface.Position - point).dot(axis))
        else:
            raise ValueError(f"{name} non-cylindrical feature")
        if surface.Axis.cross(axis).Length > LENGTH_EPS:
            raise ValueError(f"{name} off axis")
    if len(ends) != 2 or len(radii) not in (1, 2):
        raise ValueError(f"{name} incomplete section")
    inner, outer = sorted(radii if len(radii) == 2 else [0., *radii])
    volume = math.pi * (outer ** 2 - inner ** 2) * (max(ends) - min(ends))
    if abs(shape.Volume - volume) > VOLUME_EPS:
        raise ValueError(f"{name} incomplete cylinder")
    return Envelope(min(ends), max(ends), 2 * outer, 2 * inner)


def _clear(name, shape, solids, ignore=()):
    """Reject solid penetration. Broad phase rejects disjoint boxes only."""
    bounds = shape.BoundBox
    for other, solid in solids.items():
        if other in ignore or not bounds.intersect(solid.BoundBox):
            continue
        overlap = shape.common(solid).Volume
        if overlap > VOLUME_EPS:
            raise ValueError(f"{name} intersects {other} by {overlap:.6f} mm³")


def _inspect_site(i, site, solids):
    import FreeCAD as App
    import Part

    point, axis = App.Vector(*site["centre"]), App.Vector(*site["axis"])
    stud, nut = f"R13Stud{i:02d}", f"R13Nut{i:02d}"
    # The R12 rear obstruction must still be present, with the legacy clash
    # reproducible on this exact geometry. Probe a 5 mm projection past the rear.
    rear = REAR[(i - 1) // 2]
    legacy = Part.makeCylinder(2.5, 5, point - axis * 12, -axis)
    clash = legacy.common(solids[rear]).Volume
    if clash <= VOLUME_EPS:
        raise ValueError(f"{stud} lost the R12 obstruction witness at {rear}")
    gap = solids[stud].distToShape(solids[rear])[0]
    if gap < 1 - LENGTH_EPS:
        raise ValueError(f"{stud} insufficient rear clearance to {rear}")
    for key, direction, length, radius in (("header", -axis, 12, 2.9), ("bearing", axis, 6, 5.5)):
        # Require the complete bore and continuous wall. On the bearing the
        # checked annulus covers the full provisional nut seating diameter.
        part = solids[site[key]]
        bore = Part.makeCylinder(2.75, length, point, direction)
        outside = Part.makeCylinder(radius, length, point, direction)
        wall = math.pi * (radius ** 2 - 2.75 ** 2) * length
        if (bore.common(part).Volume > VOLUME_EPS
                or abs(outside.common(part).Volume - wall) > VOLUME_EPS):
            raise ValueError(f"{stud} {key} bore or wall changed")
    walls = [f for f in solids[site["header"]].Faces
             if isinstance(f.Surface, Part.Cylinder) and f.Surface.Axis.cross(axis).Length <= LENGTH_EPS]
    mounts = [f for f in walls if abs(f.Surface.Radius - 2.75) <= LENGTH_EPS
              and (f.Surface.Center - point).cross(axis).Length <= LENGTH_EPS]
    pilots = [f for f in walls if abs(f.Surface.Radius - 1) <= LENGTH_EPS]
    if not mounts or not pilots:
        raise ValueError(f"{stud} missing mount or pilot wall")
    ligament = min(m.distToShape(p)[0] for m in mounts for p in pilots)
    # Full socket approach volume includes the nut, its removal path and the
    # threaded tip. All other fasteners and the installed lift-out remain.
    socket = Part.makeCylinder(8, 45, point + axis * 6, axis)
    _clear(f"Socket{i:02d}", socket, solids, (stud, nut))
    return {"mount": i, "header": site["header"], "bearing": site["bearing"],
            "obstruction": rear, "legacy_interference_mm3": round(clash, 6),
            "stud_to_obstruction_mm": round(gap, 6), "nearest_pilot_wall_mm": round(ligament, 6)}


def _inspect(doc, solids):
    import FreeCAD as App

    axes = sites()
    names = {name for name in solids if name.startswith(("R13Stud", "R13Bond", "R13Nut"))}
    group = doc.getObject(GROUP)
    if not group or names != {obj.Name for obj in group.Group}:
        raise ValueError(f"Missing or ungrouped {GROUP}")
    measured = {}
    for name in sorted(names):
        obj = doc.getObject(name)
        if obj.Role != "Provisional " + name[3:-2].lower():
            raise ValueError(f"{name} lost provisional status")
        site = axes[int(name[-2:]) - 1]
        measured[name] = _measure(name, solids[name], App.Vector(*site["centre"]), App.Vector(*site["axis"]))
    check_envelopes(measured)
    moving = {o.Name for o in doc.getObject("RemovableLiftOut").Group if o.Name in solids}
    if not {"LiftDeck", "PinWest", "PinEast", "RibWell4", "RibWall4"} <= moving:
        raise ValueError("Incomplete lift-out")
    z_gap = (min(solids[n].BoundBox.ZMin for n in moving)
             - max(solids[n].BoundBox.ZMax for n in names))
    if z_gap < 15.5 - LENGTH_EPS:
        raise ValueError("Vertical lift-out clearance lost")
    for name in sorted(names):
        _clear(name, solids[name], solids, (name,))
    results = [_inspect_site(i, site, solids) for i, site in enumerate(axes, 1)]
    minimum = min(row["nearest_pilot_wall_mm"] for row in results)
    if abs(minimum - 2.459871) > LENGTH_EPS:
        raise ValueError("Changed minimum R12 header ligament")
    # Once the lift-out and front nuts are off, each bearing must slide past
    # the captive tips. Test the installed, intermediate and free positions.
    travel = (0, 2, 4, 6, 9, 13, 15)
    for site in axes[::4]:
        bearing = site["bearing"]
        ignore = moving | {bearing} | {n for n in names if n.startswith("R13Nut")}
        for step in travel:
            shifted = solids[bearing].copy()
            shifted.translate(App.Vector(*site["axis"]) * step)
            _clear(f"{bearing} at {step} mm", shifted, solids, ignore)
    return {"status": "PASS", "mounts": results, "retention_solids": len(names),
            "vertical_lift_separation_mm": round(z_gap, 6), "minimum_pilot_wall_mm": minimum,
            "bearing_withdrawal_samples_mm": list(travel), "socket_envelope_mm": [16, 45],
            "hardware_approval": "BLOCKED", "physical_validation": "NOT RUN"}


def _solids(doc):
    doc.recompute()
    solids = {}
    for obj in doc.Objects:
        if getattr(obj, "Role", "") in ("Reference", "Door sweep") or not obj.isDerivedFrom("Part::Feature"):
            continue
        if obj.Shape.isNull() or not obj.Shape.Solids:
            continue
        if not obj.Placement.isSame(obj.getGlobalPlacement(), LENGTH_EPS):
            raise ValueError(f"{obj.Name} unexpected parent placement")
        solids[obj.Name] = obj.Shape
    return solids


def verify(doc):
    """Recompute and check all mounting interfaces on the reopened candidate."""
    return _inspect(doc, _solids(doc))


def controls(doc):
    """Run destructive cases in scratch shape maps, leaving the document intact."""
    import FreeCAD as App
    import Part

    solids = _solids(doc)
    rejected = []

    def reject(case, changed, reason):
        try:
            _inspect(doc, changed)
        except ValueError as error:
            if reason not in str(error):
                raise
            rejected.append(case)
        else:
            raise ValueError(f"Accepted {case}")

    missing = solids.copy()
    del missing["R13Bond05"]
    reject("missing bond", missing, GROUP)
    proud = solids["R13Stud01"].copy()
    proud.translate(App.Vector(-1.5, 0, 0))
    reject("rear projection", {**solids, "R13Stud01": proud}, "R13Stud01")
    shifted = solids["R13Nut08"].copy()
    shifted.translate(App.Vector(0, 0, 0.5))
    reject("off-axis nut", {**solids, "R13Nut08": shifted}, "R13Nut08")
    obstacle = Part.makeSphere(1, App.Vector(1620, 3107.25, 1398))
    reject("blocked socket", {**solids, "Obstacle": obstacle}, "Socket01 intersects Obstacle")
    return {"status": "PASS", "rejected": rejected}
