"""Owner-approved item 4 dimensions and identity. Independent of the CAD builder."""

from hashlib import sha256
from xml.etree import ElementTree
from zipfile import ZipFile

from engineering_integrity import ROOT, read
from parallel_web.preserve import inventory
from web07.limits import need

PARENT = "d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17"
SOURCE = ROOT / "sources/ParallelWeb/Curves_Assembly.FCStd"
MODEL = ROOT / "sources/SquareCollar/Curves_Assembly.FCStd"
APPROVAL = "3c43df95ec2b831f86136d3c2ee09985c6a005b4"
REFERENCES = {
    str(SOURCE.relative_to(ROOT)): PARENT,
    "docs/square-collar/01-Collar-types.svg": "7fd5e347b92316399ff40ef10be9210f555822ebb54c63cda0717e3e131732de",
    "docs/square-collar/02-Square-collar-exploded.svg": "433473989697eadaaa3d4eb5c04c4c45e44fdbae763c284b1995deb19d742e70",
    "docs/square-collar/02-Square-collar-exploded.json": "70b3df3bb343b9172da03ef6c9bf6e0448f64014911456d9535aaf74444a4960",
    "docs/square-collar/probes.json": "a6cd23c3576b48d361805d54865162d68f4ddfb861ff63488836dd30ee953e30",
}
# The reference origin lies on the retained cheek, with depth directed into the module.
SITES = {
    "C1A": ("02", "JoinC1_S1_1", "Perimeter04_1", 421.128073, 2017, 1),
    "C2A": ("04", "JoinS1_C2_1", "Perimeter01_1", 421.128045, 1323, -1),
}
REMOVED = {
    "Module_" + k + t
    for k, (n, _, wall, *_) in SITES.items()
    for t in (wall, "Collar" + n + "Packing")
}
PARTS = {
    "Module_" + k + t
    for k, (n, panel, *_) in SITES.items()
    for t in ("UpperFormer", "LowerFormer", panel, "Leg" + n, "Collar" + n)
}
LEGS = {"Module_C1ALeg02", "Module_C2ALeg04"}
FIXINGS = {
    f"{mod}Perimeter{num}-G01-{layer}"
    for mod, num in [("C1", "04"), ("C2", "01")]
    for layer in ("Upper", "Lower")
}
PILOTS = {
    f"Collar Frame_{leg} wing {wing} at {z} mm"
    for leg in ("C1Leg02", "C2Leg04")
    for wing in (1, 2)
    for z in (14, 32, 50)
}
CONTROLS = [
    "missing sleeve",
    "wrong hand",
    "old lower notch",
    "lost flange pilot",
    "blocked bolt",
    "old cheek drilling",
    "shifted collar",
]


def locked(items=REFERENCES):
    for path, digest in items.items():
        need(sha256(read(ROOT, path)).hexdigest() == digest, "Changed input " + path)


def transition(old, new):
    objects, shapes = inventory(old)
    names = new.namelist()
    need(
        len(names) == len(set(names)) and new.testzip() is None,
        "Damaged square assembly",
    )
    entries = ElementTree.fromstring(new.read("Document.xml")).find("ObjectData")
    need(
        len(entries) == 647 and {o.get("name") for o in entries} == objects - REMOVED,
        "Object inventory",
    )
    actual = {
        o.get("name"): sh.get("file")
        for o in entries
        if (sh := o.find("Properties/Property[@name='Shape']/Part")) is not None
    }
    need(
        actual == {n: f for n, f in shapes.items() if n not in REMOVED}
        and set(actual.values()) == {n for n in names if n.endswith(".brp")},
        "Shape inventory",
    )
    return actual


def archive(model=MODEL):
    with ZipFile(SOURCE) as old, ZipFile(model) as new:
        actual = transition(old, new)
        changed = {k for k, v in actual.items() if old.read(v) != new.read(v)}
        need(PARTS - LEGS <= changed <= PARTS, "Unexpected BRep changes")
        need(len(actual.keys() - PARTS) == 362, "Untouched shape inventory")
        return sorted(changed)


def dimensions(key, row):
    _, _, _, x, y, sign = SITES[key]
    expected = {
        "centre": [x + 47, y + sign * 35],
        "shift": [-2.9, sign * 14.9, 0],
        "cheek_gap": 2,
        "web_gap": 2.25,
        "leg_to_sleeve": 0.2,
        "leg_to_B": 0.6,
        "sleeve_to_B_mm2": 645.12,
        "leg_to_A_mm2": 1095.452187,
        "flange_to_A_mm2": 66**2 - 40.4**2 - 4 * 3.141592653589793 * 1.6**2,
        "holes": [[u, v] for u in (19, 75) for v in (7, 63)],
        "bolts": [[u, v, z] for u, v in ((22.8, 35), (47, 59.2)) for z in (1382, 1412)],
        "pilot_depth": 9,
        "leg_height": 1438,
        "opening": 41.2,
        "mouth": 40.4,
        "glue_gap": 2.019151 if sign == 1 else 2.019127,
    }
    need(row.keys() == expected.keys(), "Missing site measurement " + key)

    def close(a, b):
        if isinstance(a, list):
            return (
                isinstance(b, list)
                and len(a) == len(b)
                and all(close(i, j) for i, j in zip(a, b))
            )
        return type(b) in (int, float) and abs(a - b) < 1e-5

    for name, value in expected.items():
        need(
            close(value, row[name]), "Wrong " + key + " " + name + " " + str(row[name])
        )


CANDIDATE = "5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3"
