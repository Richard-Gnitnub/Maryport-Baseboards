"""Transfer only retained R12 wall and support cuts into independent G54 setups."""

from math import dist, hypot
from xml.etree import ElementTree
from zipfile import ZipFile

from curves.wall_data import SUPPORTS, WALLS, read
from r14 import cam
from r14.plan import digest, require
from s1.finishing import PARK
from s1.finishing import TOOLS as BITS
from verify_collar_cam import path_commands, prop, value, verify_placement

TOOLS = {"Wing": 2, "Upper": 2, "Lower": 2, "Through": 3, "Seats": 4}
RETIRED = {"C1-corner-02", "C2-corner-03"}


def schedule():
    src = cam.SOURCE / "Approved_Features/FixingScheduleCoverage.json"
    require(
        digest(src)
        == "a91855d28af312ca159d4e13b2eb7fbe18c7a829997a479effe976134becb665",
        "Wrong fixing register",
    )
    groups = {}
    removed = []
    for r in read(src)["fixing_cuts"]:
        part = r["part_id"]
        if part not in WALLS:
            continue
        joint = r["joint_id"]
        if joint in RETIRED:
            removed.append((joint, r["purpose"]))
            continue
        stage = {"head_seat": "Seats", "clearance": "Through"}.get(r["purpose"])
        if stage is None:
            require(r["purpose"] == "pilot", "Unknown corner feature")
            stage = "Wing" if joint.startswith("Collar ") else joint.split("-")[-1]
        require(stage in TOOLS, "Unknown drilling setup")
        groups.setdefault((part, stage), []).append(r)
    require(
        sorted(removed)
        == sorted((k, p) for k in RETIRED for p in ("clearance", "head_seat")),
        "Unexpected retired joints",
    )
    require(
        len(groups) == 26 and sum(map(len, groups.values())) == 44,
        "Incomplete wall drilling",
    )
    for p in WALLS:
        for stage in TOOLS:
            if p in SUPPORTS and stage in ("Through", "Seats"):
                continue
            n = 3 if stage == "Wing" else 1
            if p == "01D-05" and stage != "Wing":
                n = 3 if stage in ("Through", "Seats") else 2
            require(len(groups[p, stage]) == n, "Wrong wall bore count")
    return groups


def frame(part, stage, rows):
    """Local XY zero is the first drilling axis. Z zero is above all incoming stock."""
    first = rows[0]
    inward = first["source_inward_axis"]
    w = [-a / hypot(*inward) for a in inward]
    if abs(w[2]) == 1:
        u, v = [1, 0, 0], [0, w[2], 0]
    else:
        u, v = [-w[1], w[0], 0], [0, 0, 1]
    # Edge pilots in a shoulder start 12 mm below the exposed face.
    # Allow for the small slope on the wing face and for the angled support.
    lift = {
        "Wing": 3 if part in SUPPORTS else 1,
        "Upper": 0 if part in SUPPORTS else 12,
        "Lower": 0 if part in SUPPORTS else 12,
        "Through": 0,
        "Seats": 0,
    }[stage]
    xyz = [a + lift * b for a, b in zip(first["source_entry_xyz_mm"], w, strict=True)]
    depth = {"Through": 13.06, "Seats": 2.1}.get(stage, first["depth_mm"])
    points = []
    for r in rows:
        require(
            r["source_inward_axis"] == inward
            and r["depth_mm"] == first["depth_mm"]
            and r["diameter_mm"] == {2: 2, 3: 3.5, 4: 6.2}[TOOLS[stage]],
            "Mixed wall axes",
        )
        d = [a - b for a, b in zip(r["source_entry_xyz_mm"], xyz, strict=True)]
        x, y, z = [
            sum(a * b for a, b in zip(d, axis, strict=True)) for axis in (u, v, w)
        ]
        require(abs(z + lift) < 1e-6, "Mixed wall heights")
        points.append([x, y])
    return {
        "origin": xyz,
        "axes": [u, v, w],
        "xy": points,
        "start": -lift,
        "tip": -lift - depth,
        "tool": TOOLS[stage],
        "ids": [r["joint_id"] for r in rows],
    }


def check(setup, commands, stop):
    require(stop == PARK, "Wall park or manual stop")
    clear = ("G0", {"Z": 12, "F": 0})
    require(
        commands[:3] == [clear, ("G90", {}), ("G98", {})]
        and commands[-3:] == [("G80", {}), clear, ("G0", {"Z": 12})]
        and len(commands) == 6 + 2 * len(setup["xy"]),
        "Missing wall cycle",
    )
    for i, xy in enumerate(setup["xy"]):
        approach, (kind, cut) = commands[3 + i * 2 : 5 + i * 2]
        require(
            kind == "G81"
            and set(cut) == {"X", "Y", "Z", "R", "F"}
            and cut["R"] == 12
            and cut["F"] == 0
            and abs(cut["Z"] - setup["tip"]) < 1e-6
            and dist(xy, [cut["X"], cut["Y"]]) <= 1e-6
            and approach == ("G0", {"X": cut["X"], "Y": cut["Y"], "F": 0}),
            "Wrong wall drilling",
        )


def archive(path, number):
    """Check active operations, stock and tool links in the archived FreeCAD job."""
    with ZipFile(path) as z:
        require(
            len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None,
            "Damaged wall archive",
        )
        root = ElementTree.fromstring(z.read("Document.xml"))
        objects = {o.get("name"): o for o in root.findall("./ObjectData/Object")}
        job = objects["JobS1"]

        def links(obj, key):
            return [e.get("value") for e in prop(obj, key)]

        require(
            value(job, "Stock") == "InputStock"
            and links(job, "Fixtures") == ["G54"]
            and not value(job, "PostProcessorOutputFile")
            and links(objects[value(job, "Model")], "Group") == ["Clone"]
            and links(objects["Clone"], "Objects") == ["Target"]
            and links(objects[value(job, "Operations")], "Group") == ["Cut", "Stop"]
            and links(objects[value(job, "Tools")], "Group") == ["S1Tool"],
            "Wall archive model or setup",
        )
        for name in ("Cut", "Stop"):
            item = objects[name]
            verify_placement(item)
            require(
                value(item, "Active") == "true"
                and value(item, "ToolController") == "S1Tool",
                "Inactive wall operation",
            )
        template, params = (
            ("drill", {"Diameter": 3.5, "TipAngle": 118})
            if number == 3
            else BITS[number]
        )
        tc = objects["S1Tool"]
        tool = objects[value(tc, "Tool")]
        require(
            int(value(tc, "ToolNumber")) == number
            and list(path_commands(z, tc)) == [("M6", {"T": number})]
            and value(tool, "BitShape") == template + ".fcstd"
            and all(float(value(tool, k)) == v for k, v in params.items()),
            "Wall archive tool",
        )
        commands = list(path_commands(z, objects["Cut"]))
        if number != 1:
            # path_commands validates all feed words are zero and strips them.
            for k, p in commands[:-1]:
                if k in ("G0", "G81"):
                    p["F"] = 0
        return commands, list(path_commands(z, objects["Stop"]))
