"""Compare native delivery records with the independent owner decisions."""

import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "sources/Diamonds29"
BASE = ROOT / "sources/Perimeters/Curves_Assembly.FCStd"
DECISION = "a715b18398a51452b5b454586f7fa2157c7a97fd00f5c151721db97b012f04a6"
SEATS = ROOT / "docs/diamonds29/ParentSeats.json"
OMIT = "02A-03/08D-02"
KEEP = "01D-02/05D-10"

PINS = {
    "Sites.csv": "34aaee32c638e1345d5d516da7aad00f4735dfd8caa368f71ccf1cef64ce8d78",
    "manual.csv": "95efd78d9fac1d1a62f8eb4de71d9d4f2ca393e0c0c09b9e2ec07139bf2af512",
    "source.csv": "2762d6e6ceee96613bd18c9120e7b6c7aba9fc76349fe10a54ef33259c032e78",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parent_seats(path=SEATS):
    require(
        path.is_file()
        and not path.is_symlink()
        and hashlib.sha256(path.read_bytes()).hexdigest()
        == "6110bb91c59e5a013fefe01432a4c24e953433a867d1c570e4c81ac016671758",
        "Missing or altered parent seat schedule",
    )
    data = json.loads(path.read_bytes())
    require(
        data["assembly"] == hashlib.sha256(BASE.read_bytes()).hexdigest()
        and len(data["seats_mm"]) == 34,
        "Parent assembly mismatch",
    )
    return data["seats_mm"]


def rows(name, folder=HERE):
    p = folder / name
    require(not p.is_symlink(), "Linked register")
    require(
        hashlib.sha256(p.read_bytes()).hexdigest() == PINS[name],
        f"Reviewed register changed · {name}",
    )
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def selection():
    source = HERE / "selection.json"
    require(
        not source.is_symlink()
        and hashlib.sha256(source.read_bytes()).hexdigest() == DECISION,
        "Changed selection",
    )
    return json.loads(source.read_bytes())


def sites():
    result = {}
    for i, r in enumerate(rows("Sites.csv")):
        key = "/".join([r["X web"], r["Y web"]])
        require(key not in result, "Duplicate reference")
        result[key] = {
            "number": i + 1,
            "existing": r["Classification"] == "Existing",
            "module": r["Module"],
            "name": r["FreeCAD name"],
            "assembly": [float(r["X mm"]), float(r["Y mm"]), 1350],
            "panel": [90 + 143 * (i % 4), 100 + 145 * (i // 4), 0],
        }
    require(
        len(result) == 30
        and len({host for pair in result for host in pair.split("/")}) == 39,
        "Station reference",
    )
    require(
        result[OMIT]["number"] == 16 and result[KEEP]["number"] == 20,
        "Station numbering",
    )
    del result[OMIT]
    require(len({k for pair in result for k in pair.split("/")}) == 39, "Host scope")
    return result


def frame_counts(doc):
    """Historical checks retain 647 objects and 372 shapes. The extra 27 are specific."""
    extra = {v["name"] for v in sites().values() if not v["existing"]}
    names = {obj.Name: obj.TypeId for obj in doc.Objects}
    if "Trial29" not in names and not extra.intersection(names):
        return 647, 372
    require(
        names.get("Trial29") == "App::DocumentObjectGroup"
        and all(names.get(n) == "Part::Feature" for n in extra)
        and len(extra) == 26,
        "Diamond additions",
    )
    return 647 + 1 + len(extra), 372 + len(extra)


def objects(path):
    with ZipFile(path) as z:
        require(
            len(set(z.namelist())) == len(z.namelist()) and z.testzip() is None,
            "Duplicate or corrupt archive",
        )
        x = ET.fromstring(z.read("Document.xml"))
        objects = x.findall("ObjectData/Object")
        require(
            len(objects) == len({o.get("name") for o in objects}) > 0,
            "Native inventory",
        )
        for o in objects:
            member = o.find("Properties/Property[@name='Shape']/Part")
            if member is not None:
                require(
                    z.getinfo(member.get("file")).file_size > 0, "Empty native BRep"
                )
        return objects


def prop(o, name):
    x = o.find(f"Properties/Property[@name='{name}']")
    return x[0].get("value", "") if x is not None and len(x) else ""


def check_view(types, providers, role):
    shown = {v.get("name"): v for v in providers}
    require(
        len(shown) == len(providers) and set(shown) == set(types),
        "Missing or duplicate GUI record",
    )
    visible = {
        n
        for n, t in types.items()
        if t in {"Part::Feature", "App::Part", "App::DocumentObjectGroup"}
    }
    require(
        len(visible) == (432 if role == "assembly" else 30)
        and all(prop(shown[n], "Visibility") == "true" for n in visible),
        "Hidden review geometry",
    )
    if role == "panel":
        require(prop(shown["Stock"], "DisplayMode") == "2", "Panel stock hides plates")


def verify_view(path, role):
    with ZipFile(path) as z:
        types = {
            o.get("name"): o.get("type")
            for o in ET.fromstring(z.read("Document.xml")).findall("Objects/Object")
        }
        check_view(
            types,
            ET.fromstring(z.read("GuiDocument.xml")).findall(".//ViewProvider"),
            role,
        )


def registry(objs, role):
    result = {}
    for o in objs:
        pair = prop(o, "WebPair").replace(" ", "")
        if role == "assembly":
            if (
                prop(o, "Role") != "Internal gusset"
                and not pair
                and (
                    o.find("Properties/Property[@name='Shape']/Part") is None
                    or not any(
                        term in prop(o, "Label").lower()
                        for term in ("diamond", "gusset")
                    )
                )
            ):
                continue
            require(prop(o, "Role") == "Internal gusset", "Unclassified plate")
        elif o.get("name") == "Stock":
            continue
        require(pair and pair not in result, "Missing or duplicated web pairing")
        require(
            o.find("Properties/Property[@name='Shape']/Part") is not None,
            "Missing plate solid",
        )
        pose = o.find("Properties/Property[@name='Placement']")[0]
        number = (
            prop(o, "StationNumber")
            if role == "assembly"
            else o.get("name").removeprefix("Diamond")
        )
        result[pair] = {
            "number": number,
            "xyz": [float(pose.get("P" + axis)) for axis in "xyz"],
            "name": prop(o, "SiteName") if role == "panel" else prop(o, "Site"),
        }
    return result


def verify_sites(got, role):
    ref = sites()
    require(
        set(ref) == set(got),
        f"{role} · {len(set(ref) - set(got))} missing, {len(set(got) - set(ref))} unexpected",
    )
    for k, r in ref.items():
        expect = r["name"] if role == "panel" else r["module"]
        require(
            got[k]["number"] == f"{r['number']:02}"
            and got[k]["name"] == expect
            and math.dist(got[k]["xyz"], r[role]) < 0.0001,
            f"Wrong identity or centre · {k}",
        )


def inspect_sites(path, role):
    if not path.is_dir():
        data = registry(objects(path), role)
        if path != BASE:
            verify_view(path, role)
        return data
    require(role == "panel", "Please supply one assembly document")
    found = []
    inputs = list(path.rglob("*.FCStd"))
    for job in inputs:
        objs = objects(job)
        if any(
            prop(o, "WebPair") or o.get("name", "").startswith(("Gusset", "Diamond"))
            for o in objs
        ):
            found.append(objs)
    require(
        len(found) == 1,
        f"Expected one identifiable six-millimetre panel model. Found {len(found)} in {len(inputs)} native files.",
    )
    return registry(found[0], role)


def verify_svg(path):
    tree = ET.parse(path)
    ref = sites()
    # Approved 6 mm profile from the earlier 30-location drawing. An ID on an
    # empty drawing group alone is insufficient evidence of a plate or bore.
    for name, digest in {
        "plate": "6de8216a67316b9a95be380467079bb4c8195a431c4552fc1ecd2c21eff67cc9",
        "bore": "334112f72be0b7c8044ee298d2e3c64ab745183f71ad3f5d083b71fb751b48ce",
    }.items():
        shapes = tree.findall(f".//*[@id='{name}']")
        require(
            len(shapes) == 1
            and hashlib.sha256(shapes[0].get("d", "").encode()).hexdigest() == digest,
            "Missing or changed outline",
        )
    for label in ("data-crossing", "data-plate"):
        groups = tree.findall(f".//*[@{label}]")
        require(
            sorted(g.get(label) for g in groups) == sorted(ref),
            f"Missing or duplicated drawing station · {label}",
        )
        for g in groups:
            row = ref[g.get(label)]
            number = g.find("{*}text")
            require(
                number is not None and number.text == f"{row['number']:02}",
                "Drawing number",
            )
            if label == "data-plate":
                x, y, _ = row["panel"]
                layer = g.find("{*}g")
                require(
                    layer is not None
                    and {u.get("href") for u in layer.findall("{*}use")}
                    == {"#plate", "#bore"},
                    "Missing drawing geometry",
                )
                require(
                    layer.get("transform")
                    == f"translate({850 + 0.7 * x} {1084 - 0.7 * y}) scale(0.7 -0.7)",
                    "Shifted panel plate",
                )
            else:
                x, y, _ = row["assembly"]
                mark = g.find("{*}path")
                require(
                    mark is not None
                    and mark.get("d")
                    == f"M{46 + x * 0.273},{1144 - y * 0.273 - 24}l24,24 -24,24 -24,-24z",
                    "Shifted assembly marker",
                )
    require(
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "2f7b988b85278a8a7e63ced5cb1a2d67138cc25f1008ab15153d9716c18f307e",
        "Changed drawing presentation",
    )


def blank_ok(w, h):
    return 0 < w <= 610 and 0 < h <= 1220


def expected():
    source = rows("source.csv", ROOT / "sources/EightSheet")
    raw = {r["part_id"] for r in source}
    manual = {
        r["Original reference"] for r in rows("manual.csv", ROOT / "sources/EightSheet")
    }
    require(
        len(raw) == len(source) == 268
        and len(manual) == 107
        and manual
        == {r["part_id"] for r in source if r["role"] == "Raised track-bed riser"},
        "Unclassified primary references",
    )
    primary = raw - manual - {"07A-11", "07A-12", "02D-02", "02D-04", "09D-02", "L01"}
    require(
        len(primary) == 155
        and {p for key in sites() for p in key.split("/")} <= primary,
        "Lost host",
    )
    return primary


def check_ids(ids):
    require(
        Counter(ids) == Counter(expected()),
        "Wrong primary inventory or manual riser restored",
    )


def inspect_jobs(folder):
    ids = []
    oversize = {}
    sizes = {}
    for path in sorted(folder.glob("*.FCStd")):
        obj = objects(path)
        parts = [prop(o, "PartID") for o in obj if prop(o, "PartID")]
        require(parts, f"Unclassified job {path.name}")
        ids += parts
        stock = [
            o for o in obj if o.get("name").startswith("Stock") and prop(o, "Length")
        ]
        require(len(stock) == 1, f"Missing stock {path.name}")
        x, y, z = [
            float(prop(stock[0], field)) for field in ("Length", "Width", "Height")
        ]
        require(z == 12 and x > 0 and y > 0, "Wrong material")
        sizes[path.stem] = [x, y]
        if not blank_ok(x, y):
            oversize[path.stem] = [x, y]
    check_ids(ids)
    return {
        "jobs": len(sizes),
        "primary_parts": len(ids),
        "oversize": oversize,
        "status": "FAIL" if oversize else "PASS",
    }


def active():
    from perimeter_coverage.gate import candidates
    from square_ends.gate import digest

    owner = selection()
    frame, panel, drawing = [ROOT / owner[k] for k in ("frame", "panel", "drawing")]
    require(
        {p.name for p in HERE.iterdir()}
        == {"Sites.csv", "selection.json", "Frame.FCStd", "Panel.FCStd"}
        and all(p.is_file() and not p.is_symlink() for p in HERE.iterdir()),
        "Unclassified delivery input",
    )
    require(
        digest(BASE)
        == "0a81b098b9e510a7316c345bb35cb64dae32beccbeb4365a02ed2f318a46c687",
        "Wrong three-diamond reference",
    )
    # Every subsequent frame must be explicitly selected, never silently
    # hidden behind a passing inspection of this revision.
    require(
        set(candidates(ROOT)) == {BASE, frame}, "Missing or unclassified frame revision"
    )
    require(
        owner["purchase_limit_mm"] == [610, 1220]
        and owner["border_mm"] == 20
        and owner["plate_mm"] == 6,
        "Stock decision",
    )
    require(
        owner["removed"] == {"16": OMIT} and owner["exception"]["pair"] == KEEP,
        "Scope changed",
    )
    verify_sites(inspect_sites(frame, "assembly"), "assembly")
    verify_sites(inspect_sites(panel, "panel"), "panel")
    verify_svg(drawing)
    expected()
    return owner


def review_only(owner):
    require(
        owner["active_12mm_jobs"] == []
        and owner["primary_stock_status"] == "BLOCKED"
        and owner["toolpaths"] == "NOT RUN"
        and owner["manufacturing"] == "BLOCKED",
        "Unapproved primary selection or release",
    )


def accept_primary(measured):
    require(
        measured["status"] == "PASS"
        and not measured["oversize"]
        and measured["primary_parts"] == 155
        and measured["jobs"] > 0,
        "Stock exceeds 610 × 1220 mm or delivery incomplete",
    )
