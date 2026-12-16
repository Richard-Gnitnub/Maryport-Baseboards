"""Reopen a staged item 4 assembly, then compare saved and recomputed sections."""

import argparse
import json
import sys
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import FreeCAD as App
import Part

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from web07.viewer.native import RULE, STOCK, WALLS, extract, need, section, verify

SITES = {"C1A": ("C1-02", "04"), "C2A": ("C2-04", "01")}
PLANES = {"Sleeve": 1405, "Flange": 1436, "Bolts": 1412, "Opening": 1356}


def survey(doc, registry, ends):
    need(len(doc.Objects) == 647, "Inventory mismatch")
    runs = extract(doc, registry, ends)
    for module, (number, wall) in SITES.items():
        prefix = "Module_" + module
        tail = number[-2:]
        name = prefix + "Collar" + tail
        need(
            doc.getObject(prefix + "Perimeter" + wall + "_1") is None
            and doc.getObject(name + "Packing") is None,
            "Retired support or packer",
        )
        row = runs[module]
        del row["wall"], row["clip"]
        detail = row["collar"] = {"id": number}
        for key, part in (("leg", prefix + "Leg" + tail), ("sleeve", name)):
            obj = doc.getObject(part)
            need(
                obj is not None and len(obj.Shape.Solids) == 1 and obj.Shape.isValid(),
                "Leg or sleeve",
            )
            b = obj.Shape.optimalBoundingBox(False)
            detail[key] = {
                "name": obj.Name,
                "box": [
                    round(v, 6)
                    for v in (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)
                ],
                **{label: section(obj.Shape, z) for label, z in PLANES.items()},
            }
    return runs


def main(source, digest, out):
    verify(STOCK, "180f3ac8824d1c2768c89a0600e14fb6fb290ed3bc841c9567fa71bfced1b3a7")
    verify(RULE, "ddeb71a3002399b6810b6e390060920e4a576011287fdc6404632de6f86a6d87")
    verify(source, digest)
    need(
        App.Version()[:3] == ["1", "1", "4"] and Part.OCC_VERSION == "7.8.1",
        "Native runtime",
    )
    registry = {
        p["cad_object"]: p["part_id"] for p in json.loads(STOCK.read_bytes())["parts"]
    }
    for run, part in WALLS.items():
        if run not in SITES:
            number = "04" if run.startswith("C1") else "01"
            registry[f"Module_{run}Perimeter{number}_1"] = part
    ends = json.loads(RULE.read_bytes())["ends"]
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / source.name
        copyfile(source, path)
        verify(path, digest)
        doc = App.openDocument(str(path))
        before = survey(doc, registry, ends)
        doc.recompute()
        after = survey(doc, registry, ends)
        need(before == after, "Sections changed on recomputation")
        App.closeDocument(doc.Name)
    verify(source, digest)
    with out.open("x") as stream:
        json.dump(
            {
                "sha": digest,
                "runs": after,
                "freecad": "1.1.4",
                "occt": Part.OCC_VERSION,
                "recomputation": "PASS",
            },
            stream,
            separators=(",", ":"),
            allow_nan=False,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("digest")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    main(args.source, args.digest, args.out)
