"""Independent schedule and motion acceptance for nine parts and 21 secondary setups."""

import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree
from zipfile import ZipFile

from r13.profile import CONSOLE
from r14.plan import ROOT, digest, require
from s1.finishing import PARK, TOOLS, signature
from s1.finishing import STAGES as TOOLS_BY_STAGE
from verify_collar_cam import path_commands, prop, value, verify_placement

# Broad face up. X runs towards the interior from the original end, Y up
# the web. The cheek station is the centre of the end face in plan.
# The two numbers for a web are its joint axis and the new rebate boundaries.
ENDS = {
    "05D-09": ("C1A07", 33, ((16, 50), (62, 72.15))),
    "03D-06": ("C1A08", 33, ((16, 50), (62, 72.15))),
    "03D-07": ("C2A09", 33, ((16, 50), (62, 72.15))),
    "02A-03": ("C2B03", 43.5, ((17, 70), (82, 92.15))),
    "02C-10": ("C3A01", 33, ((16, 50), (62, 72.15))),
    "02C-09": ("C3B06", 33, ((16, 50), (62, 72.15))),
    "06D-03": ("C1A", None, ()),
    "05D-05": ("C2A", None, ()),
    "02D-10": ("C3A", None, ()),
}
TOP = {
    "05D-09": (28, ((16, 40), (52, 62.15))),
    "03D-07": (23, ((16, 30), (42, 52.15))),
    "02A-03": (32.5, ((17, 48), (60, 70.15))),
}


def schedule(part, upper):
    return TOP[part] if upper and part in TOP else ENDS[part][1:]


STAGES = ("Face", "Upper", "Lower")
R = 1.5875


def stages(part):
    return STAGES if ENDS[part][1] else STAGES[:1]


def traces(part):
    from curves.plan import STATIONS, UPPER

    key = ENDS[part][0]
    if key in STATIONS:
        first, second = STATIONS[key][-2:]
        for top in (False, True):
            end = UPPER.get(key, second) if top else second
            for left, right in ((first + 6, end - 6), (end + 6, end + 16.15)):
                a, b = left + R, right - R
                path = [(a, -2)]
                for j, y in enumerate((1.5, 3, 4.5, 6, 7.5, 9, 12 - R)):
                    path.extend(((b, y), (a, y)) if j % 2 else ((a, y), (b, y)))
                path.extend(((b, 12), (b, -2), (a, -2), (a, 12), (a, -2)))
                yield [(x, 100 - y if top else y) for x, y in path]
    else:
        # Traverse the open rebate from outside the tip. No overrun into
        # the main tongue or into either retained fixing.
        for upper in (False, True):
            path = [(-2, -2)]
            for n, y in enumerate((1, 2.5, 4, 5.5, 7, 8.5, 10, 12 - R)):
                path.extend(((15, y), (-2, y)) if n % 2 else ((-2, y), (15, y)))
            yield [(x, 100 - y if upper else y) for x, y in path]


def commands(part):
    lines = ["G0 Z18"]
    for n in range(1, 9):
        for path in traces(part):
            x, y = path[0]
            lines.extend((f"G0 X{x:g} Y{y:g}", f"G1 Z{-1.5 * n:g}"))
            lines.extend(f"G1 X{x:.6f} Y{y:.6f}" for x, y in path[1:])
            lines.append("G0 Z18")
    return lines


def face(part, rows):
    """Read saved moves, checking complete XY coverage at each of eight levels."""
    bays = ENDS[part][2]
    lanes = (
        [1.5, 3, 4.5, 6, 7.5, 9, 10.4125]
        if bays
        else [1, 2.5, 4, 5.5, 7, 8.5, 10, 10.4125]
    )
    require(len(rows) == 1 + 8 * (88 if bays else 38), "Incomplete face pass")
    it = iter(rows)

    def take(code, **fields):
        move, words = next(it)
        require(
            move == code and words == fields, f"{part} unexpected cut {move} {words}"
        )
        return words

    take("G0", Z=18)
    sweep = []
    for level in range(1, 9):
        for top in (False, True):
            widths = (
                [(lo + R, hi - R) for lo, hi in schedule(part, top)[1]]
                if bays
                else [(-2, 15)]
            )
            for a, b in widths:

                def y(u, top=top):
                    return 100 - u if top else u

                take("G0", X=a, Y=y(-2))
                take("G1", Z=-1.5 * level)
                left, right = a, b
                for v in lanes:
                    first = take("G1", X=left, Y=y(v))
                    last = take("G1", X=right, Y=y(v))
                    left, right = right, left
                if bays:
                    for x, v in ((b, 12), (b, -2), (a, -2), (a, 12), (a, -2)):
                        take("G1", X=x, Y=y(v))
                if level == 8:
                    x1, x2 = sorted([first["X"], last["X"]])
                    sweep.append((x1, x2, last["Y"] + (-R if top else R)))
                take("G0", Z=18)
    return sweep


def pilot(part, stage, rows, stop):
    x = schedule(part, stage == "Upper")[0]
    require(x and stop == PARK, "Missing pilot or tool-change stop")
    position = {"X": x, "Y": 0, "F": 0}
    cycle = dict(position, Z=-26, R=12)
    clear = ("G0", {"Z": 12, "F": 0})
    require(
        rows
        == [
            clear,
            ("G90", {}),
            ("G98", {}),
            ("G0", position),
            ("G81", cycle),
            ("G80", {}),
            clear,
            ("G0", {"Z": 12}),
        ],
        "Pilot registration or depth",
    )
    return rows[4][1]


def launch(folder, part):
    with tempfile.TemporaryDirectory(prefix="corner-end-") as tmp:
        env = dict(
            os.environ,
            HOME=tmp,
            QT_QPA_PLATFORM="offscreen",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONNOUSERSITE="1",
            END_PART=part,
            END_OUT=str(folder),
            NATIVE=str(ROOT / "scripts/curves/end_native.py"),
        )
        for name in ("LD_LIBRARY_PATH", "PYTHONHOME", "PYTHONPATH", "PYTHONOPTIMIZE"):
            env.pop(name, None)
        log = folder / (part + ".log")
        with log.open("xb") as file:
            trial = subprocess.run(
                [env["FREECAD_CMD"], "-c"],
                input=CONSOLE.encode(),
                cwd=tmp,
                stdout=file,
                stderr=subprocess.STDOUT,
                env=env,
                timeout=780,
                check=False,
            )
        require(trial.returncode == 0, "Corner end replay failed " + str(log))
        return json.loads((folder / (part + ".json")).read_bytes())


def archived(path, part, stage):
    """Read raw active paths, registration, links and tooling before a native solve."""
    with ZipFile(path) as z:
        require(
            len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None,
            "Damaged corner archive",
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
            "corner archived setup",
        )
        for name in ("Cut", "Stop"):
            item = objects[name]
            verify_placement(item)
            require(
                value(item, "Active") == "true"
                and value(item, "ToolController") == "S1Tool",
                "Inactive corner cut",
            )
        number = TOOLS_BY_STAGE[stage]
        template, params = TOOLS[number]
        tc = objects["S1Tool"]
        bit = objects[value(tc, "Tool")]
        require(
            int(value(tc, "ToolNumber")) == number
            and list(path_commands(z, tc)) == [("M6", {"T": number})]
            and value(bit, "BitShape") == template + ".fcstd"
            and all(float(value(bit, k)) == v for k, v in params.items()),
            "Archived corner tool",
        )
        commands = list(path_commands(z, objects["Cut"]))
        if stage != "Face":
            # The shared parser rejects feeds other than zero and removes the F word.
            for name, p in commands[:-1]:
                if name in ("G0", "G81"):
                    p["F"] = 0
        stop = list(path_commands(z, objects["Stop"]))
        require(stop == PARK, "Lost corner stop")
        if stage == "Face":
            face(part, commands)
            return signature(commands), None
        return signature(commands), pilot(part, stage, commands, stop)


def check(rows, folder):
    require(set(rows) == set(ENDS), "End setup inventory")
    jobs = []
    for p, report in rows.items():
        require(set(report) == set(stages(p)), "Missing setup " + p)
        for name, info in report.items():
            path = f"{p}-{name}.FCStd"
            require(
                info["sha256"] == digest(folder / path)
                and info["rejected"] == ["omitted", "shifted", "park"]
                and info["passes"] == (8 if name == "Face" else 1)
                and info["saved"] == info["recomputed"]
                and info["saved"]["residual_mm3"] < 1.0e-4
                and info["saved"]["removed_mm3"] > 0,
                "Corner end motion " + path,
            )
            motion, _ = archived(folder / path, p, name)
            require(motion == info["saved"]["signature"], "Changed archived motion")
            jobs.append(path)
    return dict(status="PASS", manufacturing="BLOCKED", jobs=jobs, records=rows)


def run(results, out, runtime):
    out.mkdir()
    with ThreadPoolExecutor(max_workers=3) as pool:
        reports = list(pool.map(lambda p: launch(out, p), ENDS))
    return check(dict(zip(ENDS, reports)), out)
