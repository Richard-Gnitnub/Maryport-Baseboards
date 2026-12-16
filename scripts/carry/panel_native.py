"""Check the exposed-face-up 6 mm station panel against its fitted frame."""

from itertools import combinations, product
from math import dist, hypot, pi, sqrt


def check(doc, frame, refs):
    """Inspect the supplied document state without touching the saved objects."""
    import FreeCAD as App
    import Part

    def need(ok, why):
        if not ok:
            raise ValueError(why)

    def box(shape):
        return shape.optimalBoundingBox(False, False)

    def close(actual, target):
        return dist(actual, target) < 1e-5

    def centres(faces, cone):
        # Independent R15 drawing dimensions. Each circle is a complete revolution.
        result = []
        for face in faces:
            s = face.Surface
            if cone and isinstance(s, Part.Cone):
                need(
                    close([s.SemiAngle, s.Center.z], [-pi / 4, 0]),
                    "Countersink orientation",
                )
                expected = [3.1, -1.35, 0, pi * (3.1 + 1.75) * 1.35 * sqrt(2)]
            elif not cone and isinstance(s, Part.Cylinder) and s.Radius > 1.6:
                expected = [1.75, -6, -1.35, 2 * pi * 1.75 * 4.65]
            else:
                continue
            b = box(face)
            need(
                close(s.Axis, [0, 0, -1])
                and close([s.Radius, b.ZMin, b.ZMax, face.Area], expected),
                "Bore or seat",
            )
            result.append((s.Center.x, s.Center.y))
        return result

    try:
        need(
            App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
            "Panel runtime",
        )
        need(
            len(refs) == 29 and "02A-03/08D-02" not in refs and "01D-02/05D-10" in refs,
            "Station selection",
        )
        plates = [
            p for p in frame.Objects if getattr(p, "Role", "") == "Internal gusset"
        ]
        need(
            len(plates) == 29
            and {p.Name for p in plates} == {r["name"] for r in refs.values()},
            "Frame roster",
        )
        numbers = set(range(1, 31)) - {16}
        need(
            {o.Name for o in doc.Objects}
            == {"Stock"} | {f"Diamond{i:02}" for i in numbers},
            "Panel roster",
        )
        need(
            all(
                o.TypeId == "Part::Feature"
                and o.Visibility
                and "Invalid" not in o.State
                for o in doc.Objects
            ),
            "Panel object",
        )
        stock = doc.Stock.Shape
        b = box(stock)
        need(
            stock.isValid()
            and len(stock.Solids) == 1
            and len(stock.Faces) == 6
            and close(
                [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax, stock.Volume],
                [0, 0, -6, 610, 1220, 0, 610 * 1220 * 6],
            ),
            "Panel stock",
        )
        vec = App.Vector
        turn = App.Rotation(vec(0, 0, 1), 45).multiply(App.Rotation(vec(1, 0, 0), 180))
        boxes, checks = {}, []
        holes = seats = 0
        for key, row in refs.items():
            source = frame.getObject(row["name"])
            n = int(source.StationNumber)
            need(n in numbers and (n == 20) == (key == "01D-02/05D-10"), key)
            numbers.remove(n)
            plate = doc.getObject(f"Diamond{n:02}")
            need(
                plate.SiteName == source.Name
                and plate.WebPair == key == source.WebPair.replace(" ", ""),
                key,
            )
            x, y, z = row["panel"]
            need(
                [x, y, z] == [90 + 143 * ((n - 1) % 4), 100 + 145 * ((n - 1) // 4), 0],
                f"Panel datum {key}",
            )
            sh = plate.Shape
            b = boxes[key] = box(sh)
            need(
                len(sh.Solids) == 1
                and len(sh.Faces) == 54
                and sh.isValid()
                and sh.Placement.Rotation.isSame(turn, 1e-8),
                f"Orientation {key}",
            )
            need(
                close(b.Center, [x, y, -3])
                and close(
                    [b.XLength, b.YLength, b.ZLength, sh.Volume],
                    [80 * sqrt(2), 80 * sqrt(2), 6, 61334.39746766],
                ),
                f"Plate {key}",
            )
            expected = [
                (x + i * 44 / sqrt(2), y + j * 44 / sqrt(2))
                for i, j in product((-1, 1), repeat=2)
            ]
            bores, mouths = centres(sh.Faces, False), centres(sh.Faces, True)
            for points in (bores, mouths):
                need(
                    len(points) == 4
                    and all(any(close(p, q) for p in points) for q in expected),
                    f"Fixings {key}",
                )
            holes += len(bores)
            seats += len(mouths)
            checks.append((key, sh, source.Shape.copy(), vec(x, y, 0)))
        edge = min(
            min(b.XMin, b.YMin, 610 - b.XMax, 1220 - b.YMax) for b in boxes.values()
        )
        gaps = [
            hypot(
                max(0, a.XMin - b.XMax, b.XMin - a.XMax),
                max(0, a.YMin - b.YMax, b.YMin - a.YMax),
            )
            for a, b in combinations(boxes.values(), 2)
        ]
        need(edge >= 20 and len(gaps) == 406 and min(gaps) >= 12, "Panel clearances")
        for key, sh, piece, target in checks:
            # Flip the underside up and rotate +45 degrees around the station.
            centre = box(piece).Center
            piece.translate(vec(-centre.x, -centre.y, -1350))
            piece.rotate(vec(), vec(1, 0, 0), 180)
            piece.rotate(vec(), vec(0, 0, 1), 45)
            piece.translate(target)
            need(
                close([piece.Volume, sh.common(piece).Volume], [sh.Volume, sh.Volume]),
                f"Frame mismatch {key}",
            )
        return {
            "plates": len(boxes),
            "clearance_holes": holes,
            "countersinks": seats,
            "pairs": len(gaps),
            "edge_mm": edge,
            "minimum_pair_envelope_gap_mm": min(gaps),
        }
    except (AttributeError, KeyError, TypeError, RuntimeError, Part.OCCError) as exc:
        raise ValueError("Invalid native panel or station") from exc
