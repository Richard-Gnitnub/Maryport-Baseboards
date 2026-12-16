"""Add the two approved, relieved collar shoulders to the retained C3 assembly."""

import json
import shutil
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import FreeCAD as App
import Part
from parallel_web.preserve import equivalent

V = App.Vector
PARENT = Path("sources/Southeast/Curves_Assembly.FCStd")
REVIEW = Path("docs/perimeter-coverage")
PROBE = REVIEW / "probe.json"
LOCKS = {
    PARENT: "6f99c6f218020266f2842ce3211257f21da5f84b8d7e3e552bd4da79879e7b20",
    PROBE: "3b953162b66604e1a1f2cf82ab35f8b8eef3d7fc476fdebd20c748a1119fb229",
    REVIEW
    / "Collar-chamfer.svg": "380e5c515a5873e567baaeea099d96209b4bb5896a97c6c53e1d4cdb6c9fb1bf",
    REVIEW
    / "Collar-chamfer.json": "98176a7c3e3357f8a238ccb6c535d5be1c280fad4c1fe3a00cb9278d9e46f0d2",
}
SITES = {"Module_C1ACollar02", "Module_C2ACollar04"}
EPS = 1e-5


def need(value, message):
    if not value:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_inputs():
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Toolchain",
    )
    for path, pin in LOCKS.items():
        need(digest(path) == pin, "Changed reference " + str(path))


def shoulder(site):
    """Loft the 45 degree perimeter and remove only the new stock at the screw axes."""
    x, y = site["centre"]

    def wire(half_width, z):
        return Part.makePolygon(
            [
                V(x + u * half_width, y + v * half_width, z)
                for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]
            ]
        )

    slope = Part.makeLoft([wire(24.2, 1432), wire(26.2, 1434)], True, True)
    inside = Part.makeBox(48.4, 48.4, 4, V(x - 24.2, y - 24.2, 1431))
    reliefs = [
        Part.makeCylinder(4.8, 4, V(x + dx, y + dy, 1431))
        for dx, dy in site["flange_axes"]
    ]
    rib = slope.cut(inside).cut(reliefs).removeSplitter()
    need(
        rib.isValid()
        and len(rib.Solids) == 1
        and abs(rib.Volume - site["added_mm3"]) < EPS,
        "Shoulder volume",
    )
    return rib


def update(doc):
    plan = json.loads(PROBE.read_bytes())
    collars = {
        o.Name for o in doc.Objects if getattr(o, "Role", None) == "Square collar"
    }
    need(
        collars == SITES == {s["collar"] for s in plan["sites"]},
        "Square collar inventory",
    )
    for site in plan["sites"]:
        name = site["collar"]
        obj = doc.getObject(name)
        leg = doc.getObject(name.replace("Collar", "Leg")).Shape
        centre = leg.BoundBox.Center
        need((V(*site["centre"], centre.z) - centre).Length < EPS, "Moved leg")
        original = obj.Shape
        addition = shoulder(site)
        merged = original.fuse(addition).removeSplitter()
        need(merged.isValid() and len(merged.Solids) == 1, name)
        need(
            abs(merged.Volume - original.Volume - addition.Volume) < EPS,
            "Overlapping stock",
        )
        need(abs(leg.distToShape(merged)[0] - 0.2) < EPS, "Leg fit")
        obj.Shape = merged.Solids[0]
    doc.Comment = "Curved perimeter assembly with relieved square collar shoulders. Manufacturing blocked."
    doc.recompute()
    need(
        len(doc.Objects) == 647
        and not any("Invalid" in obj.State for obj in doc.Objects),
        "Recompute",
    )


def build(out):
    verify_inputs()
    out.mkdir()
    target = out / "Curves_Assembly.FCStd"
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        src = Path(shutil.copyfile(PARENT, Path(tmp) / "Parent.FCStd"))
        need(digest(src) == LOCKS[PARENT], "Parent copy")
        raw = Path(tmp) / "Maryport - Curved perimeters.FCStd"
        doc = App.openDocument(str(src))
        try:
            doc.recompute()
            update(doc)
            doc.saveAs(str(raw))
        finally:
            App.closeDocument(doc.Name)
        revised = {k + ".Shape.brp" for k in SITES}
        with (
            ZipFile(PARENT) as old,
            ZipFile(raw) as new,
            ZipFile(target, "x", compression=ZIP_DEFLATED) as saved,
        ):
            files = {n for n in old.namelist() if n.endswith(".brp")}
            need(
                len(files) == 372
                and revised < files
                and files == {n for n in new.namelist() if n.endswith(".brp")},
                "Shape inventory",
            )
            for name in old.namelist():
                if name in files - revised:
                    a, b = old.read(name), new.read(name)
                    need(a == b or equivalent(a, b), "Unexpected edit " + name)
                saved.writestr(
                    name,
                    (new if name in revised or name == "Document.xml" else old).read(
                        name
                    ),
                )
    verify_inputs()
    print("Saved", target, digest(target))


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
