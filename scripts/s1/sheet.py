"""Shared 06B sheet identities and motion comparison at the R13 precision."""

from r13.profile_checks import arc_motion_bound
from r14.plan import require
from s1 import slot_motion, sockets

SHEET = "Sheet_06/Maryport_R12_06B_Tabs.FCStd"
FILES = {False: "Maryport_06B_Original_4.FCStd", True: "Maryport_06B_S1_8.FCStd"}


def operation(key):
    return "Socket_" + key.replace(" ", "_").replace("-", "_")


def order(trial):
    return [sockets.PLAN[3], *(operation(k) for k in slot_motion.centres(trial)), *sockets.PLAN[4:]]


def additions():
    sites = slot_motion.centres()
    return [
        [(a + b) / 2 for a, b in zip(sites[k], sites[k.replace("outer", "inner")], strict=True)]
        for k in sites
        if k.endswith("outer")
    ]


def holes(trial):
    return [[v["x_mm"], v["y_mm"]] for v in sockets.register()[1]] + (additions() if trial else [])


def unchanged(old, new, trial):
    keys = [k for k in sockets.PLAN if not trial or k not in sockets.PLAN[3:6]]
    compare({k: old[k] for k in keys}, {k: new[k] for k in keys})


def compare(old, new):
    require(list(old) == list(new), "06B operation order changed")
    for k, value in old.items():
        if new[k] == value:
            continue
        saved, solved = value.splitlines(), new[k].splitlines()
        for i, (a, b) in enumerate(zip(saved, solved, strict=True)):
            if a == b:
                continue
            aa, bb = a.split(), b.split()
            require(
                aa and bb and aa[0] == bb[0] and aa[0] in ("G0", "G1", "G2", "G3"),
                f"06B motion changed {k} line {i}",
            )
            if len(aa) == len(bb) and all(
                x[0] == y[0] and abs(float(x[1:]) - float(y[1:])) <= 0.00001
                for x, y in zip(aa[1:], bb[1:])
            ):
                continue
            require(
                i > 0
                and aa[0] in ("G2", "G3")
                and len(aa) == len(bb)
                and arc_motion_bound(saved[i - 1], solved[i - 1], a, b) <= 0.00001,
                f"06B motion changed {k} line {i}: {a} vs {b}",
            )


def check_sequence(paths, trial):
    """Match each operation to the correct face before any cut releases stock."""
    from s1.sweep import probes, references, tracks

    require(list(paths) == [*sockets.PLAN[:3], *order(trial)], "06B setup or socket sequence")
    for key, (xy, transform, _) in references(trial).items():
        for chains in tracks(paths[operation(key)]).values():
            probes(chains, xy, transform)
