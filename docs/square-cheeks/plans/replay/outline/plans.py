"""Extract true sections for six complete module frames in world millimetres."""

import json
import shutil
import sys
import tempfile
from collections import Counter
from hashlib import sha256
from math import dist
from pathlib import Path

import FreeCAD as App
import Part

V = App.Vector
ROOT = Path(sys.argv[1]).resolve()
MODEL = ROOT / "sources/SquareCollar/Curves_Assembly.FCStd"
SURVEY = ROOT / "docs/square-cheeks/sections.json"
NATIVE = "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3"
SURVEY_SHA = "a6a41e99c84211a18b0cb2e998b78bf0bf646f59f3dead7387b596fc724af075"
Z = {"Upper": 1444, "Lower": 1356}
CONTEXT = {"Upper": 1417, "Lower": 1383}
ROLE_COUNTS = {
    "4040 leg": 15,
    "Half-lapped grid": 32,
    "Internal gusset": 2,
    "Module mating cheek": 6,
    "Open collar": 13,
    "Perimeter former": 12,
    "Seam panel": 6,
    "Square collar": 2,
    "Straight front wall": 4,
    "Wall panel": 9,
}


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def point(p):
    return [round(t, 6) or 0 for t in (p.x, p.y)]


def rings(shape, z):
    box = shape.BoundBox
    if z <= box.ZMin or z >= box.ZMax:
        return []
    out = []
    for wire in shape.slice(V(0, 0, 1), z):
        need(wire.isClosed(), f"Open section at {z}")
        pts = wire.discretize(Deflection=0.01)
        if (pts[0] - pts[-1]).Length > 1e-5:
            # A few straight wall seats have edge endpoints offset by up to
            # 0.00194 mm. Verify ordering against the closed native wire.
            need((pts[0] - pts[-1]).Length <= 0.002, "Wall wire tolerance")
            pts = []
            for edge in wire.OrderedEdges:
                arr = edge.discretize(Deflection=0.01)
                if edge.Orientation == "Reversed":
                    arr.reverse()
                if pts:
                    need((arr[0] - pts[-1]).Length <= 0.002, "Wall edge tolerance")
                pts.extend(arr)
        chain = []
        for p in pts[:-1]:
            q = point(p)
            if not chain or q != chain[-1]:
                chain.append(q)
        if len(chain) > 1 and chain[-1] == chain[0]:
            chain.pop()
        need(len(chain) >= 3, "Empty ring")
        out.append(chain)
    return out


def extract(doc):
    items = {}
    for o in doc.Objects:
        if o.TypeId != "Part::Feature":
            continue
        if not o.Name.startswith(("Module_C", "GussetC")):
            continue
        key = o.Name[7:10] if o.Name.startswith("Module_") else o.Name[6:9]
        if key not in ("C1A", "C1B", "C2A", "C2B", "C3A", "C3B"):
            continue
        s = o.Shape
        print(o.Name, flush=True)
        layers = {z: rings(s, z) for z in (*Z.values(), *CONTEXT.values())}
        # Flush to the lower cut. Include the gusset mid-plane as context.
        if o.Role == "Internal gusset":
            layers[1383] = rings(s, 1353)
        items[o.Name] = {"module": key, "role": o.Role, "layers": layers}
    return items


def area(ring):
    return abs(
        sum(
            x * v - u * y
            for (x, y), (u, v) in zip(ring, ring[1:] + ring[:1], strict=True)
        )
        / 2
    )


def replace(rings, expected, desired):
    # C3 lower sections include collinear split edges at mid-depth.
    matches = []
    for i, ring in enumerate(rings):
        for j, p in enumerate(ring):
            if dist(p, expected[0]) > 0.0001:
                continue
            for step in (1, -1):
                chain = [ring[(j + step * k) % len(ring)] for k in range(len(ring))]
                cursor = 1
                for end in expected[1:]:
                    while cursor < len(chain) and dist(chain[cursor], end) > 0.0001:
                        start = chain[cursor - 1]
                        mid = chain[cursor]
                        if dist(mid, start) + dist(mid, end) - dist(start, end) > 1e-8:
                            break
                        cursor += 1
                    if cursor >= len(chain) or dist(chain[cursor], end) > 0.0001:
                        break
                    cursor += 1
                else:
                    matches.append((i, chain, cursor))
    need(len(matches) == 1, f"Profile {expected} missing or repeated")
    i, chain, n = matches[0]
    newpath = [desired[0], desired[1]]
    return rings[:i] + [newpath + chain[n:]] + rings[i + 1 :], chain[:n]


def build(items):
    raw = SURVEY.read_bytes()
    need(sha256(raw).hexdigest() == SURVEY_SHA, "Review survey")
    ref = json.loads(raw)
    need(ref["cad"] == NATIVE, "Survey identity")
    plans = {}
    for name, row in ref["ends"].items():
        module = row["module"]
        layer = row["layer"]
        frame = ref["frames"][module[:2]]
        o = frame["origin"]
        t = frame["along"]
        d = frame["towards_A"]
        # Native axis and origin at the outer centre corner of C3A.
        # The rounded survey direction loses precision over the full inset.
        if module[:2] == "C3":
            o = [2203.85917652756, 566.7737234257359]
            t = [0.01596695514965057, 0.9998725200460552]
            d = [-t[1], t[0]]
        sign = 1 if module[-1] == "A" else -1

        def xy(s, h, o=o, t=t, sign=sign, d=d):
            return [round(o[i] - s * t[i] + sign * d[i] * h, 6) for i in (0, 1)]

        record = {"parts": []}
        for part, source in items.items():
            if source["module"] != module:
                continue
            cur = source["layers"][Z[layer]]
            ctx = source["layers"][CONTEXT[layer]]
            if not (cur or ctx):
                continue
            entry = {
                "name": part,
                "role": source["role"],
                "current": cur,
                "context": ctx,
            }
            record["parts"].append(entry)
            if part not in (row["cheek"], row["former"]):
                continue
            former = part == row["former"]
            prefix = "former_" if former else ""
            profile = row["mating" if former else "current"]
            old = [xy(s, h) for s, h in profile]
            new = [xy(row[prefix + "setback"], h) for _, h in (profile[0], profile[-1])]
            entry["proposed"], old = replace(cur, old, new)
            record[prefix + "old"] = old
            record[prefix + "new"] = new
            change = "fill" if former else "trim"
            record[change] = old + new[::-1]
            patch = area(record[change])
            volume = row["add_mm3" if former else "trim_mm3"]
            need(abs(patch * 12 - volume) < 0.001, "Survey volume " + part)
            delta = abs(sum(map(area, entry["proposed"])) - sum(map(area, cur)))
            need(abs(delta - patch) < 0.001, "Polygon area " + part)
        need(len(record) == 7, "Missing parts")
        plans[name] = record
    return {
        "cad": NATIVE,
        "survey": SURVEY_SHA,
        "z": Z,
        "context_z": CONTEXT,
        "plans": plans,
    }


def main():
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    with tempfile.TemporaryDirectory() as temp:
        m = shutil.copyfile(MODEL, Path(temp) / "Reference.FCStd")
        need(sha256(m.read_bytes()).hexdigest() == NATIVE, "Native source")
        doc = App.openDocument(str(m))
        try:
            doc.recompute()
            items = extract(doc)
        finally:
            App.closeDocument(doc.Name)
    need(
        Counter(item["role"] for item in items.values()) == ROLE_COUNTS,
        "Part inventory",
    )
    with Path(sys.argv[2]).open("x") as stream:
        json.dump(build(items), stream, separators=(",", ":"), allow_nan=False)


if __name__ == "__main__":
    main()
