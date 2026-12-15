"""Acceptance limits for the S1 fascia trial. All lengths are assembly mm."""

from math import dist, isfinite

from r14.plan import require
from r15 import acceptance
from run_s1 import FACES, WEBS

# Inner and outer front corners of the retained 12 mm cheeks, measured in
# the reviewed S1_Perimeter.FCStd at 2129619, outside the old 25 mm notches.
K, J = "Frame_S1JoinS1_C2", "Frame_S1JoinC1_S1"
CORNERS = {
    K: ((502.41381439466, 1347), (503.128044716609, 1335)),
    J: ((502.413279418543, 1993), (503.128073109285, 2005)),
}
REMOVED = "Frame_S1Perimeter01"
CHANGED = set(FACES) | set(CORNERS)
RETIRED = sorted(
    [
        "S1-corner-01",
        "S1-corner-03",
        *(f"S1Perimeter01-G0{i}-{side}" for i in (1, 2) for side in ("Upper", "Lower")),
    ]
)
CONTROLS = {"facing_present", "old_notch", "orphan_pilot", "interrupted_edge", "web_too_close"}


def inset(web, gap):
    require(abs(gap - 2.0) <= 0.001, "S1 web setback " + web)


def interfaces(rows):
    """Both layers must meet both cheeks and clear both unchanged web ends."""
    require(set(rows) == set(FACES), "Missing S1 glue edge")
    for row in rows.values():
        require(
            row["arcs"] == 5
            and 0 <= row["tangent_error"] < 1e-6
            and abs(row["mid_x_mm"] - 480.5) < 1e-5,
            "S1 curved profile",
        )
        tips = row["tips_mm"]
        require(
            tips.keys() == CORNERS.keys()
            and all(dist(tips[name], p) < 1e-5 for name, (p, _) in CORNERS.items()),
            "S1 cheek step",
        )
        gaps = row["setback_mm"]
        require(gaps.keys() == WEBS.keys(), "Missing S1 web")
        for web, gap in gaps.items():
            inset(web, gap)


def interference(pairs):
    """S1 is clear. Keep both documented prior contacts separate from the S1 result."""
    require(
        pairs["total"] == 1354
        and pairs["compared"] > 0
        and pairs["compared"] + pairs["bounding_box_rejections"] == 1354
        and pairs["new"] == 0
        and pairs["s1_door_contacts"] == 0,
        "S1 pair coverage",
    )
    lips = pairs["retained_door_overlaps"]
    require(
        set(lips) == {"LipWell", "LipWall"}
        and all(
            v["prior_mm3"] > 0
            and abs(v["prior_mm3"] - v["current_mm3"]) < 1.0e-5
            and len(v["centre_mm"]) == 3
            and all(map(isfinite, v["centre_mm"]))
            for v in lips.values()
        ),
        "Unreported or changed lip overlap",
    )


def assembly(report):
    interfaces(report["edges"])
    require(
        report["inventory"]
        == {
            "objects": 651,
            "physical": 340,
            "unchanged_physical": 336,
            "guides": 35,
            "groups": 63,
            "frame": 9,
            "changed": sorted(CHANGED),
            "removed": [REMOVED],
        },
        "S1 inventory",
    )
    require(report["controls"] == {k: "REJECTED" for k in CONTROLS}, "S1 negative controls")
    require(report["openings"] == 149 and report["routes"] == 23, "S1 wiring inventory")
    require(report["removed_fixings"] == RETIRED and report["fixings"] == 396, "S1 fixings")
    interference(report["pairs"])
    axes = {
        web + "_" + former: (end - 30, y, z)
        for web, end, y, _ in WEBS.values()
        for former, z in FACES.items()
    }
    access = report["access"]
    require(
        access["axes"].keys() == axes.keys()
        and all(dist(access["axes"][k], p) < 1e-6 for k, p in axes.items())
        and (
            access["driver_diameter_mm"],
            access["approach_mm"],
            access["shank_diameter_mm"],
            access["length_envelope_mm"],
        )
        == (8, 45, 3.5, 26),
        "S1 fixing access",
    )
    plate = report["plate"]
    require(
        plate["insertion_mm"] == 45
        and plate["fixing_centres"].keys() == acceptance.ARMS.keys()
        and set(plate["contacts_mm2"]) == {"03D-04", "09B-03"}
        and all(abs(a - acceptance.seat_area()) < 0.01 for a in plate["contacts_mm2"].values()),
        "S1 plate retention",
    )
