"""Rebuild C2A 08 from the retained Web 07 review, in assembly coordinates."""

import sys
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import FreeCAD as App
import Part
from curves.model import prism
from parallel_web.preserve import retain
from s1.model import UP, V, clean
from web07.ends import _opening
from web07.limits import CANDIDATE as SOURCE_SHA
from web07.limits import MODEL as SOURCE
from web07.limits import need

Y, TIP = 702.623312, 601.027027
DY = Y - 667.5
TOL = 1e-6


def box(x, y, z, x1, y1, z1):
    return Part.makeBox(x1 - x, y1 - y, z1 - z, V(x, y, z))


def move(shape, dx=0):
    result = shape.copy()
    result.translate(V(dx, DY, 0))
    return result


def member(original):
    # Split between the second lap and the last pair of root clearances.
    # Translate the complete end incl. its two blind pilots. Keep the rear
    # tongue, both laps and all three wiring holes at their original X stations.
    trim = TIP - original.BoundBox.XMax
    rear = original.common(box(-2, 660, 1349, 490, 675, 1451))
    end = original.common(box(490 - trim, 660, 1349, 624, 675, 1451))
    w = move(rear).fuse(move(end, trim), TOL)
    # The old B reliefs left four cusps in the crossing dogbones. Their
    # pockets stay with Webs 01 and 02. Clear the old tips from Web 08.
    for x in (222.5, 445):
        w = w.cut(box(x - 7, Y - 7, 1349, x + 7, Y + 7, 1362), TOL)
    # Remove the old thin cheek-side lip before restoring the span.
    w = w.cut(box(14, Y - 7, 1438, TIP - 60.15, Y + 7, 1451), TOL)
    w = w.fuse(box(60.15, Y - 6, 1350, 200.85, Y + 6, 1363), TOL)
    # Full height where the web now spans the upper aperture, with the
    # retained 0.15 return gap to both end shoulders.
    w = w.fuse(box(36.15, Y - 6, 1437, TIP - 60.15, Y + 6, 1450), TOL)
    return clean(w, "C2A08 moved web")


def transverse(original, x, stop):
    # Copy the relieved top half-lap below the A rebate then open it
    # through the last 12 mm. Keep both 10 mm cheek-side tabs intact.
    zone = box(x - 6, 660.75, 1398, x + 6, 674.25, 1438)
    tool = zone.cut(original, TOL)
    need(len(tool.Solids) == 1 and 5400 < tool.Volume < 5600, "original transverse lap")
    w = original.fuse(zone, TOL)
    w = (
        w.fuse(box(x - 6, stop, 1437, x + 6, 675, 1450), TOL)
        if stop < 673.5
        else w.cut(box(x - 7, 673, 1438, x + 7, stop, 1451), TOL)
    )
    w = w.cut(move(tool), TOL).cut(box(x - 7, Y - 6, 1437, x + 7, Y + 6, 1451), TOL)
    # Rebate above the wider lower strip. Start beyond the old tenon.
    w = w.cut(box(x - 7, 680, 1349, x + 7, Y + 14.15, 1362), TOL)
    return clean(w, "C2A crossing")


def rear(original):
    wall = original
    for z, z1 in [(1380, 1419), (1423, 1431)]:
        window = box(0, 660.5, z, 12, 674.5, z1)
        void = window.cut(original, TOL)
        need(len(void.Solids) == 1 and void.Volume > 90, "rear socket or seat")
        wall = wall.fuse(window, TOL).cut(move(void), TOL)
    return clean(wall, "C2A rear panel")


def pad(rail, upper, z):
    # Limit stock addition to the existing inner opening. Support risers 10
    # and 21 at the original footprints. Return to the existing inside curve.
    outline = (
        [
            (275, 665),
            (600, 665),
            (600, Y + 16),
            (TIP - 60, Y + 16),
            (TIP - 60, 680.5),
            (275, 680.5),
        ]
        if upper
        else [(205, 690), (580, 690), (580, Y + 14), (205, Y + 14)]
    )
    empty = _opening(rail, z)
    nodes = [V(x, y, z - 1) for x, y in outline]
    edges = [Part.makeLine(p, q) for p, q in zip(nodes, nodes[1:] + nodes[:1])]
    cut = clean(empty.cut(prism(nodes, 14), TOL), "C2A inner cut")
    corners = [
        e
        for e in cut.Edges
        if abs(e.BoundBox.ZLength - 12) < TOL
        and min(
            a.distToShape(Part.Vertex(e.BoundBox.Center - UP * 7))[0] for a in edges
        )
        < TOL
    ]
    need(len(corners) == (5 if upper else 3), "R4 return count " + str(len(corners)))
    inner = clean(cut.makeFillet(4, corners), "R4 turns")
    return clean(rail.fuse(empty.cut(inner, TOL), TOL), "C2A bearing pad")


def former(original, upper, dx):
    rail = original
    z = 1438 if upper else 1350
    # Cutters come only from the locked parent, including the 45 degree
    # countersinks and the native dogbone profiles. Fill every previous void.
    windows = [(574 if upper else 558, 621, dx, 3)]
    if not upper:
        windows.extend([(234, 247, 0, 1), (390, 404, 0, 1)])
    tools = []
    for x, x1, shift, count in windows:
        window = box(x, 660.5, z, x1, 674.5, z + 12)
        cavity = window.cut(original, TOL)
        need(len(cavity.Solids) == count, "Original sockets")
        rail = clean(rail.fuse(window, TOL), "restore stock")
        tools.append(move(cavity, shift))
    rail = pad(rail, upper, z)
    for tool in tools:
        need(abs(tool.cut(rail).Volume) < 1e-5, "Incomplete socket land")
        rail = clean(rail.cut(tool, TOL), "moved openings")
    return rail


def apply(doc):
    def part(name):
        return doc.getObject("Module_C2A" + name)

    w = part("Web08_1")
    shift = TIP - w.Shape.BoundBox.XMax
    w.Shape = member(w.Shape)
    for number, x, y in (("01", 222.5, 670.774312), ("02", 445, 680.65)):
        o = part("Web" + number + "_1")
        o.Shape = transverse(o.Shape, x, y)
    wall = part("Perimeter03_1")
    wall.Shape = rear(wall.Shape)
    for key in ("Upper", "Lower"):
        o = part(key + "Former")
        o.Shape = former(o.Shape, key == "Upper", shift)
    doc.recompute()


def build(dest):
    dst = Path(dest).resolve()
    need(not dst.exists() and dst.suffix == ".FCStd", "Choose a new native file")
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "CAD runtime",
    )
    with TemporaryDirectory() as tmp:
        staged = Path(tmp) / "Web07.FCStd"
        copyfile(SOURCE, staged)
        need(sha256(staged.read_bytes()).hexdigest() == SOURCE_SHA, "Web 07 source")
        doc = App.openDocument(str(staged))
        try:
            doc.recompute()
            apply(doc)
            doc.Label = "Maryport · Parallel web clearance"
            doc.Comment = (
                "C2A Web 08, 50 mm to 05D-05. Design review only. Machining blocked."
            )
            doc.recompute()
            need(
                len(doc.Objects) == 651
                and all("Invalid" not in o.State for o in doc.Objects),
                "Recompute",
            )
            raw = Path(tmp) / "Headless.FCStd"
            doc.saveAs(str(raw))
        finally:
            App.closeDocument(doc.Name)
        retain(raw, dst)
    need(sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA, "Source changed")
    print("Saved", dst, sha256(dst.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    build(sys.argv[1])
