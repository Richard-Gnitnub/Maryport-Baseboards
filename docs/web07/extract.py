"""Read the retained assembly. Return local plan and elevation sections. Never save CAD."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import FreeCAD as App
import Part
from shapely import geos_version_string, is_valid_reason
from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "sources/Curves/Curves_Assembly.FCStd"
CAD = "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287"
V = App.Vector
# Origin at the existing end, longitudinal vector pointing into the web.
FRAMES = {
    "C1A07": (543.900054, 2450, -1, 0, 87),
    "C1B03": (667.5, 2881.559656, 0, 1, 99),
    "C1B09": (692.065922, 2895, -1, 0, 116),
    "C3B02": (2250, 619.770852, 0, -1, 93),
}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def local(frame, p):
    x, y, a, b, _ = frame
    return ((p.x - x) * a + (p.y - y) * b, (p.x - x) * b - (p.y - y) * a, p.z - 1350)


def points(path):
    return [[round(a, 5) + 0.0, round(b, 5) + 0.0] for a, b in list(path.coords)[:-1]]


def section(shape, plane, frame, axes, clip):
    result = []

    def ring(wire):
        return [
            tuple(local(frame, p)[i] for i in axes)
            for p in wire.discretize(Deflection=0.005)[:-1]
        ]

    for face in shape.common(plane, 1e-7).Faces:
        holes = [ring(w) for w in face.Wires if not w.isSame(face.OuterWire)]
        poly = Polygon(ring(face.OuterWire), holes)
        need(poly.is_valid, str((frame, axes, is_valid_reason(poly))))
        if poly.intersection(clip).area < 0.01:
            continue
        piece = poly.intersection(clip).simplify(0.003)
        need(piece.geom_type == "Polygon", "Disjoint profile " + str(frame))
        result.append(
            {
                "edge": points(piece.exterior),
                "holes": sorted(
                    [points(h) for h in piece.interiors], key=lambda h: min(h)
                ),
            }
        )
    need(len(result) == 1, "Section inventory " + str((frame, axes, len(result))))
    return result[0]


def extract(doc):
    out = {}
    for site, frame in FRAMES.items():
        x, y, a, b, last = frame
        key = "Module_" + site[:3]
        obj = doc.getObject(key + "Web" + site[3:] + "_1")
        web = obj.Shape
        need(web.isValid() and len(web.Solids) == 1, "Invalid web")
        row = out[site] = {"frame": frame, "native": obj.Name}
        plane = Part.makePlane(
            160, 160, V(x - a - b * 5.9, y - b + a * 5.9, 1320), V(b, -a, 0), V(a, b, 0)
        )
        row["face"] = section(web, plane, frame, (0, 2), box(-1, -1, last, 101))
        for tag, z in [("A", 1444), ("B", 1356)]:
            former = doc.getObject(
                key + ("Upper" if tag == "A" else "Lower") + "Former"
            ).Shape
            need(former.isValid() and len(former.Solids) == 1, "Invalid former")
            plane = Part.makePlane(400, 400, V(x - 200, y - 200, z))
            region = {
                "C1A07": (-12, -76, 86, 76),
                "C1B03": (-30, -42, 99, 28),
                "C1B09": (-26, -41, 116, 85),
                "C3B02": (-46, -32, 93, 34),
            }[site]
            row[tag] = section(former, plane, frame, (0, 1), box(*region))
    return out


def inspect(doc):
    """Test stations against saved solids, independently of the illustration."""
    results = {}
    for site, (x, y, a, b, _) in FRAMES.items():
        obj = doc.getObject("Module_" + site[:3] + "Web" + site[3:] + "_1")
        for i, (layer, z) in enumerate([("Upper", 1444), ("Lower", 1356)]):
            shape = doc.getObject("Module_" + site[:3] + layer + "Former").Shape
            face = shape.common(Part.makePlane(400, 400, V(x - 200, y - 200, z))).Faces[
                0
            ]

            def point(d, t=0, x=x, y=y, a=a, b=b, z=z):
                return V(x + a * d + b * t, y + b * d - a * t, z)

            counts = {}
            for trim in [0, 2] if site == "C3B02" else [0]:
                edge = Part.makeLine(point(trim, -6), point(trim, 6))
                counts["setback_at_" + str(trim)] = round(
                    edge.distToShape(face.OuterWire)[0], 6
                )
            d = {
                "C1A07": (46, 56),
                "C1B03": (55.5, 75.5),
                "C1B09": (78, 88),
                "C3B02": (48, 58),
            }[site][i]
            envelope = Part.makeBox(12, 12, 12, point(d) - V(6, 6, 6))
            counts["stock_mm3"] = round(obj.Shape.common(envelope).Volume, 4)
            counts["station_mm"] = d
            counts["retained_openings_xy_mm"] = sorted(
                [
                    [round(w.CenterOfMass.x, 4), round(w.CenterOfMass.y, 4)]
                    for w in face.Wires
                    if w.Length < 95 and w.CenterOfMass.distanceToPoint(point(0)) < 110
                ]
            )
            results[site + layer] = counts
    return results


def main():
    need(sha256(SOURCE.read_bytes()).hexdigest() == CAD, "Wrong native input")
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "FreeCAD or OCCT version",
    )
    with TemporaryDirectory() as td:
        snapshot = Path(td) / SOURCE.name
        copyfile(SOURCE, snapshot)
        need(sha256(snapshot.read_bytes()).hexdigest() == CAD, "Wrong staged file")
        doc = App.openDocument(str(snapshot))
        need(len(doc.Objects) == 651, "Assembly inventory")
        before = extract(doc)
        doc.recompute()
        after = extract(doc)
        measurements = inspect(doc)
        need(before == after, "Recomputed profiles differ")
        App.closeDocument(doc.Name)
    need(sha256(SOURCE.read_bytes()).hexdigest() == CAD, "Source changed")
    proof = {
        "native_sha256": CAD,
        "freecad": ".".join(App.Version()[:3]),
        "occt": Part.OCC_VERSION,
        "geos": geos_version_string,
        "profiles": after,
        "probes": measurements,
    }
    with Path(sys.argv[1]).open("x") as f:
        json.dump(proof, f, separators=(",", ":"), sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
