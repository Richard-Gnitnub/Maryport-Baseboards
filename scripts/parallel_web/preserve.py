"""Retain Web 07 BReps exactly. Reject any non-roundoff difference first."""

from hashlib import sha256
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile

from parallel_web.criteria import PARTS
from web07.limits import CANDIDATE, MODEL, need


def inventory(package):
    names = package.namelist()
    need(
        len(set(names)) == len(names) and package.testzip() is None,
        "Damaged native archive",
    )
    data = ElementTree.fromstring(package.read("Document.xml")).find("ObjectData")
    objects = [obj.get("name") for obj in data]
    shapes = {
        obj.get("name"): sh.get("file")
        for obj in data
        if (sh := obj.find("Properties/Property[@name='Shape']/Part")) is not None
    }
    need(
        len(objects) == len(set(objects)) == 651
        and len(set(shapes.values())) == len(shapes) == 376
        and set(shapes.values()) == {f for f in names if f.endswith(".brp")}
        and PARTS <= shapes.keys(),
        "Incomplete assembly archive",
    )
    return set(objects), shapes


def equivalent(a, b):
    # The FreeCAD round-trip normalises direction cosines and sets the
    # Checked bit. Never accept missing records, moved features or topology.
    x, y = [s.replace(b"\n0101000\n", b"\n0111000\n").split() for s in (a, b)]
    return len(x) == len(y) and all(
        i == j or (b"." in i and b"." in j and abs(float(i) - float(j)) < 1e-10)
        for i, j in zip(x, y, strict=True)
    )


def retain(raw, target):
    need(sha256(MODEL.read_bytes()).hexdigest() == CANDIDATE, "Wrong Web 07 reference")
    with ZipFile(MODEL) as locked, ZipFile(raw) as candidate:
        objects, shapes = inventory(locked)
        need(inventory(candidate) == (objects, shapes), "Reassigned BRep")
        keep = {v for k, v in shapes.items() if k not in PARTS}
        for file in keep:
            a, b = locked.read(file), candidate.read(file)
            need(a == b or equivalent(a, b), "Unapproved change " + file)
        with ZipFile(target, "x", compression=ZIP_DEFLATED) as archive:
            for file in candidate.namelist():
                archive.writestr(
                    file, (locked if file in keep else candidate).read(file)
                )
        with ZipFile(target) as archive:
            need(
                all(
                    archive.read(f) == (locked if f in keep else candidate).read(f)
                    for f in candidate.namelist()
                ),
                "Archive transfer",
            )
