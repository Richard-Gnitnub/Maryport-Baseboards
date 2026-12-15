"""Select the only applicable S1 CAM alternatives and reconcile actual seat and pilot axes."""

from math import dist

from r14.plan import require
from s1 import finishing, seat_axes

# Explicit paths keep the retained A/B alternatives on the parent trial out of this job set.
SHEETS = {
    "02D": "FlushCheeks/Maryport_S1_02D_Tabs.FCStd",
    "06D": "FlushCheeks/Maryport_S1_06D_Tabs.FCStd",
    "07D": "FlushCheeks/Maryport_S1_07D_Tabs.FCStd",
    "06B": "FlushFormers/Maryport_06B_S1_Flush.FCStd",
    "09B": "S1Finishing/Sheets/Maryport_S1_09B_Tabs.FCStd",
    "01C": "S1Finishing/Sheets/Maryport_S1_01C_Tabs.FCStd",
}
EXTRA = ["S1Finishing/Diamond/09B-03-" + stage + ".FCStd" for stage in ("Face", "Edge")]
FOLDERS = {
    "A": "FlushFormers",
    "B": "FlushFormers",
    "C": "S1Finishing",
    "D": "S1Finishing",
}
JOBS = {
    path: (mark, stage)
    for name, (mark, stage) in finishing.JOBS.items()
    for path in [FOLDERS[mark] + "/" + name]
}
ACTIVE = set(SHEETS.values()) | set(EXTRA) | set(JOBS)


def select(files):
    require(len(ACTIVE) == 16 and ACTIVE <= files.keys(), "Missing S1 job")
    for path in files:
        if path.startswith(("FlushFormers/", "FlushCheeks/")) and path.endswith(
            ".FCStd"
        ):
            require(path in ACTIVE, "Unexpected CAM alternative")
    return {key: files[key] for key in sorted(ACTIVE)}


def reconcile(joints, axes, cuts):
    """Parent S1 joint measurements, new assembly access and CAM must all agree."""
    expected = {(m, s) for m, s in JOBS.values() if s != "Face"}
    require(cuts.keys() == expected and len(axes) == 4, "Missing or extra setup")
    pairs = finishing.reconcile(joints, cuts, flush=True)
    for row in pairs:
        former, web = row["joint"].split("-")
        key = finishing.OBJECTS[web] + "_" + finishing.OBJECTS[former]
        point = [*row["xy_mm"], row["exposed_z"]]
        require(
            key in axes and dist(point, axes[key]) < 1.0e-6,
            "S1 CAD and CAM axes differ",
        )
    for former in ("A", "B"):
        rows = seat_axes.register(former, flush=True)
        for src, cut in zip(rows, cuts[former, "Seats"], strict=True):
            require(
                dist(src["local_xy"], [cut["X"], cut["Y"]]) <= 1.0e-6
                and cut["Z"] == -2.1
                and cut["R"] == 12,
                "Changed head position",
            )
    return pairs
