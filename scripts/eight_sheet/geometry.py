"""Rebuild the 155 approved blank-coordinate solids from the registered sources."""

import csv
import hashlib
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "sources/EightSheet"
ASSEMBLY = ROOT / "sources/Perimeters/Curves_Assembly.FCStd"
ALIGNMENT = (
    ROOT
    / "sources/R12/nine-sheet-holding-tabs/files/Approved_Features/Feature_Source_Alignment.json"
)
SOURCE = DATA / "source.csv"
PLAN = DATA / "placements.json"
STOCK = DATA / "stock.json"
BOUNDS = DATA / "reference.json"
RETAINED = DATA / "retained.zip"
RISER = "Raised track-bed riser"
RETIRED = {"07A-11", "07A-12"}
SEPARATE = {"02D-02", "02D-04", "09D-02", "L01"}
TOL = 0.0001  # millimetres, matching the native review
# The two approved web moves are in assembly axes. Return each to its original
# datum before applying R12's rigid transform and the blank-local placement.
DATUM = {"02A-02": (-35, 0, 0), "01A-05": (0, -35.123312, 0)}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    """Reject substitutions before parsing native geometry or source transforms."""
    pins = {
        ASSEMBLY: "0a81b098b9e510a7316c345bb35cb64dae32beccbeb4365a02ed2f318a46c687",
        ALIGNMENT: "180f3ac8824d1c2768c89a0600e14fb6fb290ed3bc841c9567fa71bfced1b3a7",
        SOURCE: "2762d6e6ceee96613bd18c9120e7b6c7aba9fc76349fe10a54ef33259c032e78",
        PLAN: "41963f647c508aee4821fa23dd0dbf8f9b9997ef8aeba20c7ea468a5d2fb4ae9",
        STOCK: "2cfb654b141812b00fd471a5c4450d0679d5289b9a2fd64c3316f66f830fb9f9",
        BOUNDS: "b7735591add200b7f1d408d3c6528a05bff7b4a95a83edaa56c458939a10a495",
        RETAINED: "ba13e321bde6b46167a487634b0c9ca74cf759314c02230eec9e3ea72c12f352",
    }
    for path, expected in pins.items():
        require(
            not path.is_symlink() and digest(path) == expected,
            f"Changed source {path.name}",
        )
    return {path.name: value for path, value in pins.items()}


def inventory(cuts, plan, retained):
    """Keep legacy rough allowances. All other eligible IDs use current geometry."""
    risers = {k: v["cad_object"] for k, v in cuts.items() if v["role"] == RISER}
    require(len(risers) == len(set(risers.values())) == 107, "Riser inventory")
    require(
        {k for k, v in cuts.items() if "TrackRiser" in v["cad_object"]} == set(risers),
        "Riser roles",
    )
    require(
        {k for k, v in cuts.items() if v["role"] == "Collar packing"} == RETIRED
        and SEPARATE.issubset(cuts),
        "Excluded source roles",
    )
    ids = set(cuts) - RETIRED - SEPARATE - set(risers)
    require(len(cuts) == 268 and len(ids) == 155 and ids == set(plan), "CAM inventory")
    require(
        len(retained) == len(set(retained)) == 108 and ids.issuperset(retained),
        "Historical part inventory",
    )
    require(
        sum(cuts[k]["role"] == "Raised track bed" for k in ids) == 14
        and sum(cuts[k]["role"] == "Lift rib" for k in ids) == 11,
        "Retained support roles",
    )
    hosts = {k for k in ids if cuts[k]["role"] == "Perimeter former"}
    require(
        len(hosts) == 24 and hosts == {r["host"] for r in plan.values() if r["host"]},
        "Former inventory",
    )
    return ids - set(retained), hosts, risers


def sources():
    with SOURCE.open(encoding="utf-8-sig", newline="") as f:
        cuts = {row["part_id"]: row for row in csv.DictReader(f)}
    plan = json.loads(PLAN.read_bytes())
    with zipfile.ZipFile(RETAINED) as archive:
        retained = [name.removesuffix(".brep") for name in archive.namelist()]
    changed, hosts, risers = inventory(cuts, plan, retained)
    return cuts, plan, changed, hosts, risers


def dims(shape):
    b = shape.optimalBoundingBox(False, False)
    return [b.XMin, b.YMin, b.XMax, b.YMax, b.ZMin, b.ZMax]


def check_bounds(key, actual, expected):
    require(
        len(actual) == len(expected) == 6
        and all(abs(a - b) < TOL for a, b in zip(actual, expected)),
        f"Bounds drift {key}",
    )


def _current(cuts, changed, risers):
    import FreeCAD as App

    records = {r["part_id"]: r for r in json.loads(ALIGNMENT.read_bytes())["parts"]}
    targets = {k: cuts[k]["cad_object"] for k in changed | set(risers)}
    solids = {}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "Design.FCStd"
        shutil.copyfile(ASSEMBLY, path)
        doc = App.openDocument(str(path))
        try:
            snapshot = {
                k: dims(doc.getObject(name).Shape) for k, name in targets.items()
            }
            doc.recompute()
            require(
                len(doc.Objects) == 647
                and all("Invalid" not in o.State for o in doc.Objects),
                "Assembly recompute",
            )
            require(
                {o.Name for o in doc.Objects if getattr(o, "Role", "") == RISER}
                == {o.Name for o in doc.Objects if "TrackRiser" in o.Name}
                == set(risers.values()),
                "Native riser inventory",
            )
            for k, name in sorted(targets.items()):
                obj = doc.getObject(name)
                sh = obj.Shape.copy()
                check_bounds(k, dims(sh), snapshot[k])
                require(
                    len(sh.Solids) == 1 and sh.Volume > 0,
                    f"Invalid source {k}",
                )
                if k in risers:
                    require(
                        sh.isValid() and obj.Label == cuts[k]["label"],
                        f"Riser identity {k}",
                    )
                    continue
                ref = records[k]
                require(ref["cad_object"] == name, f"Alignment identity {k}")
                if k in DATUM:
                    sh.translate(App.Vector(*DATUM[k]))
                sh.transformShape(
                    App.Matrix(*(v for row in ref["rigid_transform"] for v in row)),
                    True,
                )
                solids[k] = sh
        finally:
            App.closeDocument(doc.Name)
        require(digest(path) == digest(ASSEMBLY), "Assembly bytes changed")
    return solids


def original_bounds(solids):
    """Check the registered source axes before re-zeroing can hide a bad datum."""
    bounds = {k: dims(sh) for k, sh in solids.items()}
    # Fingerprint of the 155 in-scope rows of the reviewed bounds.json (64434f4a).
    # One bin spans the native source tolerance of 0.00001 mm. Normalise signed zero.
    rounded = {k: [round(x, 5) or 0 for x in b] for k, b in bounds.items()}
    data = json.dumps(rounded, sort_keys=True, separators=(",", ":"), allow_nan=False)
    require(
        hashlib.sha256(data.encode()).hexdigest()
        == "94a4c2fa436d6f773637fa30383596d5d4ff5e272af7d05e1043131a7aac1562",
        "Original part dimensions or datum changed",
    )
    return bounds


def placed():
    """Return detached Part.Shape objects keyed by original ID, in mm from blank origin."""
    import FreeCAD as App
    import Part

    require(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Native toolchain",
    )
    inputs()
    cuts, plan, changed, _, risers = sources()
    expected = json.loads(BOUNDS.read_bytes())
    require(set(expected) == set(plan), "Reviewed bounds inventory")
    solids = _current(cuts, changed, risers)
    with zipfile.ZipFile(RETAINED) as archive:
        for k in sorted(set(plan) - changed):
            shape = Part.Shape()
            shape.importBrepFromString(archive.read(k + ".brep").decode())
            solids[k] = shape
    original = original_bounds(solids)
    for k, row in plan.items():
        shape = solids[k]
        volume = shape.Volume
        if row["angle"]:
            shape.rotate(App.Vector(), App.Vector(0, 0, 1), row["angle"])
        x, y = (dims(shape) if row["angle"] else original[k])[:2]
        shape.translate(App.Vector(row["x"] - x, row["y"] - y, 0))
        check_bounds(k, dims(shape), expected[k])
        require(
            shape.isValid()
            and shape.Solids
            and volume > 0
            and abs(shape.Volume - volume) < TOL,
            f"Invalid transformed solid {k}",
        )
    return solids
