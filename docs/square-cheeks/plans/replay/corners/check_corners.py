from pathlib import Path
import itertools
import sys
import json
import FreeCAD as App
import measure as m

key = sys.argv[1]
master = App.openDocument(str(Path("assembly.FCStd").resolve()))
master.recompute()
ref = json.loads(Path("sections.json").read_text())
frame = m.basis(
    *[
        master.getObject("Module_" + key + board + "MatingCheek").Shape
        for board in "AB"
    ],
    key,
)
for layer, z in [("Upper", 1438), ("Lower", 1350)]:
    filename = Path(f"{key}-{layer}.FCStd")
    doc = App.openDocument(str(filename.resolve()))
    doc.recompute()
    mask = m.prism(frame, [(-1, -13), (-1, 13), (96, 13), (96, -13)], z)
    parts = [o for o in doc.Objects if o.Role in ("Cheek", "Former")]
    targets = {o.Name: o.Shape.common(mask) for o in parts}
    assert len(targets) == 4 and all(v.Volume > 100 for v in targets.values())
    report = {}
    for a, b in itertools.combinations(targets, 2):
        hit = abs(targets[a].common(targets[b]).Volume)
        report[a + " / " + b] = hit
        assert hit < 1e-5, (key, layer, a, b, hit)
    for module in [key + "A", key + "B"]:
        q = ref["ends"][module + layer]
        o, t, n = frame
        if module.endswith("B"):
            n = -n
        a = q["setback"]
        land = m.prism((o, t, n), [(a, 0), (a + 1, 0), (a + 1, 12), (a, 12)], z)
        assert abs(land.cut(targets[q["cheek"]]).Volume) < 1e-5
        edge = m.prism(
            (o, t, n), [(a - 0.012, 0), (a - 1, 0), (a - 1, 12), (a - 0.012, 12)], z
        )
        rem = edge.cut(targets[q["former"]])
        if abs(rem.Volume) > 1e-5:
            mate = (
                "Module_"
                + key
                + ("B" if module.endswith("A") else "A")
                + layer
                + "Former"
            )
            print(
                module,
                layer,
                "remaining seam",
                rem.Volume,
                "after other former",
                abs(rem.cut(targets[mate]).Volume),
            )
            assert abs(rem.cut(targets[mate]).Volume) < 1e-5

        edge = m.prism(
            (o, t, n),
            [(a - 0.012, 0.001), (a - 1, 0.001), (a - 1, 12), (a - 0.012, 12)],
            z,
        )
        assert abs(edge.cut(targets[q["former"]]).Volume) < 1e-5
    print(key, layer, "local pairs", report, "end seats PASS")
    App.closeDocument(doc.Name)
