"""Select the owner's eight-sheet nesting and reconcile the independent registers."""

import csv
import hashlib
import json
from zipfile import ZipFile

from eight_sheet import geometry
from eight_sheet.geometry import DATA, digest, require

SELECTION = "abadbd016fde2e953ad1108fdb1ebcba2f43ede5a4f7c0e85777cdb27da80584"
BOUNDS = ("Min X", "Min Y", "Max X", "Max Y", "Z min", "Z max")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key and key not in result, f"Duplicate or missing ID {key!r}")
        result[key] = value
    return result


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def register(path, key):
    with path.open(encoding="utf-8-sig", newline="") as lines:
        return unique((row[key], row) for row in csv.DictReader(lines))


def selection(folder):
    """Approval is for the nesting only. Never promote any historical paths."""
    path = folder / "selection.json"
    require(not folder.is_symlink() and not path.is_symlink(), "Linked selection")
    require(digest(path) == SELECTION, "Changed owner selection")
    owner = load(path)
    for name, expected in owner["inputs"].items():
        source = folder / name
        require(
            not source.is_symlink() and digest(source) == expected, f"Changed {name}"
        )
    require(
        {f.name for f in folder.iterdir()} == set(owner["inputs"]) | {path.name},
        "Unclassified CAM source",
    )
    return owner


def retained_shapes(folder):
    """Each retained BRep must come from its own part in the original blank."""
    expected = {}
    for blank, source in load(folder / "retained.json").items():
        for key, (member, checksum) in source["members"].items():
            require(key.startswith(blank + "-") and key not in expected, key)
            require(member == "Part" + key.replace("-", "_") + ".Shape.brp", key)
            expected[key] = checksum
    with ZipFile(folder / "retained.zip") as archive:
        require(
            sorted(archive.namelist()) == sorted(k + ".brep" for k in expected),
            "Unexpected or missing shape",
        )
        for key, value in expected.items():
            actual = hashlib.sha256(archive.read(key + ".brep")).hexdigest()
            require(actual == value, f"Wrong solid {key}")
    return set(expected)


def sheets(stock, blanks):
    """Reconstruct each parent with its saw losses, including the two unsplit tops."""
    require(
        stock["sheet"] == [1220, 2440, 12]
        and stock["sheet_count"] == 8
        and stock["cut_area"] == [680, 1480]
        and stock["kerf"] == 4
        and stock["edge"] == 20
        and stock["gap"] == 6
        and stock["origin"] == "lower left of parent sheet"
        and stock["grain"] == "Y"
        and stock["units"] == "mm"
        and stock["separate_lip_offcut"] == [270, 900, 10],
        "Stock specification",
    )
    spare = {}
    names = set()
    for index in range(1, 9):
        sheet = f"{index:02}"
        y = 0
        rows = ("AB",) if index in (3, 4) else ("AB", "CD")
        for row in rows:
            keys = [sheet + letter for letter in row]
            names.update(keys)
            left, right = [blanks[k] for k in keys]
            require(
                left[:2] == [0, y]
                and left[3] == right[3]
                and right[:2] == [left[2] + 4, y]
                and right[0] + right[2] == 1220,
                f"Saw split {sheet} {row}",
            )
            for x0, y0, width, height in (left, right):
                require(0 < width <= 680 and 0 < height <= 1480, "Blank travel")
            y += left[3] + 4
        if index <= 4:
            require(y < 2440, f"Offcut lost on {sheet}")
            suffix = "E" if index <= 2 else "CD"
            spare[sheet + suffix] = [0, y, 1220, 2440 - y]
        else:
            require(y == 2444, f"Sheet length {sheet}")
    require(
        set(blanks) == names and stock["unused_stock"] == spare,
        "Blank or spare inventory",
    )


def manual_parts(manual, risers, cuts, plan):
    require(set(manual) == set(risers) and set(manual).isdisjoint(plan), "Manual scope")
    beds = {k for k in plan if cuts[k]["role"] == "Raised track bed"}
    interfaces = set()
    for key, row in manual.items():
        require(
            row["CAD reference"] == risers[key]
            and row["Count"] == "1"
            and row["Disposition"] == "Owner fabrication, exclude from CAM"
            and row["Model height (mm)"] == "38"
            and row["Model thickness (mm)"] == "12"
            and float(row["Model length (mm)"]) > 0,
            f"Riser identity {key}",
        )
        interfaces.update(row["Supports panel IDs"].split(" | "))
    require(interfaces == beds and len(beds) == 14, "Track bed interfaces")
    notes = {
        key: row["Special geometry and fit for review"] for key, row in manual.items()
    }
    for key, count in {
        "03D-08": 1,
        "07B-16": 2,
        "05D-08": 2,
        "03B-04": 1,
        "09C-07": 2,
    }.items():
        require(f"{count} transverse foot relief" in notes[key], f"Foot relief {key}")
    require("Ø7 × 0.5 mm underside pocket" in notes["03B-04"], "Riser pocket")
    for key in ("08B-07", "08B-09"):
        require("4.624 mm² unsupported" in notes[key], f"S1 advisory {key}")
    for key in ("01A-03", "03B-05"):
        require("current assembly position" in notes[key], f"Riser position {key}")


def placements(plan, bounds, cuts, rows, hosts, blanks, depth):
    require(set(rows) == set(bounds) == set(plan), "Part register")
    require({p["blank"] for p in plan.values()} == set(blanks), "Blank assignment")
    gaps = {}
    for key, pos in plan.items():
        row = rows[key]
        n, host = pos["blank"], pos["host"]
        x, y, u, v, z0, z1 = bounds[key]
        w, h = blanks[n][2:]
        require(
            row["CAD reference"] == cuts[key]["cad_object"]
            and row["Proposed eight-sheet blank"] == n
            and float(row["Turn CCW from original job (deg)"]) == pos["angle"]
            and (row["Inside former"] or None) == host,
            f"Part identity or pose {key}",
        )
        require(
            all(
                abs(float(row[field + " (mm)"]) - value) <= 0.000006
                for field, value in zip(BOUNDS, bounds[key])
            )
            and abs(x - pos["x"]) < 0.0001
            and abs(y - pos["y"]) < 0.0001
            and min(x, y, w - u, h - v) >= 19.9999
            and x < u
            and y < v,
            f"Placement bounds {key}",
        )
        require(
            abs(z1) < 0.0001
            and abs(z0 + (12.04 if key in depth else 12)) < 0.0001
            and row["Check model depth"] == ("Check" if key in depth else ""),
            f"Depth flag {key}",
        )
        if host:
            require(
                key not in hosts
                and host in hosts
                and plan[host]["blank"] == n
                and row["Position"] == "nested",
                f"Opening {key}",
            )
            gaps[key] = float(row["Opening wall gap (mm)"])
        else:
            require((row["Position"] == "former") == (key in hosts), f"Former {key}")
    require(len(gaps) == 60 and min(gaps.values()) >= 12, "Opening clearance")
    return gaps


def reconcile(plan, stock, gaps, hosts, formers, registers):
    require(set(registers) == set(stock) and set(formers) == hosts, "Setup inventory")
    jobs = {}
    for name, row in registers.items():
        ids = row["Part IDs"].split(" | ")
        expected = sorted(k for k, p in plan.items() if p["blank"] == name)
        require(
            sorted(ids) == expected
            and int(row["Part count"]) == len(ids)
            and int(row["Inside openings"]) == sum(k in gaps for k in ids)
            and row["Sheet"] == name[:2]
            and [int(row[x + " (mm)"]) for x in ("Min X", "Min Y", "Width", "Length")]
            == stock[name],
            f"Blank register {name}",
        )
        jobs[name] = {"stock_xywh_mm": stock[name], "part_ids": ids}
    for key, row in formers.items():
        ids = row["Retained part IDs"].split(" | ")
        expected = sorted(k for k, p in plan.items() if p["host"] == key)
        require(
            expected
            and sorted(ids) == expected
            and int(row["Occupants"]) == len(ids)
            and row["Proposed blank"] == plan[key]["blank"]
            and abs(
                min(gaps[k] for k in ids) - float(row["Minimum native wall gap (mm)"])
            )
            < 0.00006,
            f"Occupants {key}",
        )
    return jobs


def verify():
    owner = selection(DATA)
    geometry.inputs()
    stock = load(DATA / "stock.json")
    require(
        stock["head"] == owner["design_revision"]
        and stock["csv_sha256"] == owner["inputs"]["source.csv"]
        and digest(geometry.ASSEMBLY) == owner["design_sha256"],
        "Wrong design or cut list",
    )
    blanks = stock[owner["stock_key"]]
    sheets(stock, blanks)
    cuts = register(DATA / "source.csv", "part_id")
    plan = load(DATA / "placements.json")
    _, hosts, risers = geometry.inventory(cuts, plan, retained_shapes(DATA))
    manual_parts(
        register(DATA / "manual.csv", "Original reference"), risers, cuts, plan
    )
    gaps = placements(
        plan,
        load(DATA / "reference.json"),
        cuts,
        register(DATA / "parts.csv", "Reference ID"),
        hosts,
        blanks,
        owner["check_depth"],
    )
    jobs = reconcile(
        plan,
        blanks,
        gaps,
        hosts,
        register(DATA / "formers.csv", "Former ID"),
        register(DATA / "blanks.csv", "Blank"),
    )
    return {
        "decision": owner["decision"],
        "selection_sha256": SELECTION,
        "placements_sha256": owner["inputs"]["placements.json"],
        "stock_sha256": owner["inputs"]["stock.json"],
        "sheets": stock["sheet_count"],
        "blanks": len(jobs),
        "parts": len(plan),
        "manual": len(risers),
        "nested": len(gaps),
        "openings": len(hosts),
        "jobs": jobs,
        "check_depth": owner["check_depth"],
        "toolpaths": owner["toolpaths"],
        "manufacturing": owner["manufacturing"],
    }
