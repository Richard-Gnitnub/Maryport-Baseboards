"""Read the 15 curved ends from a temporary copy. Never save or modify a model."""

import json
import re
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import FreeCAD as App
import Part

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "sources/Curves/Curves_Assembly.FCStd"
CAD = "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287"


def require(value, message):
    if not value:
        raise ValueError(message)


def inspect(doc, rows):
    webs = {
        match[1] + match[2]: obj.Shape
        for obj in doc.Objects
        if (match := re.fullmatch(r"Module_(C[123][AB])Web(\d\d)_1", obj.Name))
    }
    require(len(doc.Objects) == 651 and len(webs) == 32, "Native inventory")
    crossings = set()
    results = {}
    for row in rows:
        name = row["end"]
        shape = webs[name]
        require(shape.isValid() and len(shape.Solids) == 1, "Invalid web " + name)
        b = shape.BoundBox
        sign = 1 if row["axis"][0] == "+" else -1
        k = "XY".index(row["axis"][1])
        tip = (b.XMin, b.YMin)[k] if sign == 1 else (b.XMax, b.YMax)[k]
        require(abs((b.YLength, b.XLength)[k] - 12) < 1e-6, "Web axis " + name)
        first = []
        for z in (1450, 1350):
            faces = [
                f
                for f in shape.Faces
                if f.BoundBox.ZLength < 1e-6 and abs(f.BoundBox.Center.z - z) < 1e-6
            ]
            face = min(faces, key=lambda f: sign * (f.BoundBox.Center[k] - tip))
            d = sign * (face.BoundBox.Center[k] - tip)
            require(
                abs(d - row["first_mm"]) < 1e-6 and abs(face.Area - 12 * row["width_mm"]) < 1e-5,
                "First finger " + name,
            )
            first.append(round(d, 6))
        laps = []
        for other, mate in webs.items():
            m = mate.BoundBox
            if (
                other[:3] != name[:3]
                or not b.intersect(m)
                or abs((m.XLength, m.YLength)[k] - 12) > 1e-6
            ):
                continue
            # Confirm complementary stock above and below the lap, away from root reliefs.
            p = b.Center
            p[k] = m.Center[k]
            d = sign * (p[k] - tip)
            for offset in (-5.9, 0, 5.9):
                p[k] = m.Center[k] + offset
                for z, expected in ((1380, k == 1), (1420, k == 0)):
                    p.z = z
                    owner = shape.isInside(p, 1e-7, False)
                    require(
                        owner != mate.isInside(p, 1e-7, False) and owner == expected,
                        "Half-lap " + name + " / " + other,
                    )
            crossings.add(tuple(sorted((name, other))))
            laps.append((d, other))
        nearest = None
        if laps:
            d, other = min(laps)
            nearest = [other, "A" if k == 1 else "B", round(d - 6, 3), round(d + 6, 3)]
        require(nearest == row["nearest"], "Nearest half-lap " + name)
        results[name] = (first, sorted(laps))
    require(len(results) == 15 and len(crossings) == 26, "End or crossing count")
    return results


def main():
    require(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Assembly runtime"
    )
    rows = json.loads((HERE / "rule.json").read_bytes())["ends"]
    require(len(rows) == 15 and sha256(SOURCE.read_bytes()).hexdigest() == CAD, "Assembly source")
    with TemporaryDirectory() as work:
        copy = Path(work) / SOURCE.name
        copyfile(SOURCE, copy)
        require(sha256(copy.read_bytes()).hexdigest() == CAD, "Staged assembly")
        doc = App.openDocument(str(copy))
        try:
            saved = inspect(doc, rows)
            doc.recompute()
            require(saved == inspect(doc, rows), "Recomputed crossing positions")
        finally:
            App.closeDocument(doc.Name)
    require(sha256(SOURCE.read_bytes()).hexdigest() == CAD, "Assembly changed")
    print(
        "PASS retained geometry only. 15 ends, 30 first fingers, 26 distinct crossings. Revised fit NOT RUN."
    )


if __name__ == "__main__":
    main()
