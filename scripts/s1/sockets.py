"""Reproduce the 06B saved-path omission against the three registered DXF sections.

The four edge probes are necessary coverage checks. They cannot certify a finished
socket. The stronger historical failure proof excludes even the corner reliefs.
"""

import argparse
import json
import math
import sys
import xml.etree.ElementTree as XML
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engineering_integrity import ROOT, git, require
from r13.profile_checks import RADIUS, point_clearance, read_segments
from r14.plan import digest, stock
from verify_profile_controls import operations, prop

BASE = ROOT / "sources/R12/nine-sheet-holding-tabs/files"
R12 = "50ed8394b9545959834ef96bf0769f9196d6b78c331ad3e88791648c7a6feefc"
PARTS = ("06B-01", "06B-02")
PLAN = (
    "FixtureClearanceBores",
    "FixtureHeadSeats",
    "FixturePark",
    "ApprovedBores001",
    "InnerTabs06B_01",
    "InnerTabs06B_02",
    "Tabs06B_01",
    "Tabs06B_02",
)
# Original web finger centres in layout coordinates before the sheet transform.
POINTS = {
    "09B-03": (471.59659550805765, 1558.3333333333333),
    "01C-02": (471.5965283922572, 1781.666666666667),
}


# Include DXF registration, native arc endpoint error and parser chord error.
SOCKET_RADIUS = math.sqrt(2) * 13.231 / 2 + 0.001
ARC_ERROR = 0.005
CHORD_ERROR = 0.0005


def read(file, expected):
    raw = file.read_bytes()
    require(sha256(raw).hexdigest() == expected, "Unexpected input " + file.name)
    return raw


def plan(file, expected):
    return json.loads(read(BASE / (file + ".json"), expected))


def register():
    """Cross-check the locked 06B operation, fixing and opening schedules."""
    schedule = plan(
        "Approved_Features/FixingScheduleCoverage",
        "a91855d28af312ca159d4e13b2eb7fbe18c7a829997a479effe976134becb665",
    )
    cuts = plan(
        "Approved_Features/Feature_Cut_Plan",
        "53b0e2d5c67ba272461e4ac86d45a2069ed04629b6c9cd5ecd3f0288ee90d818",
    )
    op = plan("Approved_Openings", "eaa6e90afe0dae9587905677fa53321f4ce71f60a69d5640a21bb4ebfc1aaf28")
    rounds = plan("Approved_Features/RoundBoreOperations", schedule["source_bore_plan_sha256"])
    (job,) = [j for j in cuts["jobs"] if j["blank_id"] == "06B"]
    (opening,) = [j for j in op["projects"] if j["blank_id"] == "06B"]
    require(job["file_sha256"] == R12 and tuple(job["stage2_order"]) == PLAN[3:], "06B job identity")
    (bores,) = job["approved_bore_operations"]
    require(
        bores["operation"] == PLAN[3]
        and bores["depth_mm"] == -12
        and len(bores["bores"]) == 24
        and all(b["kind"] == "through" and b["diameter_mm"] == 3.5 for b in bores["bores"]),
        "Bore identity",
    )

    held = [a for a in rounds["held"] if a["part_id"] in PARTS]
    require(
        [a for a in rounds["supported"] if a["part_id"] in PARTS] == bores["bores"]
        and len(held) == 24
        and all(a["surface"] == "Cone" for a in held),
        "Bore schedule",
    )
    for part in PARTS:
        bb = [(b["x_mm"], b["y_mm"]) for b in bores["bores"] if b["part_id"] == part]
        require(len(set(bb)) == 12, "Distinct bores")
        for x in bb:
            require(
                sum(
                    m["part_id"] == part and math.dist(x, m["centreline_point_mm"][:2]) < 0.001
                    for m in held
                )
                == 1,
                "Cone registration",
            )
            for purpose in ("clearance", "head_seat"):
                require(
                    sum(
                        m["part_id"] == part
                        and m["purpose"] == purpose
                        and math.dist(x, m["blank_entry_xyz_mm"][:2]) < 0.001
                        for m in schedule["fixing_cuts"]
                    )
                    == 1,
                    "Fixing schedule registration",
                )

    return job, bores["bores"], opening, schedule, op["drawing_archive_sha256"]


def socket_sections(raw):
    """Recover the two existing relieved rectangular sockets on each reference layer."""
    data = {}
    for item in raw.decode().split("\n0\nLWPOLYLINE\n")[1:]:
        lines = item.splitlines()
        n = int(lines[7])
        if n != 140:
            continue
        require(
            lines[9] == "1" and lines[10 : 10 + 4 * n : 2] == ["10", "20"] * n,
            "Closed linear reference loop",
        )
        pts = [(float(lines[k + 1]), float(lines[k + 3])) for k in range(10, 10 + 4 * n, 4)]
        bounds = [(min(a), max(a)) for a in zip(*pts)]
        require(all(abs(b - a - 13.23) < 0.001 for a, b in bounds), "Socket relief envelope")
        data.setdefault(lines[3], []).append([(a + b) / 2 for a, b in bounds])
    require(
        set(data) == {"REF_SECTION_NEAR", "REF_SECTION_MID", "REF_SECTION_FAR"}
        and all(len(v) == 2 for v in data.values()),
        "Section inventory",
    )
    return data


def centres(archive_sha256):
    """Locate the original four slots in sheet coordinates using the assembly and DXF."""
    align = stock()
    archive = ROOT / "sources/R12/assembly-review/Maryport_R12_Closed_Perimeters_Review_Pack.zip"
    read(archive, archive_sha256)
    sockets = {}
    with ZipFile(archive) as z:
        for part in PARTS:
            m = align[part]
            t = m["rigid_transform"]
            dx, dy = m["envelope_mm"][:2]
            raw = z.read(m["source_dxf"])
            require(
                sha256(raw).hexdigest() == m["source_dxf_sha256"] and m["nest_rotation_deg"] == 0,
                "DXF origin",
            )
            layers = socket_sections(raw)
            for web, (x, y) in POINTS.items():
                p = [row[0] * x + row[1] * y + row[3] for row in t[:2]]
                require(
                    all(
                        sum(math.dist((a + dx, b + dy), p) < 0.001 for a, b in v) == 1
                        for v in layers.values()
                    ),
                    "DXF to sheet registration",
                )
                sockets[part + " " + web] = p
    require(len(sockets) == 4, "Incomplete socket registration")

    return sockets


def check_edges(paths, sockets):
    """Probe the middle of each 12.2 mm socket wall just above the far face.

    Require the swept edge to reach the wall within 0.01 mm, allowing for
    the registration and arc bounds above. A centre slug may remain.
    """
    expected = {part + " " + web for part in PARTS for web in POINTS}
    require(set(sockets) == expected, "Incomplete socket inventory")
    require(any(paths.values()), "No cutting paths")
    for key, (x, y) in sockets.items():
        for dx, dy in [(6.1, 0), (-6.1, 0), (0, 6.1), (0, -6.1)]:
            gap = min(point_clearance(seg, x + dx, y + dy, -11.95) for seg in paths.values() if seg)
            require(abs(gap) <= 0.01, "Missing or displaced socket wall " + key)


def saved_paths(file, revision):
    """Read only the linked operations in both jobs, including the fixture stage."""
    with ZipFile(file) as z:
        objects, _ = operations(z)
        root = XML.fromstring(z.read("Document.xml"))
        label = root.find("Properties/Property[@name='Label']/String").get("value")
        require(label == f"Maryport_{revision}_06B_Tabs", "Wrong 06B document")

        def link(obj, k):
            return prop(objects[obj], k).attrib["value"]

        def group(obj):
            return tuple(v.get("value") for v in prop(objects[obj], "Group").iter("Link"))

        def stationary(obj):
            p = prop(objects[obj], "Placement")
            coords = tuple(float(p.attrib[k]) for k in ("Px", "Py", "Pz", "Q0", "Q1", "Q2", "Q3"))
            require(coords == (0, 0, 0, 0, 0, 0, 1), "Unexpected placement " + obj)

        paths = {}
        path_hashes = {}
        for job_id, required in [("JobFixture", PLAN[:3]), ("Job", PLAN[3:])]:
            stationary(job_id)
            names = group(link(job_id, "Operations"))
            require(names == required, "Active operation order")
            (ctl,) = group(link(job_id, "Tools"))
            diameter = float(prop(objects[link(ctl, "Tool")], "Diameter").attrib["value"])
            require(abs(diameter - 3.175) < 1e-8, "Unexpected cutter")
            for name in names:
                stationary(name)
                active = objects[name].find("Properties/Property[@name='Active']/*")
                require(
                    link(name, "ToolController") == ctl
                    and (active is None or active.get("value") == "true"),
                    "Inactive or detached operation",
                )
                src = prop(objects[name], "Path").attrib["file"]
                raw = z.read(src)
                path_hashes[name] = sha256(raw).hexdigest()
                seg = read_segments(raw.decode())
                require(bool(seg) == (name != "FixturePark"), "Empty path or unexpected park cuts")
                paths[name] = seg
        require(len(list(prop(objects[PLAN[3]], "Base").iter("Link"))) == 24, "Through bore references")
    return paths, path_hashes


def measure(file, revision, sockets, bores):
    """Fail closed unless all locked omissions and all positive bore controls reproduce."""
    paths, path_hashes = saved_paths(file, revision)
    positives = [point_clearance(paths[PLAN[3]], b["x_mm"], b["y_mm"], -11.95) for b in bores]
    require(max(positives) < 0 and len(positives) == 24, "Known bore control failed")
    out = {}
    for key, p in sockets.items():
        out[key] = {}
        for depth in (0.0, -0.1, -6.0, -11.95):
            gap, nearest = min((point_clearance(seg, *p, depth), k) for k, seg in paths.items() if seg)
            out[key][str(depth)] = {"nearest": nearest, "centre_to_swept_edge_mm": round(gap, 6)}
            # Bound *all* possible socket-edge cuts, including an intact centre slug.
            # 13.231 mm square / 2 along diagonal plus registration, arc mismatch and chord error.
            require(
                gap > SOCKET_RADIUS + ARC_ERROR + CHORD_ERROR,
                "Socket perimeter within cutter reach at " + key,
            )
    return {
        "source_sha256": digest(file),
        "active_path_hashes": path_hashes,
        "active_order": list(paths),
        "bore_centre_controls_reached": len(positives),
        "socket_centre_coverage": "FAIL",
        "sockets_reached": 0,
        "measurements": out,
    }


def audit(r13=None):
    """Return historical failure evidence. Require identical active R13 paths if supplied."""
    require(RADIUS == 1.5875, "Tool radius")
    job, bores, opening, schedule, archive_sha = register()
    sockets = centres(archive_sha)
    file = BASE / job["path"]
    require(digest(file) == R12, "Unexpected R12 archive")
    reports = {"R12": measure(file, "R12", sockets, bores)}
    if r13 is not None:
        reports["R13"] = measure(Path(r13), "R13", sockets, bores)
        require(
            reports["R12"]["active_path_hashes"] == reports["R13"]["active_path_hashes"],
            "Different saved paths",
        )
    heads = [a for a in schedule["fixing_cuts"] if a["part_id"] in PARTS and a["purpose"] == "head_seat"]
    require(len(heads) == 24, "Countersink schedule")
    items = []
    for item in opening["openings"]:
        require(item["kind"] == "former_centre" and item["part_id"] in PARTS, "Opening identity")
        items.append(
            {
                "name": item["operation"],
                "holding_tabs": len(item["native_tabs_xyz"]),
                "width_mm": item["native_tab_width_mm"],
                "height_mm": item["native_tab_height_mm"],
            }
        )
    require(len(items) == 2, "Opening count")
    return {
        "commit": git("rev-parse", "HEAD").decode().strip(),
        "scope": "Historical 06B only, saved operation paths",
        "cam_recomputed": "NOT RUN",
        "trial_CAM": "NOT RUN",
        "manufacturing": "BLOCKED",
        "centre_openings": items,
        "through_bores": len(bores),
        "countersink_status": Counter(r["status"] for r in heads),
        "profile_archive_sha256": archive_sha,
        "registered_sheet_xy_mm": sockets,
        "socket_radius_limit_mm": SOCKET_RADIUS,
        "arc_chord_limit_mm": CHORD_ERROR,
        "arc_endpoint_limit_mm": ARC_ERROR,
        "programs": reports,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r13", type=Path, help="Optional 06B replay FCStd from R13/profiles/Sheet_06")
    print(json.dumps(audit(parser.parse_args().r13), indent=2, allow_nan=False))
