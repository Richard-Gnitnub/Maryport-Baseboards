"""Replay the two 06B copies against the locked schedules and S1 opening contours."""

import json
import sys
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from r14.plan import require
from s1 import bridges, sheet, sockets
from verify_profile_controls import (
    check_tabs,
    compare_fields,
    compare_path,
    operations,
    reference_archive,
    tab_schedules,
)

FIXTURE_SHA = "137e47334de0949c9f17a871b86e7d0bab7f07acc7d3cb8f9beea4680e364664"


def _profiles(raw, source, trial, outer=None):
    """Compare saved tabs to the archived schedule. The flush trial also shifts four outer tabs."""
    with reference_archive() as package:
        schedule = tab_schedules(package)[source]
        retained = package.read(source)
    require(sha256(retained).hexdigest() == sockets.R12, "Wrong 06B baseline")
    with ZipFile(BytesIO(raw)) as candidate, ZipFile(BytesIO(retained)) as original:
        expected, tags = operations(original)
        actual, active = operations(candidate)
        require(
            active == tags and set(active) == set(schedule),
            "06B holding tab inventory changed",
        )
        for name in tags:
            if trial and (name.startswith("InnerTabs") or outer is not None):
                part = name[-6:].replace("_", "-")
                points = (
                    list(map(tuple, bridges.positions(part)))
                    if name.startswith("InnerTabs")
                    else outer[name]
                )
                compare_fields(
                    expected[name],
                    actual[name],
                    "Placement",
                    "Base",
                    "ToolController",
                    "PartID",
                    "Radius",
                    "SegmentationFactor",
                )
            else:
                points = schedule[name]
                compare_path(original, candidate, expected[name], actual[name])
            check_tabs(candidate, actual[name], points)


def replay(path, trial, order, inner_report, boundaries, outer=None):
    """Require valid source hashes before loading the retained stock replay."""
    job, _, opening, _, _ = sockets.register()
    (fixture,) = [
        row
        for row in sockets.plan("FixturePlan", FIXTURE_SHA)["jobs"]
        if row["blank_id"] == "06B"
    ]
    stage = fixture["fixture_stage"]
    require(
        fixture["path"] == job["path"]
        and fixture["file_sha256"] == sockets.R12
        and stage["before"] == list(sockets.PLAN[:3])
        and stage["after"] == list(sockets.PLAN[3:]),
        "06B fixture schedule changed",
    )
    operations_after = list(order)
    require(
        operations_after == sheet.order(trial)
        and operations_after[:1] == stage["after"][:1]
        and operations_after[-4:] == stage["after"][1:]
        and len(set(operations_after))
        == len(operations_after)
        == 5 + (8 if trial else 4),
        "06B slot order changed",
    )
    stage["after"] = operations_after
    raw = path.read_bytes()
    _profiles(raw, job["path"], trial, outer)
    openings = opening["openings"]
    if trial:
        bridges.verify(inner_report)
        require(set(boundaries) == set(sockets.PARTS), "06B missing revised contour")
        for row in openings:
            key = row["part_id"]
            row.update(
                native_boundary=boundaries[key],
                area_mm2=inner_report[key]["area_mm2"],
                native_tabs_xyz=bridges.positions(key),
            )

    # The caller verifies the locked R12 inventory before executing this module.
    directory = str(sockets.BASE / "Regression")
    sys.path.insert(0, directory)
    try:
        from stock_regression import run_one
    finally:
        sys.path.remove(directory)

    result = run_one((path.name, raw, fixture, openings))
    require(result["passed"], "06B stock check failed: " + str(result.get("failure")))
    features = result["features"]
    require(
        [row["operation"] for row in features] == operations_after[:-4]
        and all(row["floor_mm"] == -12 for row in features)
        and features[0]["openings"] == (28 if trial and outer is None else 24)
        and all(row["openings"] == 1 for row in features[1:]),
        "06B missing through-cuts in stock replay",
    )
    require(
        result["sha256"] == sha256(raw).hexdigest()
        and result["active_operation_names"] == operations_after
        and len(result["approved_openings"]) == 2
        and len(result["perimeters"]) == 2
        and len(result["fixture_stage"]["screws"]) == 6
        and len(result["cut_layers"]) == 7,
        "06B incomplete stock replay",
    )
    # The retained worker uses tuples for some stock points. Preserve a stable JSON form.
    return json.loads(json.dumps(result, allow_nan=False))
