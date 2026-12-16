"""Inspect the recomputed assembly in an isolated FreeCAD Python process."""

import json
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

import FreeCAD as App
import Part
import shapely
from western import check_retained as audit

SOURCE = Path("sources/Southeast/Curves_Assembly.FCStd")
LOCK = "6f99c6f218020266f2842ce3211257f21da5f84b8d7e3e552bd4da79879e7b20"


def retained(doc, original, root):
    """Check the specific two-collar revision separately from general successor rules."""
    parent = SOURCE.read_bytes()
    audit.need(sha256(parent).hexdigest() == LOCK, "C3 reference changed")
    before, signatures = audit.open_native(parent, root / "Prior.FCStd")
    try:
        audit.check(before, doc, signatures)
        changes = sorted(k for k in signatures if signatures[k] != original[k])
        audit.need(
            changes == ["Module_C1ACollar02", "Module_C2ACollar04"], "Change scope"
        )
        return {
            "changed": changes,
            "unchanged": len(original) - len(changes),
            "parent": LOCK,
        }
    finally:
        App.closeDocument(before.Name)


def main(file, out, mode):
    from perimeter_coverage import collars, seats, webs

    audit.need(
        App.Version()[:3] == ["1", "1", "4"]
        and Part.OCC_VERSION == "7.8.1"
        and shapely.__version__ == "2.1.2",
        "Unexpected runtime",
    )
    data = file.read_bytes()
    report = {
        "assembly": sha256(data).hexdigest(),
        "mode": mode,
        "status": "PASS",
        "FreeCAD": App.Version()[:3],
        "OCCT": Part.OCC_VERSION,
        "Shapely": shapely.__version__,
        "checker": sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        doc, signatures = audit.open_native(data, root / "Layout.FCStd")
        try:
            if mode == "retained":
                report.update(retained(doc, signatures, root))
            else:
                check = {"webs": webs, "seats": seats, "collars": collars}[mode]
                report["module"] = sha256(Path(check.__file__).read_bytes()).hexdigest()
                try:
                    report.update(check.check(doc))
                except ValueError as exc:
                    if (
                        mode != "collars"
                        or file != SOURCE
                        or str(exc) != "Missing shoulder"
                    ):
                        raise
                    report.update(status="REJECTED AS EXPECTED", fault=str(exc))
        finally:
            App.closeDocument(doc.Name)
    audit.need(data == file.read_bytes(), "Source drift")
    with out.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
