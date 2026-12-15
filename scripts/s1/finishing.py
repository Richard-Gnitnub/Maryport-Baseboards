"""S1-only fixture register. Coordinates and cutting depths in millimetres."""

import json
import math
from hashlib import sha256
from xml.etree import ElementTree
from zipfile import ZipFile

from r14.plan import require
from r15 import plate
from s1 import seat_axes
from verify_collar_cam import path_commands, prop, value, verify_placement

PARTS = {**seat_axes.PARTS, "C": "09B-03", "D": "01C-02"}
OBJECTS = {
    "A": "Frame_S1UpperFormer",
    "B": "Frame_S1LowerFormer",
    "C": "Frame_S1Web02",
    "D": "Frame_S1Web03",
}
# Registration from the original centre of each outer finger and the stock grid.
STATIONS = {"C": (471.59659550805765, 1558 + 1 / 3), "D": (471.5965283922572, 1781 + 2 / 3)}
STAGES = {"Seats": 4, "Face": 1, "Upper": 2, "Lower": 2}
TOOLS = {1: plate.TOOLS[1], 2: ("drill", {"Diameter": 2, "TipAngle": 118}), 4: plate.TOOLS[4]}
PARK = [("G0", {"Z": 18}), ("G0", {"X": 0, "Y": -25}), ("M5", {}), ("M0", {})]
CONTROLS = ["missing cut", "shifted cut", "missing pause", "shifted park", "shifted clone"]
JOBS = {
    f"S1_{m}_{part}_{stage}.FCStd": (m, stage)
    for m, part in PARTS.items()
    for stage in (("Seats",) if m in "AB" else ("Face", "Upper", "Lower"))
}


def pilot(mark, stage):
    require(mark in STATIONS and stage in ("Upper", "Lower"), "Unknown pilot setup")
    x, y = STATIONS[mark]
    upper = stage == "Upper"
    return {
        "joint": ("A-" if upper else "B-") + mark,
        "local_xy": [x - 20, 0],
        "entry_xyz": [x - 20, y, 1438 if upper else 1362],
        "tip_xyz": [x - 20, y, 1424 if upper else 1376],
    }


def pilot_volume():
    return math.pi * (14 - 2 / 3 / math.tan(math.radians(59)))


def cycles(mark, stage, commands, flush=False):
    if stage == "Seats":
        return seat_axes.validate(mark, commands, flush)
    x, y = pilot(mark, stage)["local_xy"]
    clear = ("G0", {"Z": 12, "F": 0})
    require(
        len(commands) == 8
        and commands[:3] == [clear, ("G90", {}), ("G98", {})]
        and commands[-3:] == [("G80", {}), clear, ("G0", {"Z": 12})],
        "Incomplete pilot cycle",
    )
    (rapid, move), (name, cut) = commands[3:5]
    require(
        rapid == "G0"
        and name == "G81"
        and set(cut) == {"X", "Y", "R", "Z", "F"}
        and cut["F"] == 0
        and cut["R"] == 12
        and cut["Z"] == -26,
        "Pilot depth or retraction",
    )
    require(
        math.dist((x, y), (cut["X"], cut["Y"])) <= 1e-6
        and move == {"X": cut["X"], "Y": cut["Y"], "F": 0},
        "Pilot registration",
    )
    return [cut]


def check_path(mark, stage, commands, stop, flush=False):
    require(stop == PARK, "Changed stop or park")
    if stage == "Face":
        from s1 import end_face

        return end_face.validate(mark, commands)
    return cycles(mark, stage, commands, flush)


def signature(commands):
    # FreeCAD 1.0 serialises Path words to six decimal places.
    rows = [
        [code, {k: round(float(v), 6) or 0.0 for k, v in p.items() if k != "F"}]
        for code, p in commands
    ]
    return sha256(json.dumps(rows, sort_keys=True, allow_nan=False).encode()).hexdigest()


def archived(path, mark, stage, flush=False):
    """Read raw active paths, registration, links and tooling before a native solve."""
    with ZipFile(path) as z:
        require(
            len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None,
            "Damaged S1 archive",
        )
        root = ElementTree.fromstring(z.read("Document.xml"))
        objects = {o.get("name"): o for o in root.findall("./ObjectData/Object")}
        job = objects["JobS1"]

        def links(obj, field):
            return [e.get("value") for e in prop(obj, field)]

        require(
            value(job, "Stock") == "InputStock"
            and links(job, "Fixtures") == ["G54"]
            and not value(job, "PostProcessorOutputFile")
            and links(objects[value(job, "Model")], "Group") == ["Clone"]
            and links(objects["Clone"], "Objects") == ["Target"]
            and links(objects[value(job, "Operations")], "Group") == ["Cut", "Stop"]
            and links(objects[value(job, "Tools")], "Group") == ["S1Tool"],
            "S1 archived setup",
        )
        for name in ("Cut", "Stop"):
            item = objects[name]
            verify_placement(item)
            require(
                value(item, "Active") == "true" and value(item, "ToolController") == "S1Tool",
                "Inactive S1 cut",
            )
        number = STAGES[stage]
        template, params = TOOLS[number]
        tc = objects["S1Tool"]
        bit = objects[value(tc, "Tool")]
        require(
            int(value(tc, "ToolNumber")) == number
            and list(path_commands(z, tc)) == [("M6", {"T": number})]
            and value(bit, "BitShape") == template + ".fcstd"
            and all(float(value(bit, k)) == v for k, v in params.items()),
            "Archived S1 tool",
        )
        commands = list(path_commands(z, objects["Cut"]))
        if stage != "Face":
            # The shared parser rejects feeds other than zero and removes the F word.
            for name, p in commands[:-1]:
                if name in ("G0", "G81"):
                    p["F"] = 0
        check_path(mark, stage, commands, list(path_commands(z, objects["Stop"])), flush)
        return signature(commands)


def reconcile(joints, jobs, flush=False):
    """Check the saved cycles in assembly space against four independent CAD rows."""
    expected = {(row["former"], row["part"]): row for row in joints}
    require(len(joints) == len(expected) == 4, "Missing joint evidence")
    pairs = []
    for former in ("A", "B"):
        seats = jobs[(former, "Seats")]
        rows = seat_axes.register(former, flush)
        require(len(seats) == len(rows), "Missing head seat")
        for mark in ("C", "D"):
            stage = "Upper" if former == "A" else "Lower"
            joint = former + "-" + mark
            cad = expected[(OBJECTS[former], PARTS[mark])]
            axis = [cad["fixing_x_mm"], cad["web_centre_y_mm"]]
            (i,) = [i for i, row in enumerate(rows) if row["joint"] == joint]
            seat = seats[i]
            (tip,) = jobs[(mark, stage)]
            top = former == "A"
            centre = [500 - seat["Y"] if top else seat["Y"], 1335 + seat["X"]]
            s = 1 if top else -1
            edge = [tip["X"], STATIONS[mark][1] + s * tip["Y"]]
            z = 1450 if top else 1350
            error = math.dist(centre, edge)
            require(
                max(error, math.dist(axis, edge), math.dist(axis, centre)) < 2e-6
                and cad["entry_z_mm"] == z
                and seat["Z"] == -2.1
                and tip["Z"] == -26
                and [*axis, z + s * tip["Z"]] == pilot(mark, stage)["tip_xyz"],
                "Mismatched seat and pilot",
            )
            pairs.append(
                {
                    "joint": joint,
                    "seat_cycle": i + 1,
                    "xy_mm": axis,
                    "offset_mm": error,
                    "exposed_z": z,
                    "entry_z": z - 12 * s,
                    "tip_z": z + s * tip["Z"],
                }
            )
    return pairs
