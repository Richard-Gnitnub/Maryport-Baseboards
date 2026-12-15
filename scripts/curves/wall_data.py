"""Independent stock and motion checks for the six corner wall substitutions."""

import json
from math import dist
from zipfile import ZipFile

from r13.profile_checks import RADIUS, check_material, read_segments
from r14 import cam
from r14.plan import digest, require
from s1 import rough, sheet
from verify_profile_controls import check_tabs, compare_fields, operations

# Part, original allowance origin, new length including 1 mm at each end,
# and original tab count. Two supports require separate 16 mm stock.
BLANKS = {
    "01D-05": (444.08, 20, 568, 6),
    "09C-01": (20, 20, 272, 6),
    "06D-05": (444.08, 20, 157, 4),
    "07D-04": (20, 126.02, 158, 4),
}
SUPPORTS = {"02D-02", "09D-02"}
WALLS = sorted(SUPPORTS | BLANKS.keys())
# X at outer corner, X at notch root, lower sheet Y, and assembly Y bounds.
TIPS = {
    "06D-09": (20.009962945, 31.237203870, 661.277, 2005, 2017),
    "06D-10": (20.009978142, 31.235845943, 767.297, 1323, 1335),
}
COUNTS = {"01D": 8, "09C": 9, "06D": 12, "07D": 15, "02D": 9, "09D": 4}
EPS = 0.000002


def read(path):
    require(path.is_file() and not path.is_symlink(), "Missing evidence " + path.name)
    return json.loads(path.read_bytes())


def jobs(results):
    """Resolve S1 replacements before R14 and R13 originals, using their own manifests."""
    r14 = results / "R14"
    r13 = results / "R13"
    flush = read(results / "Flush.json")
    hashes = read(r14 / "verified.json")["reports"]
    old = read(r13 / "verified.json")["reports"]
    plan = r14 / "cam/cam.json"
    holds = r13 / "profiles/profile.json"
    require(
        digest(plan) == hashes["cam/cam.json"]
        and digest(holds) == old["profiles/profile.json"]
        and flush["status"] == "PASS"
        and flush["manufacturing"] == "BLOCKED",
        "Parent wall evidence",
    )
    sequences = read(plan)["sequence"]
    paths = {}
    for part in WALLS:
        k = part[:3]
        (seq,) = [j for j in sequences if j["blank"] == k]
        prior = seq["sheet"]
        if k in ("02D", "06D", "07D"):
            prior = "FlushCheeks/Maryport_S1_" + k + "_Tabs.FCStd"
            require(flush["sheets"][k] == prior, "Missing S1 handoff")
            src = results / prior
            expected = flush["active_jobs"][prior]
        elif k == "01D":
            src = r14 / "cam" / prior
            expected = hashes["cam/" + prior]
        else:
            src = r13 / "profiles" / prior
            (expected,) = [
                r["sha256"] for r in read(holds)["jobs"] if r["path"] == prior
            ]
        stages = ["fixture_T1", "pause_secure_stock"]
        if k in ("02D", "06D", "09C"):
            stages += ["pause_change_to_T2", "collar", "pause_change_to_T1"]
        if k in ("01D", "02D", "07D"):
            stages += ["relief_T1", "pause_after_park"]
        require(
            src.is_file()
            and not src.is_symlink()
            and digest(src) == expected
            and seq["stages"] == stages + ["profile_T1"]
            and seq["park"] == [304.5 if k == "09C" else 303.5, 5, 10],
            "Stale wall setup " + k,
        )
        paths[part] = (
            src,
            dict(seq, supersedes=prior, sheet=f"Maryport_Curves_{k}_Tabs.FCStd"),
        )
    return paths


def positions(part):
    x, y, length, n = BLANKS[part]
    return [
        (round(a, 6), round(y + length * (2 * i + 1) / n, 6), -12.0)
        for a in (x - RADIUS, x + 100 + RADIUS)
        for i in range(n // 2)
    ]


def tabs(part, path, src, schedule):
    with ZipFile(path) as new, ZipFile(src) as old:
        before, order = operations(old)
        after, current = operations(new)
        key = rough.tab(part)
        require(
            key in order
            and current == [k for k in order if k != key or part not in SUPPORTS],
            "Missing or unexpected wall profile",
        )
        if part in SUPPORTS:
            suffix = part.replace("-", "_")
            require(
                set(before) - set(after)
                == {"Part" + suffix, "Clone001", "Profile" + suffix, key},
                "Superseded support stock",
            )
        for k in current:
            points = positions(part) if k == key else schedule[k]
            require(len(points) == len(schedule[k]), "Lost wall tabs")
            check_tabs(new, after[k], points)
            compare_fields(
                before[k],
                after[k],
                "Placement",
                "Base",
                "PartID",
                "ToolController",
                "Radius",
                "SegmentationFactor",
            )


def cheek(part, raw):
    """Witness each uninterrupted tangent across the former tongue, with 35 µm extra stock."""
    x, root, y, _, _ = TIPS[part]
    tangent = x - RADIUS - 0.035
    spans = []
    segments = read_segments(raw)
    for a, b in segments:
        if (
            min(a[0], b[0]) > root + RADIUS
            or max(a[1], b[1]) < y + 35
            or min(a[1], b[1]) > y + 65
        ):
            continue
        require(max(a[0], b[0]) <= tangent + EPS, "Notch still cut")
        if a[1] <= y + 35 and b[1] >= y + 65:
            require(
                max(abs(a[0] - tangent), abs(b[0] - tangent), abs(a[2] - b[2])) <= EPS,
                "Wrong cheek allowance",
            )
            spans.append(a[2])
    require(
        len(spans) == 8
        and all(abs(z + 1.5 * i) <= EPS for i, z in enumerate(spans, 1)),
        "Missing cheek pass",
    )
    check_material(part, segments)


def straight(part, raw):
    x, y, length, n = BLANKS[part]
    edges = (x - RADIUS, y - RADIUS, x + 100 + RADIUS, y + length + RADIUS)
    segments = read_segments(raw)
    require(segments, "Missing wall path")
    got = [min(a[k] for s in segments for a in s) for k in range(2)] + [
        max(a[k] for s in segments for a in s) for k in range(2)
    ]
    require(dist(edges, got) < 0.000004, "Wrong wall length or registration")
    # Keep full stock on both long edges and both ends throughout the rough cut.
    for a, b in segments:
        xx, yy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        if x <= xx <= x + 100 or y <= yy <= y + length:
            require(
                min(xx - edges[0], yy - edges[1], edges[2] - xx, edges[3] - yy) <= EPS,
                "Wall stock lost",
            )
    # Cross each end and each uninterrupted span between the holding tabs.
    # The independent stock replay checks the tabs themselves.
    stations = [
        y + 4,
        *[y + length * 2 * j / n for j in range(1, n // 2)],
        y + length - 4,
    ]
    for i, edge in enumerate(edges):
        k = i % 2
        for t in [x + 50] if k else stations:
            spans = [
                (a[2], b[2])
                for a, b in segments
                if min(a[1 - k], b[1 - k]) <= t < max(a[1 - k], b[1 - k])
                and max(abs(a[k] - edge), abs(b[k] - edge)) <= EPS
            ]
            require(
                len(spans) == 8
                and all(
                    abs(value + j * 1.5) <= EPS
                    for j, span in enumerate(spans, 1)
                    for value in span
                ),
                f"Missing rough wall pass {part} at {t}",
            )
    check_material(part, segments, [])


def retained(part, before, after):
    key = rough.tab(part)
    expected = before.copy()
    require(key in expected, "Unknown wall setup")
    if part in SUPPORTS:
        del expected[key]
    else:
        require(key in after, "Missing wall profile")
        straight(part, after[key])
        expected[key] = after[key]
    if part == "06D-05":
        for pid, (x, root, y, _, _) in TIPS.items():
            name = rough.tab(pid)
            cheek(pid, after[name])
            # Compare with R13/R14/S1, without the six local moves per depth.
            lines = expected[name].splitlines()
            keep = []
            for line in lines:
                words = line.split()
                if words and words[0] in ("G1", "G2", "G3"):
                    p = {w[0]: float(w[1:]) for w in words[1:]}
                    if (
                        x - 2 <= p.get("X", 0) <= root
                        and y + 37.5 - EPS <= p.get("Y", 0) <= y + 62.5 + EPS
                    ):
                        continue
                keep.append(line)
            require(len(lines) - len(keep) == 48, "Unknown original detour")
            expected[name] = "\n".join(keep) + "\n"
    require(list(after) == list(expected), "Wrong wall operation order")
    sheet.compare(expected, after)


def fixtures():
    return {j["blank_id"]: j for j in read(cam.SOURCE / "FixturePlan.json")["jobs"]}
