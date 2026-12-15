"""Corner former T4 registers. G54 at the original sheet corner or its X-axis flip."""

import math
from functools import lru_cache
from zipfile import ZipFile

from curves import former_slots as slots
from r14.plan import require
from s1 import finishing, sockets
from verify_collar_cam import path_commands, value, verify_placement
from verify_profile_controls import operations

# Volume of the 90° frustum from Ø3.5 to Ø6.2, excluding the existing clearance.
REMOVED = math.pi * 1.35 / 3 * (3.1**2 + 3.1 * 1.75 - 2 * 1.75**2)
SETTINGS = {
    "StartDepth": 0,
    "FinalDepth": -2.1,
    "SafeHeight": 12,
    "ClearanceHeight": 12,
    "RetractHeight": 12,
}


def lower(part):
    return "Lower" in slots.frames()[part]["cad_object"]


def filename(part):
    return "Curves_" + part + "_Seats.FCStd"


@lru_cache(maxsize=1)
def schedule():
    rows = sockets.register()[3]["fixing_cuts"]
    data = {k: {} for k in slots.PRIOR}
    for row in rows:
        part = row["part_id"]
        if row["purpose"] != "head_seat" or part not in data:
            continue
        joint = row["joint_id"]
        xyz = row["source_entry_xyz_mm"]
        require(
            joint not in data[part]
            and xyz[2] == (1350 if lower(part) else 1450)
            and row["diameter_mm"] == 6.2
            and row["depth_mm"] == 1.35
            and row["source_inward_axis"] == [0, 0, 1 if lower(part) else -1]
            and math.dist(slots.project(part, xyz), row["blank_entry_xyz_mm"][:2]) < 1e-6,
            "Changed original corner seat " + joint,
        )
        data[part][joint] = tuple(xyz[:2])
    require(sum(map(len, data.values())) == 130, "Original former seat count")
    return data


def axes(part):
    raw = {**schedule()[part], **{k: v["seat"] for k, v in slots.pairs(part).items()}}
    height = slots.frames()[part]["blank_size_mm"][1]
    output = {}
    for name, xy in raw.items():
        x, y = slots.project(part, xy)
        output[name] = {
            "assembly": xy,
            "sheet": (x, y),
            "local": (x, height - y if lower(part) else y),
        }
    return output


def check(part, commands, stop):
    """Cutter tip reaches Z−2.1. Verify every rapid, G81, G80 and manual stop."""
    points = axes(part)
    clear = ("G0", {"Z": 12, "F": 0})
    require(stop == finishing.PARK, "T4 missing manual stop or park")
    require(
        len(commands) == 6 + 2 * len(points)
        and commands[:3] == [clear, ("G90", {}), ("G98", {})]
        and commands[-3:] == [("G80", {}), clear, ("G0", {"Z": 12})],
        "Missing T4 cycle",
    )
    remaining = set(points)
    cycles = {}
    bound = 0.0
    for i in range(len(points)):
        rapid, (name, cut) = commands[3 + 2 * i : 5 + 2 * i]
        require(
            name == "G81"
            and set(cut) == set("XYZRF")
            and cut["F"] == 0
            and cut["R"] == 12
            and cut["Z"] == -2.1
            and rapid == ("G0", {"X": cut["X"], "Y": cut["Y"], "F": 0}),
            "Wrong T4 cycle",
        )
        delta, key = min(
            (math.dist((cut["X"], cut["Y"]), points[k]["local"]), k) for k in remaining
        )
        require(delta <= 1.0e-6, "Misplaced T4 seat")
        remaining.remove(key)
        cycles[key] = {"cycle": i + 1, "cut": cut, **points[key]}
        # Integral of the symmetric displacement bound on each translated disc.
        bound += 2 * delta * (3.1**2 - (1.75 - delta) ** 2)
    require(not remaining and bound < 1e-4, "Incomplete T4 sweep")
    return {"cycles": cycles, "displacement_mm3": bound, "removed_mm3": len(points) * REMOVED}


def archived(path, part):
    with ZipFile(path) as z:
        objects, _ = operations(z)

        def links(obj, key):
            return [p.get("value") for p in obj.find("Properties/Property[@name='" + key + "']/*")]

        job = objects["Job"]
        require(
            links(objects[value(job, "Operations")], "Group") == ["Cut", "Stop"]
            and links(job, "Fixtures") == ["G54"]
            and value(job, "Stock") == "InputStock"
            and not value(job, "PostProcessorOutputFile"),
            "T4 archived order",
        )
        for name in ("Cut", "Stop"):
            op = objects[name]
            verify_placement(op)
            require(
                value(op, "Active") == "true" and value(op, "ToolController") == "S1Tool",
                "Inactive T4 operation",
            )
        commands = list(path_commands(z, objects["Cut"]))
        for name, words in commands[:-1]:
            if name in ("G0", "G81"):
                words["F"] = 0
        check(part, commands, list(path_commands(z, objects["Stop"])))
        return finishing.signature(commands)
