"""Select one profile per sheet and trace both ends of each new fixing."""

import json
from math import dist
from pathlib import Path

from curves import accept, ends
from curves.plan import pairs
from flush import handoff as s1
from r14.plan import ROOT, digest, require

FORMERS = ("01A", "01B", "02A", "02B", "03A", "04A", "05A", "06A", "08A", "09A")
WALLS = ("01D", "02D", "06D", "07D", "09C", "09D")
REPLACE = {
    **{k: f"Curves/Formers/Maryport_Curves_{k}.FCStd" for k in FORMERS},
    **{k: f"Curves/Walls/Maryport_Curves_{k}_Tabs.FCStd" for k in WALLS},
}
BLANKS = set(
    "01A 01B 01C 01D 02A 02B 02C 02D 03A 03B 03C 03D 04A 04B 04D 05A 05B 05D 06A 06B 06D 07A 07B 07D 08A 08B 08C 08D 09A 09B 09C 09D".split()
)


def read(path):
    require(path.is_file() and not path.is_symlink(), "Missing evidence " + str(path))
    return json.loads(path.read_bytes())


def select(inherited, new):
    """Supersede S1 cheek sheets only. Retain the S1 web blank substitutions."""
    require(
        set(inherited) == BLANKS and len(set(inherited.values())) == 32,
        "Original sheet register",
    )
    require(set(REPLACE.values()) <= new, "Missing corner replacement")
    merged = {**inherited, **s1.SHEETS, **REPLACE}
    require(
        len(set(merged.values())) == 32
        and not set(merged.values()).intersection(
            s1.SHEETS[k] for k in ("06D", "07D", "02D")
        ),
        "Retired S1 sheet",
    )
    return merged


def record(results, reports):
    prior = read(results / "Flush.json")
    require(
        set(prior["active_jobs"]) == s1.ACTIVE and prior["sheets"] == s1.SHEETS,
        "Previous S1 selection",
    )
    source = {}
    for version in ("R13", "R14", "R15"):
        source.update(
            {
                version + "/" + k: v
                for k, v in read(results / version / "verified.json")["reports"].items()
            }
        )
    for name, sub in (("profiles/profile", "profiles/"), ("webs", "webs/")):
        path = "R13/" + name + ".json"
        require(source[path] == digest(results / path), "Old register changed")
        for item in read(results / path)["jobs"]:
            source["R13/" + sub + item["path"]] = item["sha256"]
    source.update(prior["active_jobs"])
    sequence = read(results / "R14/cam/cam.json")["sequence"]
    old = {
        r["blank"]: ("R14/cam/" if "_R14_" in r["sheet"] else "R13/profiles/")
        + r["sheet"]
        for r in sequence
    }
    for area in ("Formers", "Walls"):
        actions = reports[area]["sequence"]
        require(
            {row["blank"] for row in actions}
            == set(FORMERS if area == "Formers" else WALLS),
            "Missing sheet handoff " + area,
        )
        for action in actions:
            k = action["blank"]
            (parent,) = [row for row in sequence if row["blank"] == k]
            require(
                action["sheet"] == Path(REPLACE[k]).name
                and action["stages"] == parent["stages"]
                and action["park"] == parent["park"]
                and action["supersedes"] == s1.SHEETS.get(k, parent["sheet"]),
                "Changed handoff " + k,
            )
    require(
        len(sequence) == 32
        and all(digest(results / f) == source[f] for f in old.values()),
        "Original sheet identity",
    )
    new = {
        "Curves/" + area + "/" + file
        for area, row in reports.items()
        for file in row["jobs"]
    }
    sheets = select(old, new)
    # Keep R15 except the S1 diamond pair which was re-registered in PR #11.
    others = {
        f
        for f in source
        if f.startswith(("R15/plate/", "R15/web/"))
        and f.endswith(".FCStd")
        and not f.startswith("R15/web/09B-03-")
    }
    require(len(others) == 11 and "R15/web/03D-07-Edge.FCStd" in others, "R15 handoff")
    others.update(s1.ACTIVE - set(s1.SHEETS.values()))
    active = new | others | set(sheets.values())
    register = {}
    for r in sequence:
        key = r["blank"]
        entry = dict(
            sheet=sheets[key],
            stages=r["stages"],
            park=r["park"],
            collar=r["collar_job"],
        )
        if "relief_T1" in r["stages"]:
            entry["relief"] = f"R13/webs/Maryport_R13_{key}_Web_Reliefs.FCStd"
            active.add(entry["relief"])
        if entry["collar"]:
            path = (
                f"sources/R12/collar-pilot-jobs/Maryport_R12_{key}_Collar_Pilots.FCStd"
            )
            require(entry["collar"] == path, "Collar handoff")
            source[path] = digest(ROOT / path)
            active.add(path)
        register[key] = entry
    require(len(active) == 145 and len(new) == 83, "Selected CAM inventory")
    hashes = {}
    for f in sorted(active):
        path = (ROOT if f.startswith("sources/") else results) / f
        require(path.is_file() and not path.is_symlink(), "Missing active job " + f)
        hashes[f] = digest(path)
        require(f in new or hashes[f] == source[f], "Retained setup changed " + f)
    return register, hashes


def reconcile(site, layer, geometry, head, pilot):
    """Back-project the archived web pilot and the matching T4 station to assembly XY."""
    dx, dy = accept.INWARD[site]
    start = geometry["front_mm"]
    x, y = geometry["seat_mm"][:2]
    d = pilot["X"] - (11 if site == "C2B03" else 10)
    xy = (start[0] + d * dx, start[1] + d * dy)
    require(
        pilot["Y"] == 0
        and pilot["Z"] == -26
        and abs(d - accept.pitch(site, layer) / 2) < 1.0e-5
        and all(
            dist(xy, other) < 0.0001
            for other in (head, (x, y), geometry["pilot_xy_mm"])
        ),
        "Unmatched seat and pilot " + site + layer,
    )
    return list(xy)


def joints(folder, assembly):
    from curves.former_slots import PARTS

    result = {}
    for layer in ("Lower", "Upper"):
        for site, row in pairs(layer == "Upper").items():
            member = row["part"]
            name = site + layer
            part = PARTS[site[:3]][int(layer == "Upper")]
            seats = read(folder / "Formers" / (part[:3] + ".json"))["seats"][part]
            geo = assembly["axes"][name]
            _, cut = ends.archived(
                folder / "Ends" / f"{member}-{layer}.FCStd", member, layer
            )
            result[name] = {
                "part": member,
                "former": part,
                **{
                    mode: reconcile(
                        site, layer, geo, seats[mode]["cycles"][site]["assembly"], cut
                    )
                    for mode in ("saved", "recomputed")
                },
            }
    require(
        set(result) == set(assembly["axes"]) and len(result) == 12,
        "Corner screw inventory",
    )
    return result
