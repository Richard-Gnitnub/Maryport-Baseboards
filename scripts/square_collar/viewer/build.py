"""MP-GEO-003. Validate the square collar sections and build the offline viewer."""

import argparse
import json
import math
import re
import sys
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from parallel_web.viewer import build as prior

TEMPLATE = HERE / "review.html"
PARENT = "d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17"
SITES = {"C1A": ("C1-02", "09D-02", "06D-09"), "C2A": ("C2-04", "02D-02", "06D-10")}
PLANES = ("Sleeve", "Bolts", "Flange", "Opening")
need = prior.need


def reviewed():
    raw = prior.locked(
        ROOT / "sources/ParallelWeb/Curves.html",
        "bbcc10b30adf2ab26b5fd10d4185442048c6df22bb459db94e9db9040a682146",
    )
    template = prior.locked(
        prior.TEMPLATE,
        "fc7fe44ae685c0e9c6f7bf52a3e23ce94cc07bcdb77057f2ae2b786256cce50e",
    )
    data = prior.embedded(raw, template)
    need(data["sha"] == PARENT, "Retained identity")
    return data


def native_record(page):
    result = prior.embedded(page, TEMPLATE.read_bytes())
    del result["clearance"]
    return prior.strip_labels(result)


def paths(value):
    need(re.fullmatch(r"(?:M[0-9 .,-]+Z)+", value), "Missing or invalid section")
    rings = list(prior.loops(value))
    need(all(len(loop) >= 3 for loop in rings), "Empty contour")
    return rings


def square(ring, x, y, side):
    corners = [
        (x + i * side / 2, y + j * side / 2)
        for i, j in ((1, 1), (1, -1), (-1, -1), (-1, 1))
    ]
    return (
        len(ring) == 4
        and all(any(prior.aligned(p, q) for p in ring) for q in corners)
        and all(
            abs(math.dist(a, b) - side) < 0.0011
            for a, b in zip(ring, ring[1:] + ring[:1], strict=True)
        )
    )


def circle(ring, x, y, radius):
    return (
        len(ring) >= 12
        and all(abs(math.dist(p, (x, y)) - radius) < 0.00072 for p in ring)
        and all(
            math.dist(a, b) < radius * 0.6
            for a, b in zip(ring, ring[1:] + ring[:1], strict=True)
        )
    )


def collar(module, row, probe):
    number, _, _ = SITES[module]
    data = row["collar"]
    need(
        set(data) == {"id", "leg", "sleeve"} and data["id"] == number, "Collar identity"
    )
    x, y = probe["leg_centre"]
    sign = 1 if module == "C1A" else -1
    for role, name in (("leg", "Leg"), ("sleeve", "Collar")):
        part = data[role]
        need(
            set(part) == {"name", "box", *PLANES}
            and part["name"] == "Module_" + module + name + number[-2:],
            "Collar inventory",
        )
        box = (
            probe["leg"]
            if role == "leg"
            else [*probe["flange"][:2], 1362, *probe["flange"][3:]]
        )
        need(prior.aligned(part["box"], box), "Collar envelope")
    for plane in PLANES:
        leg = paths(data["leg"][plane])
        need(len(leg) == 2 and any(circle(r, x, y, 3.6) for r in leg), "Leg bore")
        # All four T-slots have 8 mm necks, 14 mm pockets and 10 mm depth.
        side = [
            (-20, -20),
            (-4, -20),
            (-4, -16),
            (-7, -16),
            (-7, -10),
            (7, -10),
            (7, -16),
            (4, -16),
            (4, -20),
        ]
        target = []
        for _ in range(4):
            target.extend((x + u, y + v) for u, v in side)
            side = [(-v, u) for u, v in side]
        need(
            any(
                len(r) == 36
                and all(any(prior.aligned(q, p) for q in r) for p in target)
                for r in leg
            ),
            "4040 section",
        )
    shell = data["sleeve"]
    need(shell["Opening"] == "", "Sleeve through B")
    for key, width, count in (("Sleeve", 48.4, 2), ("Flange", 66, 6)):
        rings = paths(shell[key])
        need(
            len(rings) == count
            and all(any(square(r, x, y, w) for r in rings) for w in (40.4, width)),
            key + " outline",
        )
    # The accessible faces are local -X and +depth. At bolt height both
    # openings split the four-wall profile into two disconnected pieces.
    bolts = paths(shell["Bolts"])
    corners = [
        (x + u, y + sign * v)
        for d in (20.2, 24.2)
        for a in (-3.1, 3.1)
        for u, v in ((-d, a), (a, d))
    ]
    need(
        len(bolts) == 2
        and all(any(prior.aligned(p, q) for r in bolts for p in r) for q in corners),
        "Leg bolt paths",
    )
    parts = {p["name"]: p for p in row["parts"]}
    lower = paths(parts["LowerFormer"]["Lower"])
    need(sum(square(r, x, y, 41.2) for r in lower) == 1, "Lower opening")
    upper = paths(parts["UpperFormer"]["Upper"])
    flange = paths(shell["Flange"])
    for u in (x - 28, x + 28):
        for v in (y - 28, y + 28):
            for contours, radius, what in (
                (flange, 1.6, "Flange hole"),
                (upper, 1, "Former pilot"),
            ):
                need(sum(circle(r, u, v, radius) for r in contours) == 1, what)


def verify(record, digest):
    old = reviewed()
    del old["clearance"]
    prior.strip_labels(old)
    probes = json.loads(
        prior.locked(
            ROOT / "docs/square-collar/probes.json",
            "a6cd23c3576b48d361805d54865162d68f4ddfb861ff63488836dd30ee953e30",
        )
    )
    need(
        set(record) == set(old)
        and digest != PARENT
        and re.fullmatch("[0-9a-f]{64}", digest)
        and record["sha"] == digest,
        "Assembly identity",
    )
    need(
        all(record[k] == old[k] for k in ("freecad", "occt", "recomputation")),
        "Native replay",
    )
    need(record["runs"].keys() == old["runs"].keys(), "Run inventory")
    for module, row in record["runs"].items():
        ref = old["runs"][module]
        need(row["ends"] == ref["ends"], "Retained web joint " + module)
        if module not in SITES:
            need(row == ref, "Unchanged run " + module)
            continue
        _, retired, cheek = SITES[module]
        need(
            set(row) == {"ends", "parts", "collar"}, "Missing collar or retired support"
        )
        prior_parts = [p for p in ref["parts"] if p["id"] != retired]
        need(len(row["parts"]) == len(prior_parts), "Part inventory")
        for part, base in zip(row["parts"], prior_parts, strict=True):
            need(
                set(part) == set(base)
                and all(part[k] == base[k] for k in ("name", "id", "role")),
                "Part identity",
            )
            if part["id"] != cheek and part["role"] != "former":
                need(part == base, "Retained section " + part["id"])
            else:
                for field in {"context", "Upper", "Lower"} & set(part):
                    if base[field] or part[field]:
                        paths(part[field])
        collar(module, row, probes[module])


def render(record, digest):
    verify(record, digest)
    data = deepcopy(record)
    old = reviewed()
    data["clearance"] = old["clearance"]
    for module, row in data["runs"].items():
        for key, end in row["ends"].items():
            for layer in prior.LAYERS:
                ref = old["runs"][module]["ends"][key][layer]
                end[layer].update({k: ref[k] for k in prior.LABELS})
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
    need(sha256(args.model.read_bytes()).hexdigest() == args.digest, "Model identity")
    page = render(json.loads(args.native.read_bytes()), args.digest)
    with args.output.open("xb") as stream:
        stream.write(page)
