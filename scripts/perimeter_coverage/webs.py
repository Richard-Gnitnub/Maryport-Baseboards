"""Carry Web 07, S1 and parallel-web approvals onto recomputed assemblies.

The later rim extensions move only the butt faces. Finger and bore stations
remain relative to the old tip datums. The two rim audits check current tips.
"""

import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import FreeCAD as App
import Part
from curves import accept_native as ac
from curves import source
from curves.accept import INWARD, RUNS, former, web
from parallel_web import spacing
from parallel_web import verify as parallel
from r14.plan import digest
from r15 import native
from s1.verify_s1 import ENDS
from web07 import check_cross, limits
from web07 import verify as original
from web07.limits import LAYERS, TARGETS, need
from western.check_parallel import measure

V = App.Vector


@contextmanager
def reference(path, expected):
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(shutil.copyfile(path, Path(tmp) / "Reference.FCStd"))
        need(digest(staged) == expected, "Web reference changed " + str(path))
        doc = native.solve(staged, 651)
        try:
            yield doc
        finally:
            App.closeDocument(doc.Name)


def aperture(shape, z):
    """Protect the whole shoulder return, including both branches of crossings."""
    face = ac.face(shape, z)
    w = max(
        (w for w in face.Wires if not w.isSame(face.OuterWire)), key=lambda w: w.Length
    )
    return sorted(
        (
            type(e.Curve).__name__,
            round(e.Length, 5),
            tuple(
                sorted(
                    tuple(round(c, 5) for c in e.valueAt(t))
                    for t in (*e.ParameterRange, sum(e.ParameterRange) / 2)
                )
            ),
        )
        for e in w.Edges
    )


def parallel_gaps(doc):
    gaps = measure(doc)
    expected = spacing.survey(spacing.REFERENCE)["gaps_mm"]
    need(gaps.keys() == expected.keys() and len(gaps) == 204, "Parallel pair inventory")
    for pair, mm in gaps.items():
        need(abs(mm - expected[pair]) < spacing.EPS, "Parallel gap " + pair)
    return {k: round(mm, 6) for k, mm in gaps.items()}


def nose(web_shape, rail, z):
    """A single flush finger beyond Y600. No second socket or tongue."""
    faces = [
        f
        for f in web_shape.Faces
        if f.BoundBox.ZLength < 1e-5
        and abs(f.CenterOfMass.z - z) < 1e-5
        and f.CenterOfMass.y > 600
    ]
    need(len(faces) == 1 and abs(faces[0].Area - 144) < 1e-5, "C3B02 nose finger")
    gauge = Part.makeBox(12, 12, 12, V(2279, 668.960978, min(z, 1438)))
    need(abs(gauge.cut(rail).Volume) < 1e-5, "C3B02 nose socket")


def joints(before, now):
    corner_slots = 0
    rows = {}
    datum = parallel.datum(before)
    for module in (*RUNS, "S1"):
        for i, layer in enumerate(LAYERS):
            z = (1450, 1350)[i]
            name = (
                former(module, layer)
                if module != "S1"
                else "Frame_S1" + layer + "Former"
            )
            rail = now[name]
            if module != "S1":
                corner_slots += parallel.plate(before, now, module, layer)
            if module == "C2A":
                parallel.returns(rail, z)
            else:
                need(
                    aperture(before[name], z) == aperture(rail, z),
                    "Shoulder return " + name,
                )
            slots = ac.holes(rail, z)[0]
            numbers = RUNS[module][-1] if module != "S1" else [key[-2:] for key in ENDS]
            for number in numbers:
                site = module + number
                if module == "S1":
                    key = "Frame_S1Web" + number
                    _, y, x, _ = ENDS[key]
                    start, direction = V(x, y, z), V(-1, 0, 0)
                    front, screw, rear = 10, 30, 50
                else:
                    key = web(site)
                    start = ac.tip(datum[key], site, z).CenterOfMass
                    direction = V(*INWARD[site], 0)
                    front, screw, rear = TARGETS[site][i]
                    if site != "C2A08":
                        original.shoulder(
                            site, layer, rail, start, direction, screw, rear
                        )
                member = now[key]
                if site == "C3B02":
                    nose(member, rail, z)
                seat = ac.fixing(rail, member, start + direction * screw)
                fingers = []
                for d in (front, rear):
                    if d is None:
                        continue
                    p = start + direction * d
                    socket = ac.match(slots, p, key)
                    if module == "S1":
                        old = ac.match(ac.holes(before[name], z)[0], p, key)
                        back = p + V(0, 0, -12 if i == 0 else 12)
                        other = ac.match(ac.holes(rail, back.z)[0], back, key)
                        need(
                            ac.profile(old) == ac.profile(socket) == ac.profile(other),
                            "S1 socket relief",
                        )
                    fingers.append(list(original._tongue(member, socket, layer, p)))
                rows[site + layer] = {"seat_mm": list(seat), "fingers_mm": fingers}
    need(corner_slots == 89 and len(rows) == 34, "Web layer coverage")
    return rows, corner_slots


def controls(doc, parent, before, now):
    rejected = original.controls(parent, now)

    def reject(label, reason, fn, *args):
        try:
            fn(*args)
        except ValueError as error:
            need(str(error).startswith(reason), "Unexpected rejection " + str(error))
            rejected.append(label)
        else:
            raise ValueError("Accepted " + label)

    objects = list(doc.Objects)
    missing = [o for o in objects if o.Name != spacing.MOVED]
    reject(
        "missing web",
        "Web or cheek inventory",
        spacing._objects,
        SimpleNamespace(Objects=missing),
    )
    alias = SimpleNamespace(Name="NewGrid", Role=spacing.WEB)
    reject(
        "unknown grid",
        "Role NewGrid",
        spacing._objects,
        SimpleNamespace(Objects=[*objects, alias]),
    )
    # The actual Web 07 solid at its old position violates the 40 mm rule.
    old = before[spacing.MOVED]
    gap = spacing.gap(
        spacing._measure(spacing.MOVED, old),
        spacing._measure("C2A", now["Module_C2AMatingCheek"]),
    )
    need(gap is not None, "Reverted gap not measured")
    reject("reverted Web 08", "Below 40 mm", spacing.grade, gap)
    member = now[web("C3B02")]
    finger = Part.makeBox(12, 12, 12, V(2279, 668.960978, 1350))
    rail = now[former("C3B", "Lower")]
    reject(
        "C3B02 nose finger", "C3B02 nose finger", nose, member.fuse(finger), rail, 1350
    )
    reject(
        "C3B02 nose socket", "C3B02 nose socket", nose, member, rail.cut(finger), 1350
    )
    key = "Frame_S1Web03"
    _, y, x, _ = ENDS[key]
    p = V(x - 50, y, 1450)
    slot = ac.match(ac.holes(now["Frame_S1UpperFormer"], 1450)[0], p, key)
    lost = now[key].cut(Part.makeBox(14, 14, 13, p - V(7, 7, 12)))
    reject(
        "S1 lost finger",
        "Missing or displaced finger",
        original._tongue,
        lost,
        slot,
        "Upper",
        p,
    )
    return rejected


def check(doc):
    gaps = parallel_gaps(doc)
    now = native.solids(doc)
    with (
        reference(source.MODEL, source.SHA) as parent,
        reference(limits.MODEL, limits.CANDIDATE) as ref,
    ):
        before = native.solids(ref)
        rows, slots = joints(before, now)
        crossings = check_cross.check(parent, doc)
        rejected = controls(doc, native.solids(parent), before, now)
    fingers = sum(len(row["fingers_mm"]) for row in rows.values())
    singles = {key for key, row in rows.items() if len(row["fingers_mm"]) == 1}
    need(fingers == 66 and singles == {"C3B02Upper", "C3B02Lower"}, "Finger coverage")
    return {
        "webs": len(spacing.WEBS),
        "panels": len(spacing.CHEEKS) + len(spacing.SEAMS),
        "parallel_pairs": len(gaps),
        "minimum_mm": min(gaps.values()),
        "below_target_mm": {k: mm for k, mm in gaps.items() if mm < spacing.TARGET},
        "gaps_mm": gaps,
        "curved_ends": len(rows) // 2,
        "layers": len(rows),
        "fingers": fingers,
        "corner_slots": slots,
        "crossing_layers": len(crossings),
        "single_layers": len(singles),
        "rows": rows,
        "rejected_controls": rejected,
    }
