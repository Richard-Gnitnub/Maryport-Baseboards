"""Verify the 28 native setup records and the saved Path payloads without FreeCAD."""

from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from eight_sheet.geometry import DATA, PLAN, STOCK, digest, require
from eight_sheet.plan import load, selection


def rosters():
    placements = load(PLAN)
    return {
        blank: (
            size[2:] + [12],
            sorted(k for k, v in placements.items() if v["blank"] == blank),
        )
        for blank, size in load(STOCK)["proposed"].items()
    }


def check_view(root, ids):
    """Part visibility and the CAM editor must persist in the desktop GUI."""
    views = {
        v.get("name"): v.find("Properties")
        for v in root.findall("ViewProviderData/ViewProvider")
    }
    visible = {
        name
        for name, props in views.items()
        if props is not None
        and props.find("Property[@name='Visibility']/Bool[@value='true']") is not None
    }
    models = {"Part" + k.replace("-", "_") for k in ids}
    proxy = "Property[@name='Proxy']/Python[@module='Path.Main.Gui.Job'][@class='ViewProvider']"
    require(
        len(views) == 2 * len(ids) + 7
        and models | {"TrialSeats", "Stock001", "Job"} <= visible
        and not any(n.startswith("Clone") for n in visible)
        and views["Stock001"].find("Property[@name='DisplayMode']/Integer[@value='2']")
        is not None
        and views["Job"].find(proxy) is not None
        and root.find("Camera") is not None
        and root.find("Camera").get("settings", "").startswith("OrthographicCamera"),
        "Invalid desktop setup",
    )


def saved_job(path, parts):
    """FreeCAD clears Job.Path on restore. Inspect the original bytes first."""
    try:
        with ZipFile(path) as archive:
            names = archive.namelist()
            require(
                len(names) == len(set(names))
                and [n for n in names if n.lower().endswith((".nc", ".gcode", ".tap"))]
                == ["Job.nc"]
                and archive.read("Job.nc") == b"",
                f"Saved motion in {path.name}",
            )
            tree = ET.fromstring(archive.read("Document.xml"))
            check_view(ET.fromstring(archive.read("GuiDocument.xml")), parts)
    except (KeyError, BadZipFile, ET.ParseError) as exc:
        raise ValueError(f"Damaged setup {path.name}") from exc
    objects = tree.findall("Objects/Object")
    paths = [o.get("name") for o in objects if o.get("type", "").startswith("Path::")]
    ids = tree.findall("ObjectData/Object/Properties/Property[@name='PartID']/String")
    files = tree.findall(
        "ObjectData/Object/Properties/Property[@type='Path::PropertyPath']/Path"
    )
    require(
        paths == ["Job"]
        and len(objects) == 2 * len(parts) + 7
        and sorted(i.get("value", "") for i in ids) == parts
        and [p.get("file") for p in files] == ["Job.nc"],
        f"Saved object inventory {path.name}",
    )


def check_record(blank, row, stock, ids):
    require(
        ids
        and row.get("parts") == row.get("clones") == ids
        and row.get("stock") == stock
        and row.get("trial_seats") == 6
        and row.get("tools") == row.get("operations") == row.get("commands") == 0
        and row.get("saved") is True
        and row.get("recomputed") is True,
        f"Wrong setup {blank}",
    )


def validate(output_dir):
    folder = Path(output_dir)
    pins = selection(DATA)["inputs"]
    expected = rosters()
    names = {"report.json"} | {f"{b}.FCStd" for b in expected}
    require(
        len(expected) == 28
        and {p.name for p in folder.iterdir()} == names
        and all(p.is_file() and not p.is_symlink() for p in folder.iterdir()),
        "Wrong setup files",
    )
    report = load(folder / "report.json")
    require(
        report.get("FreeCAD") == ["1", "1", "4"]
        and report.get("OCCT") == "7.8.1"
        and report.get("status") == "PASS"
        and report.get("manufacturing") == "BLOCKED"
        and all(
            report.get(k) == "NOT RUN"
            for k in ("toolpaths", "workholding", "simulation")
        )
        and report.get("placements_sha256") == pins["placements.json"]
        and report.get("stock_sha256") == pins["stock.json"]
        and set(report.get("jobs", {})) == set(expected),
        "Wrong setup report",
    )
    for blank, (stock, ids) in expected.items():
        row = report["jobs"][blank]
        check_record(blank, row, stock, ids)
        path = folder / f"{blank}.FCStd"
        require(digest(path) == row.get("sha256"), f"Changed file {blank}")
        saved_job(path, ids)
    return report
