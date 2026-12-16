"""Compare the complete saved item 5 model with the six approved native plans.

Run from the repository root under FreeCAD Python with Shapely 2.1.2.
python -B verify.py NEW_MODEL.FCStd FRESH_REPORT.json
"""

import json
import sys
import runpy
import tempfile
import shutil
import copy
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
import FreeCAD as App
import Part

SOURCE = Path("sources/SquareCollar/Curves_Assembly.FCStd")
DOC = Path("docs/square-cheeks")
PLANS = DOC / "plans/FreeCAD"
VISIBLE = PLANS / "Maryport-All-visible.FCStd"
MEASURE = DOC / "plans/replay/outline/test_plan_profiles.py"
REF = {
    "C1-Lower": "b4bf9294f19fbbcac15860d9137da8919205df536e2a036aa4cb94193a70a344",
    "C1-Upper": "88e64296045e2bba57c443cb73fe77346ace5db3db44c96a525764aa43aba298",
    "C2-Lower": "c87d612d9b875a5f6038b8fcd97b0aa2401df2a625715a39bd79d71a889e06a2",
    "C2-Upper": "b27e909738a722e672257e34f5fda39a74077e3e0a06f46fad6b0ddf99b4f33c",
    "C3-Lower": "bdf41004873b2f47d34d2c51f7df7e1012b69622733dd2b5f300327dff101c96",
    "C3-Upper": "ece3f078809087001f96bd817d0884884a4b11f4678e6aaa257c4dc812f63fae",
}
EPS = 1e-5
V = App.Vector


def need(ok, label):
    if not ok:
        raise ValueError(label)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def guard():
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1", "Runtime"
    )
    need(
        digest(SOURCE)
        == "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3",
        "Source",
    )
    need(
        digest(VISIBLE)
        == "e1049e7ae408658f5fc3fcc04298526c53d6a11a7daba9f2b8e2b9a82c9518e6",
        "Presentation",
    )
    need(
        digest(MEASURE)
        == "ee5d76d2177c5dbc51627a9d38f08939a8fe7fa54d7334712e883d9bacca0007",
        "Reviewed gauges",
    )
    need(
        digest(DOC / "sections.json")
        == "a6a41e99c84211a18b0cb2e998b78bf0bf646f59f3dead7387b596fc724af075",
        "Survey",
    )
    for key, d in REF.items():
        need(digest(PLANS / (key + ".FCStd")) == d, key)


def check_files(target):
    wanted = {
        f"Module_C{i}{side}{tail}.Shape.brp"
        for i in (1, 2, 3)
        for side in "AB"
        for tail in ("MatingCheek", "UpperFormer", "LowerFormer")
    }
    with ZipFile(target) as new, ZipFile(SOURCE) as old, ZipFile(VISIBLE) as gui:
        need(
            new.testzip() is None and len(new.namelist()) == len(set(new.namelist())),
            "Archive",
        )
        prior = {k for k in old.namelist() if k.endswith(".brp")}
        need(
            len(prior) == 372
            and {k for k in new.namelist() if k.endswith(".brp")} == prior,
            "BRep inventory",
        )
        need({k for k in prior if old.read(k) != new.read(k)} == wanted, "Affected set")
        need(
            all(
                gui.read(k) == new.read(k)
                for k in gui.namelist()
                if k not in old.namelist()
            ),
            "GUI identity",
        )
        count = 0
        for key in REF:
            pair, layer = key.split("-")
            with ZipFile(PLANS / (key + ".FCStd")) as section:
                for side in "AB":
                    name = f"Module_{pair}{side}{layer}Former.Shape.brp"
                    need(
                        new.read(name) == section.read(name), "Approved former " + name
                    )
                    count += 1
        need(count == 12, "Full formers")
    return {
        "approved_former_breps": count,
        "unchanged_parent_breps": len(prior) - len(wanted),
        "gui_matches": True,
    }


def geometry(doc):
    need(
        len(doc.Objects) == 647 and all("Invalid" not in o.State for o in doc.Objects),
        "Solve",
    )
    return {o.Name: o.Shape for o in doc.Objects if o.TypeId == "Part::Feature"}


def inventory(parent, doc):
    need(
        {o.Name for o in parent.Objects} == {o.Name for o in doc.Objects},
        "Object names",
    )
    for o in doc.Objects:
        prev = parent.getObject(o.Name)
        need(
            o.TypeId == prev.TypeId
            and o.Label == prev.Label
            and getattr(o, "Role", None) == getattr(prev, "Role", None),
            o.Name + " identity",
        )
        if hasattr(o, "Group"):
            need(
                [c.Name for c in o.Group] == [c.Name for c in prev.Group],
                o.Name + " members",
            )
        if o.TypeId == "Part::Feature":
            need(
                o.Visibility
                and o.getGlobalPlacement().isSame(prev.getGlobalPlacement(), 1e-7),
                o.Name + " placement",
            )
            need(o.Shape.isValid() and not o.Shape.isNull(), o.Name + " invalid shape")


def rings(s, z):
    rows = []
    for wire in s.slice(V(0, 0, 1), z):
        p = wire.discretize(Deflection=0.01)
        need(wire.isClosed() and (p[-1] - p[0]).Length < EPS, "Ring closure")
        rows.append([[v.x, v.y] for v in p[:-1]])
    need(rows, "Empty slice")
    return rows


def get_shape(z, name):
    shape = Part.Shape()
    shape.importBrepFromString(z.read(name + ".Shape.brp").decode())
    return shape


def control(sheet, expected, check):
    for mode, msg in [("missing", "Missing or unexpected"), ("damage", "Angled stop")]:
        scratch = copy.deepcopy(sheet)
        name = "Module_C2BMatingCheek"
        if mode == "missing":
            del scratch["parts"][name]
        else:
            max(p for r in scratch["parts"][name]["rings"] for p in r)[0] -= 0.5
        try:
            check(scratch, expected)
        except ValueError as e:
            need(msg in str(e), "Control failure " + str(e))
        else:
            raise ValueError("Accepted " + mode)


def profiles(old, new, h):
    check = runpy.run_path(str(MEASURE))["measure"]
    reports = []
    for key in REF:
        pair, layer = key.split("-")
        z = 1444 if layer == "Upper" else 1356
        sheet = {"name": key, "sha256": h, "parts": {}}
        plans = {}
        with ZipFile(PLANS / (key + ".FCStd")) as approved:
            for side in "AB":
                parts = []
                for suffix, role in [
                    ("MatingCheek", "Cheek"),
                    (layer + "Former", "Former"),
                ]:
                    name = f"Module_{pair}{side}{suffix}"
                    need(len(new[name].Solids) == 1, "Solid " + name)
                    reference = get_shape(approved, name)
                    parts.append({"name": name, "proposed": rings(reference, z)})
                    sheet["parts"][name] = {"role": role, "rings": rings(new[name], z)}
                plans[pair + side + layer] = {"parts": parts}
        reports.append(check(sheet, plans))
        if key == "C2-Upper":
            control(sheet, plans, check)
        print("Approved profiles", key, flush=True)
    return reports


def solids(old, new):
    rows = json.loads((DOC / "sections.json").read_bytes())["ends"]
    core = Part.makeBox(3000, 3500, 76, V(-50, -50, 1362))
    checks = []
    for pair in ("C1", "C2", "C3"):
        for side in "AB":
            module = pair + side
            name = "Module_" + module + "MatingCheek"
            a, b = old[name], new[name]
            need(
                abs(
                    a.Volume
                    - b.Volume
                    - sum(rows[module + k]["trim_mm3"] for k in ("Upper", "Lower"))
                )
                < EPS,
                "Net trim " + name,
            )
            before = a.common(core)
            after = b.common(core)
            need(
                abs(before.cut(after).Volume) < EPS
                and abs(after.cut(before).Volume) < EPS,
                "Centre body " + name,
            )
            for layer, z in [("Upper", 1438), ("Lower", 1350)]:
                band = Part.makeBox(3000, 3500, 12, V(-50, -50, z))
                with ZipFile(PLANS / (pair + "-" + layer + ".FCStd")) as approved:
                    ref = get_shape(approved, name)
                live = b.common(band)
                need(
                    abs(ref.cut(live).Volume) < EPS and abs(live.cut(ref).Volume) < EPS,
                    "Tongue solid " + name,
                )
            checks.append(module)
            print("Complete cheek", module, flush=True)
    return checks


def main(target, out):
    need(not out.exists(), "Fresh output")
    guard()
    h = digest(target)
    report = check_files(target)
    with tempfile.TemporaryDirectory() as tmp:
        opened = []
        try:
            for src, key in [(SOURCE, "Item4"), (target, "Item5")]:
                path = Path(shutil.copyfile(src, Path(tmp) / (key + ".FCStd")))
                need(digest(path) == digest(src), "Staging")
                opened.append(App.openDocument(str(path)))
                opened[-1].recompute()
            old, new = map(geometry, opened)
            need(len(new) == 372 and old.keys() == new.keys(), "Assembly inventory")
            report["profiles"] = profiles(old, new, h)
            report["centres_and_tongues"] = solids(old, new)
            inventory(*opened)
            report.update(
                objects=647,
                shapes=372,
                controls=["missing opposite cheek", "tilted stop"],
                sha256=h,
                source=digest(SOURCE),
                approved_plans=REF,
                FreeCAD=App.Version()[:3],
                OCCT=Part.OCC_VERSION,
                manufacturing="BLOCKED",
            )
        finally:
            for d in opened:
                App.closeDocument(d.Name)
    guard()
    need(digest(target) == h, "Model drift")
    out.write_text(json.dumps(report, indent=2) + "\n")
    print("PASS", h)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
