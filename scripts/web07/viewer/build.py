"""Validate measured joint records independently and build one local, self-contained viewer."""

import argparse
import hashlib
import json
import re
import shutil
from copy import deepcopy
from math import isclose
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORIGINAL = "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287"
CANDIDATE = "9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6"
REGISTER = HERE / "register.json"
LAYERS = ("Upper", "Lower")
# Retained centre stations from CURVED_PERIMETERS.md, Web 07 review and the crossing register.
RETAINED = {
    "C1A06": (10,),
    "C1A07": (10, 46, 56),
    "C1A08": (10, 56, 56),
    "C1B03": (29.5,),
    "C1B09": (42,),
    "C2A08": (10,),
    "C2A09": (10, 36, 56),
    "C2A10": (10,),
    "C2B03": (11, 54, 76),
    "C2B04": (30,),
    "C2B07": (19.5,),
    "C3A01": (10, 56, 56),
    "C3A05": (12,),
    "C3B02": (12,),
    "C3B06": (10, 56, 56),
}
# Independent review schedule. Distances are inward from the tip of each web.
# Ordered upper and lower, with finger centre(s) and screw centre in millimetres.
INTEGRATED = {
    "C1A06": (([10, 36], 23), ([10, 36], 23)),
    "C2A10": (([10, 36], 23), ([10, 36], 23)),
    "C2A08": (([10, 40], 25), ([10, 56], 33)),
    "C3A05": (([12, 51.2001], 31.60005), ([12, 48], 30)),
    "C3B02": (([46], 28), ([56], 33)),
    "C1B03": (([29.5, 55.5], 42.5), ([29.5, 75.5], 52.5)),
    "C1B09": (([42, 78], 60), ([42, 88], 65)),
    "C2B04": (([30, 56], 43), ([30, 76], 53)),
    "C2B07": (([19.5, 55.5], 37.5), ([19.5, 81.5], 50.5)),
}
NOTES = {
    "C1A06": "Web 02 crosses the lower lap. Riser 15 bears on the upper web.",
    "C1A07": "The shorter upper pitch leaves material beneath riser 19.",
    "C1A08": "The finger positions match on both layers.",
    "C1B03": "The upper lap crosses Web 09 just before the first finger.",
    "C1B09": "Web 03 crosses the lower lap before the first finger.",
    "C2A08": "Riser 21 bears on the upper web near the split.",
    "C2A09": "The upper pitch leaves material beneath riser 25.",
    "C2A10": "Web 02 crosses the lower lap. Riser 23 bears on the upper web.",
    "C2B03": "The shorter upper pitch keeps the shoulder clear of riser 17.",
    "C2B04": "The upper lap crosses Web 07 before the first finger.",
    "C2B07": "The lower lap crosses Web 04.",
    "C3A01": "Both layers use the same pitch and fixing position.",
    "C3A05": "The opposite cheek limits the available length.",
    "C3B02": "This web meets the former near the shared seam.",
    "C3B06": "Both layers use the same pitch and fixing position.",
}


def need(check, message):
    if not check:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected(site, layer, retained):
    row = RETAINED[site]
    fingers = [(row[0], 10 if site == "C2B07" else 12)]
    pilots = []
    if len(row) == 3:
        second = row[1 + LAYERS.index(layer)]
        fingers.append((second, 12))
        pilots = [(second + row[0]) / 2]
    elif site == "C3A05" and layer == "Upper":
        fingers.append((51.2, 10))
    if not retained and len(row) == 1:
        centres, screw = INTEGRATED[site][LAYERS.index(layer)]
        widths = [12] * len(centres)
        if site == "C2B07":
            widths[0] = 10
        if site == "C3A05" and layer == "Upper":
            widths[1] = 10
        fingers = list(zip(centres, widths, strict=True))
        pilots = [screw]
    return fingers, pilots


def check_reference(runs, retained):
    """Reject unapproved context changes and stale slices on affected parts."""
    manifest = HERE / "retained.json"
    need(
        sha(manifest)
        == "1f5f23030b86134a5a4d5c726fc853ac84b24e6de960a8843c38c2d1fe3ec799",
        "Retained profile map",
    )
    parent = json.loads(manifest.read_bytes())
    changed = set()
    required = set()
    seen = set()
    for run, row in runs.items():
        for part in row["parts"]:
            key = part["id"]
            seen.add(key)
            original = parent[key]
            differences = {
                field
                for field, digest in original.items()
                if hashlib.sha256(part[field].encode()).hexdigest() != digest
            }
            if differences:
                changed.add(key)
            if (
                part["role"] == "former"
                or key in {"08C-13", "05D-10", "04D-06"}
                or (
                    part["name"].startswith("Web")
                    and run + part["name"][3:5] in INTEGRATED
                )
            ):
                required.add(key)
                if not retained:
                    need(
                        (set(original) & set(LAYERS)) <= differences,
                        "Stale joint section " + key,
                    )
    need(set(parent) == seen and len(required) == 24, "Reference inventory")
    need(
        changed == (set() if retained else required),
        "Unplanned or stale part " + str(sorted(changed ^ required)),
    )


def validate(record, register, digest):
    need(digest in {ORIGINAL, CANDIDATE}, "Unrecognised review model")
    retained = digest == ORIGINAL
    need(
        re.fullmatch(r"[a-f0-9]{64}", digest) and record["sha"] == digest,
        "Native identity",
    )
    need(
        (record["freecad"], record["occt"], record["recomputation"])
        == ("1.1.4", "7.8.1", "PASS"),
        "Native replay",
    )
    result = deepcopy(record)
    runs = result["runs"]
    need(set(runs) == set(register) == {site[:3] for site in RETAINED}, "Run inventory")
    count = 0
    for run, item in runs.items():
        ref = register[run]
        parts = item["parts"]
        need(
            len(parts) == len(ref["parts"])
            and {p["name"]: [p["id"], p["role"]] for p in parts} == ref["parts"],
            "Part inventory " + run,
        )
        need([item["wall"], item["clip"]] == ref["wall"], "Wall " + run)
        for p in parts:
            fields = (
                ["Upper"]
                if p["name"] == "UpperFormer"
                else ["Lower"]
                if p["name"] == "LowerFormer"
                else ["Upper", "Lower", "context"]
            )
            need(set(p) == {"name", "id", "role", *fields}, "Section inventory")
            for f in fields:
                need(
                    re.fullmatch(r"[0-9 .MZ,-]*", p[f])
                    and p[f].count("M") == p[f].count("Z"),
                    "Invalid vector path",
                )
            if p["role"] == "former":
                need(p[fields[0]].count("M") >= 2, "Missing former or openings")
        need(
            set(item["ends"])
            == set(ref["ends"])
            == {site[3:] for site in RETAINED if site.startswith(run)},
            "Joint inventory " + run,
        )
        for number, end in item["ends"].items():
            site = run + number
            identity, tip, axis = ref["ends"][number]
            if not retained and site == "C3B02":
                tip = [2285, 684.960978]
            need(
                end["id"] == identity and end["axis"] == axis and end["tip"] == tip,
                "Tip " + site,
            )
            for layer in LAYERS:
                info = end[layer]
                fingers, pilots = expected(site, layer, retained)
                need(1.95 <= info["inset"] <= 2.05, "Inset " + site)
                need(
                    len(fingers) == len(info["fingers"])
                    and all(
                        isclose(x, u, abs_tol=0.000099)
                        and isclose(y, v, abs_tol=0.000099)
                        for (x, y), (u, v) in zip(fingers, info["fingers"])
                    ),
                    "Finger " + site + layer,
                )
                need(
                    len(pilots) == len(info["pilots"])
                    and all(
                        isclose(a, b, abs_tol=0.000099)
                        for a, b in zip(pilots, info["pilots"])
                    ),
                    "Pilot " + site + layer,
                )
                kind, title = (
                    ("Paired", "Paired fingers and screw")
                    if pilots
                    else ("Single", "Single finger")
                )
                if pilots and len(fingers) == 1:
                    kind, title = "Rear only", "Rear finger and screw"
                note = NOTES[site]
                if not retained and site == "C3B02":
                    note = "The whole web moves 35 mm to the right. Only the rear finger remains."
                if not retained and site == "C2B07":
                    note = "The first finger is 10 mm wide. The second is 12 mm wide."
                if not retained and site == "C3A05" and layer == "Upper":
                    note = (
                        "The 10 mm rear finger also forms the joint beside the cheek."
                    )
                info.update(kind=kind, title=title, note=note)
                count += 1
    need(count == 30, "Layer inventory")
    check_reference(runs, retained)
    return result


def brief(record):
    return [
        (n + i, e["id"], e["Upper"]["fingers"], e["Lower"]["fingers"])
        for n, r in record["runs"].items()
        for i, e in r["ends"].items()
    ]


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("native", type=Path)
    args.add_argument("source", type=Path)
    args.add_argument("digest")
    args.add_argument("out", type=Path)
    opts = args.parse_args()
    need(sha(opts.source) == opts.digest, "Selected model mismatch")
    need(
        sha(REGISTER)
        == "dc90892342992bed65509b208f0a59982c5e68561db9db8be4a84b87476aa296",
        "Viewer reference map",
    )
    data = validate(
        json.loads(opts.native.read_bytes()),
        json.loads(REGISTER.read_bytes()),
        opts.digest,
    )
    page = (HERE / "review.html").read_text()
    need(page.count("__DATA__") == 1, "Template")
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace(
        "<", "\\u003c"
    )
    out = opts.out
    out.mkdir()
    shutil.copyfile(opts.source, out / "Curves_Assembly.FCStd")
    need(sha(out / "Curves_Assembly.FCStd") == opts.digest, "Copied model")
    (out / "Curves.html").write_text(page.replace("__DATA__", payload))
    print("PASS", len(brief(data)), "ends on both layers", sha(out / "Curves.html"))


if __name__ == "__main__":
    main()
