"""MP-GEO-002. Validate item 3a against the reviewed layout and render an offline page."""

import argparse
import json
import math
import re
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TEMPLATE = HERE / "review.html"
PREVIOUS = ROOT / "sources/Web07"
PARENT = "9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6"
DRAWING = ROOT / "docs/c2-parallel/C2A-Web08-parallel.json"
LAYERS = ("Upper", "Lower")
AFFECTED = {
    "UpperFormer",
    "LowerFormer",
    "Web01_1",
    "Web02_1",
    "Web08_1",
    "Perimeter03_1",
}
# Upper and lower centre stations remain fixed relative to the new end, not the room.
STATIONS = {"Upper": (10, 25, 40), "Lower": (10, 33, 56)}
LABELS = ("title", "note", "kind")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def locked(path, digest):
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == digest, "Viewer reference changed " + path.name)
    return raw


def embedded(page, template):
    prefix, suffix = template.split(b"__DATA__")
    need(page.startswith(prefix) and page.endswith(suffix), "Viewer template")
    return json.loads(page[len(prefix) : -len(suffix)])


def reviewed():
    page = locked(
        PREVIOUS / "Curves.html",
        "e2f0f2979c30fb2b4be3ee0f009c3b99d8559c1b9d63f55f8d418d770a70b953",
    )
    template = locked(
        ROOT / "scripts/web07/viewer/review.html",
        "c9bec27664723ecf0d37b709f4045e95101ce583fa404ea0118f26c67170aec5",
    )
    result = embedded(page, template)
    need(result["sha"] == PARENT, "Web 07 reference")
    return result


def native_record(page):
    record = embedded(page, TEMPLATE.read_bytes())
    record.pop("clearance", None)
    return strip_labels(record)


def retained():
    return strip_labels(reviewed())


def strip_labels(record):
    for row in record["runs"].values():
        for end in row["ends"].values():
            for layer in LAYERS:
                for key in LABELS:
                    del end[layer][key]
    return record


def limits():
    data = json.loads(
        locked(
            DRAWING, "b67321e78042c99f51ce10ffbc7b944ab52f5004990e4b89751fd04a3b6723ba"
        )
    )
    need(
        data["cad_sha256"] == PARENT
        and data["changed"] == ["C2A08"]
        and data["fixed"] == ["C2B03"]
        and data["minimum_mm"] == 40
        and data["target_mm"] == 50,
        "Parallel decision",
    )
    return {entry["web"]: entry for entry in data["webs"]}


def loops(path):
    """Read horizontal XY cuts. SVG has negative Y for the view from above."""
    for chain in re.findall(r"M([^Z]+)Z", path):
        yield [
            (float(x), -float(y))
            for x, y in (point.split(",") for point in chain.split())
        ]


def bounds(points):
    x, y = zip(*points, strict=True)
    return min(x), min(y), max(x), max(y)


def centres(path):
    for ring in loops(path):
        x0, y0, x1, y1 = bounds(ring)
        yield (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0


def aligned(values, reference):
    # The native viewer serialises each profile coordinate to 0.001 mm.
    return all(abs(a - b) <= 0.00051 for a, b in zip(values, reference, strict=True))


def crossing_profiles(parts, original, shift):
    """At Z 1417 the crossing gaps and rear mortise move with the web."""
    for name in ("Web01_1", "Web02_1", "Perimeter03_1"):
        target = []
        for ring in loops(original[name]["context"]):
            x0, y0, x1, y1 = bounds(ring)
            # Keep the old relief widths. Every other stock interval is fixed.
            target.append(
                (
                    x0,
                    y0 + shift if abs(y0 - 673.5) < 0.11 else y0,
                    x1,
                    y1 + shift if abs(y1 - 661.5) < 0.11 else y1,
                )
            )
        actual = [bounds(ring) for ring in loops(parts[name]["context"])]
        need(
            len(actual) == len(target)
            and all(
                aligned(a, b)
                for a, b in zip(sorted(actual), sorted(target), strict=True)
            ),
            "Moved crossing profile " + name,
        )


def registration(parts, x, y):
    lower_y, upper_y = y - 6, y + 6
    need(
        aligned(
            bounds([p for ring in loops(parts["Web08_1"]["context"]) for p in ring]),
            [0, lower_y, x, upper_y],
        ),
        "Web 08 context",
    )
    for layer, (front, pilot, rear) in STATIONS.items():
        web = list(centres(parts["Web08_1"][layer]))
        rail = list(centres(parts[layer + "Former"][layer]))
        # Reject leftovers from the retained location even if every new cut is present.
        for d in (front, pilot, rear):
            need(
                not any(
                    abs(u - (622.500038 - d)) < 0.015 and abs(v - 667.5) < 0.015
                    for u, v, _, _ in rail
                ),
                "Obsolete Web 08 cut " + layer,
            )
        for d in (front, rear):
            need(
                sum(aligned(c, [x - d, y, 12, 12]) for c in web) == 1,
                "Finger section " + layer,
            )
            need(
                sum(
                    aligned(c[:2], [x - d, y]) and 12 < c[2] < 15 and 12 < c[3] < 15
                    for c in rail
                )
                == 1,
                "Former slot " + layer,
            )
        # A chordal approximation may miss the four extrema. Every sampled
        # bore vertex is still on the registered circle before XY rounding.
        need(
            sum(
                len(ring) >= 12
                and all(
                    abs(math.hypot(u - x + pilot, v - y) - 1.75) < 0.00072
                    for u, v in ring
                )
                for ring in loops(parts[layer + "Former"][layer])
            )
            == 1,
            "Former bore " + layer,
        )


def verify(record, digest):
    old = retained()
    want = limits()
    need(
        set(record) == set(old)
        and digest != PARENT
        and re.fullmatch("[0-9a-f]{64}", digest)
        and record["sha"] == digest,
        "Native identity",
    )
    need(
        all(record[k] == old[k] for k in ("freecad", "occt", "recomputation")),
        "Native replay",
    )
    runs = record["runs"]
    need(set(runs) == set(old["runs"]), "Run inventory")
    for key, row in runs.items():
        ref = old["runs"][key]
        need(
            set(row) == set(ref)
            and (row["wall"], row["clip"]) == (ref["wall"], ref["clip"]),
            "Run identity " + key,
        )
        need(set(row["ends"]) == set(ref["ends"]), "End inventory " + key)
        for num, end in row["ends"].items():
            code = key + num
            base = ref["ends"][num]
            need(
                set(end) == set(base)
                and end["id"] == base["id"]
                and end["axis"] == base["axis"],
                "End identity " + code,
            )
            tip = want[code]["proposed"] if code in want else base["tip"]
            need(end["tip"] == tip, "Tip " + code)
            if code != "C2A08":
                need(end == base, "Retained joint " + code)
                continue
            for layer, (front, pilot, rear) in STATIONS.items():
                data = end[layer]
                need(
                    set(data) == {"fingers", "pilots", "inset"}
                    and 1.95 <= data["inset"] <= 2.05,
                    "Setback " + layer,
                )
                need(
                    len(data["pilots"]) == 1
                    and abs(data["pilots"][0] - pilot) < 0.0001,
                    "Pilot " + layer,
                )
                need(
                    len(data["fingers"]) == 2
                    and all(
                        abs(at - expected) < 0.0001 and width == 12
                        for (at, width), expected in zip(
                            data["fingers"], (front, rear), strict=True
                        )
                    ),
                    "Finger " + layer,
                )
        need(len(row["parts"]) == len(ref["parts"]), "Part inventory " + key)
        for part, prior in zip(row["parts"], ref["parts"], strict=True):
            name = prior["name"]
            need(
                set(part) == set(prior)
                and all(part[k] == prior[k] for k in ("id", "role", "name")),
                "Part fields " + name,
            )
            if key != "C2A" or name not in AFFECTED:
                need(part == prior, "Retained section " + key + name)
                continue
            for field in set(part) & {"Upper", "Lower", "context"}:
                vector = part[field]
                need(
                    re.fullmatch(r"(?:M[0-9 .,-]+Z)+", vector)
                    and vector.count("M") == vector.count("Z"),
                    "Invalid SVG section " + name,
                )
                if name in ("Web08_1", "UpperFormer", "LowerFormer"):
                    need(
                        vector and vector != prior[field],
                        "Stale section " + name + field,
                    )
    a, b = want["C2A08"], want["C2B03"]
    x, y = runs["C2A"]["ends"]["08"]["tip"]
    u, v = runs["C2B"]["ends"]["03"]["tip"]
    parts = {p["name"]: p for p in runs["C2A"]["parts"]}
    registration(parts, x, y)
    crossing_profiles(
        parts, {p["name"]: p for p in old["runs"]["C2A"]["parts"]}, a["shift"]
    )
    edge = a["cheek_end"][2]
    corner = b["cheek_end"][:2]
    gap = y - 6 - edge
    diagonal = math.dist(corner, [u - 6, v])
    need(gap >= 40 and abs(gap - 50) < 0.0001, "Parallel clearance")
    need(abs(diagonal - 18.364326) < 0.0001, "Retained corner gap")
    return {
        "C2A08": {
            "cheek": a["cheek"],
            "gap": round(gap, 6),
            "from": [575, edge],
            "to": [575, y - 6],
        },
        "C2B03": {
            "cheek": b["cheek"],
            "gap": round(diagonal, 6),
            "from": corner,
            "to": [u - 6, v],
        },
    }


def render(record, digest):
    data = deepcopy(record)
    data["clearance"] = verify(record, digest)
    ref = reviewed()
    for run, row in data["runs"].items():
        for number, end in row["ends"].items():
            for layer in LAYERS:
                prior = ref["runs"][run]["ends"][number][layer]
                end[layer].update({k: prior[k] for k in LABELS})
                if run + number == "C2A08":
                    end[layer]["note"] = (
                        "Web 08 moves up 35.12 mm and shortens by 21.47 mm. The rear joint moves along the same wall."
                    )
                if run + number == "C2B03":
                    end[layer]["note"] = (
                        "Web 03 remains in place. The 40 mm minimum applies only to parallel edges."
                    )
    template = TEMPLATE.read_bytes()
    need(template.count(b"__DATA__") == 1, "Viewer payload")
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace(
        "<", "\\u003c"
    )
    return template.replace(b"__DATA__", payload.encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("digest")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    need(
        sha256(args.model.read_bytes()).hexdigest() == args.digest, "Assembly identity"
    )
    content = render(json.loads(args.native.read_bytes()), args.digest)
    with args.output.open("xb") as output:
        output.write(content)
