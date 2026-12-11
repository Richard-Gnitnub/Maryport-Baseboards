"""Verify recovered reference bytes and cut-list identity, not CAD/CAM."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "baselines" / "R12"
manifest = json.loads((BASE / "reference_manifest.json").read_text(encoding="utf-8"))
errors = []
for item in manifest["reference_files"]:
    path = BASE / "references" / item["name"]
    if not path.is_file():
        errors.append(f"Missing: {path.name}")
        continue
    data = path.read_bytes()
    if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
        errors.append(f"Reference changed: {path.name}")

if not errors:
    expected = manifest["cut_list"]
    with (BASE / "references" / "Maryport_R12_Approved_Cut_List.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != expected["rows"] or len({r["part_id"] for r in rows}) != len(rows):
        errors.append("Cut-list row count or unique part IDs changed")
    if {r["sheet"] for r in rows} != set(expected["sheets"]) | {"OFFCUT"}:
        errors.append("Sheet inventory changed")
    if sum(r["sheet"] == "OFFCUT" for r in rows) != expected["offcut_rows"]:
        errors.append("Offcut inventory changed")
    for row in rows:
        stock = expected["offcut_mm"] if row["sheet"] == "OFFCUT" else expected["stock_mm"]
        actual = [int(row[k]) for k in ("sheet_x_mm", "sheet_y_mm", "nominal_stock_mm")]
        if actual != stock:
            errors.append(f"Stock changed: {row['part_id']}")
    if Counter(r["operation"] for r in rows) != expected["operation_counts"]:
        errors.append("Operation inventory changed")

if errors:
    print("BLOCKED/FAIL: reference import integrity")
    for error in errors:
        print(error)
    raise SystemExit(1)
print("PASS: recovered reference import integrity only")
print("CAD/CAM regression and manufacturing release remain BLOCKED")
