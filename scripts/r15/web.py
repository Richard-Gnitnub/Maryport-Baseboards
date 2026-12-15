"""Independent local datums and evidence checks for the R15 web refixtures."""
import json
import math
import os
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

# Joint, positive local X direction and assembly intersection of both web midplanes.
WEBS = {
    "03D-04": ("S1", "Y", 251.5640365546422, 1558.3333333333333),
    "09B-03": ("S1", "X", 251.5640365546422, 1558.3333333333333),
    "03D-02": ("C2A", "Y", 222.5, 890.),
    "03D-07": ("C2A", "X", 222.5, 890.),
    "01D-02": ("C3B", "Y", 2500., 500.),
    "04D-06": ("C3B", "X", 2500., 500.),
}
STAGES = ("Face", "Edge")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    check(path.is_file() and not path.is_symlink(), f"Expected regular file {path.name}")
    return sha256(path.read_bytes()).hexdigest()


def guide_paths():
    # Both lanes overlap. Each stroke enters from outside the web.
    paths = []
    r = 3.175 / 2
    for a, b in ((-56, -32), (32, 56)):
        left, right = a+r, b-r
        for y in (1.5, 6-r):
            paths.append([(left, -2), (left, y), (right, y), (right, -2)])
        for x in (left, right):
            paths.append([(x, -2), (x, 6)])
    return paths


def datum(part, stage):
    joint, axis, x, y = WEBS[part]
    arms = "SN" if axis == "Y" else "WE"
    pilots = [dict(arm=arm, x_mm=x+offset*(axis == "X"), y_mm=y+offset*(axis == "Y"),
                   entry_z_mm=1356, tip_z_mm=1370) for arm, offset in zip(arms, (-44, 44))]
    return dict(part=part, stage=stage, site=joint, axis=axis, crossing_mm=[x, y, 1350.],
                tool=1 if stage == "Face" else 2,
                next_setup=f"{part}-Edge" if stage == "Face" else "Unload",
                pilots=pilots if stage == "Edge" else [])


def stock_files(part, breps):
    return {name: digest(breps / name) for name in (part+"-R14.brep", part+".brep")}


def removed(stage):
    if stage == "Face":
        # Two 24 mm × 6 mm pockets, with a half-disc at each of four ends.
        return 12 * (2*24*6 + 2*math.pi*1.5875**2)
    return 2*math.pi * (14 - 2/3/math.tan(math.radians(59)))


def reference_paths():
    """Fixed stations independent of CAD generation and tool offset computation."""
    for a, b in ((-54.4125, -33.5875), (33.5875, 54.4125)):
        for y in (1.5, 4.4125):
            yield [(a, -2), (a, y), (b, y), (b, -2)]
        yield [(a, -2), (a, 6)]
        yield [(b, -2), (b, 6)]


def reference_commands(stage):
    clear = ("G0", {"Z": 12, "F": 0})
    yield clear
    if stage == "Face":
        for index, wire in enumerate(reference_paths()):
            for i in range(1, 9):
                yield clear
                yield "G0", dict(X=wire[0][0], Y=-2, F=0)
                yield "G0", dict(Z=8, F=0)
                for x, y in wire:
                    yield "G1", dict(X=x, Y=y, Z=-1.5*i, F=0)
                if i < 8:
                    # Engrave feeds to the next depth at the last point before
                    # retracting. This point must lie in the same envelope.
                    yield "G1", dict(X=wire[-1][0], Y=wire[-1][1], Z=-1.5*(i+1), F=0)
            if index < 7:
                yield clear
    else:
        yield "G90", {}
        yield "G98", {}
        for x in (-44, 44):
            yield "G0", dict(X=x, Y=0, F=0)
            yield "G81", dict(X=x, Y=0, R=12, Z=-20, F=0)
        yield "G80", {}
        yield clear
    yield "G0", {"Z": 12}


STOP = [("G0", {"Z": 18}), ("G0", {"X": 0, "Y": -25}), ("M5", {}), ("M0", {})]


def check_path(stage, commands, stop):
    check(stop == STOP, "Invalid web park or manual stop")
    check(commands == list(reference_commands(stage)), "Invalid web motion")
    if stage == "Edge":
        return [values for code, values in commands if code == "G81"]
    # Extract the full-depth passes from the actual motion after the start
    # clearance. Earlier passes, including the end plunges, are subsets.
    strokes = []
    for i, (code, values) in enumerate(commands):
        if code != "G0" or values.get("Z") != 8 or commands[i+1][1]["Z"] != -12:
            continue
        stroke = []
        for name, p in commands[i+1:]:
            if name != "G1":
                break
            stroke.append((p["X"], p["Y"]))
        strokes.append(stroke)
    check(strokes == list(reference_paths()), "Missing full-depth pass")
    return strokes


CONTROLS = ["missing cut", "shifted cut", "missing pause", "shifted park", "shifted clone"]


def archived(path, part, stage):
    """Cross-check the stored path before any FreeCAD restore or execution."""
    from verify_collar_cam import path_commands, prop, value, verify_placement

    face = stage == "Face"
    op = "Seat" if face else "Pilots"
    with ZipFile(path) as archive:
        check(len(archive.namelist()) == len(set(archive.namelist())), "Duplicate web archive entry")
        root = ElementTree.fromstring(archive.read("Document.xml"))
        objects = {o.get("name"): o for o in root.findall("./ObjectData/Object")}

        def links(name, field):
            return [item.get("value") for item in prop(objects[name], field)]

        job = objects["JobWeb"]
        check(value(job, "Label") == f"{part} · {stage}" and value(job, "Stock") == "WebStock"
              and links("JobWeb", "Fixtures") == ["G54"]
              and links(value(job, "Model"), "Group") == ["Clone"]
              and links("Clone", "Objects") == ["WebTarget"]
              and links(value(job, "Operations"), "Group") == [op, "Stop"]
              and links(value(job, "Tools"), "Group") == ["WebTool"]
              and not value(job, "PostProcessorOutputFile"), "Archived web links")
        for name in (op, "Stop"):
            item = objects[name]
            verify_placement(item)
            check(value(item, "Active") == "true" and value(item, "ToolController") == "WebTool",
                  "Inactive web operation")
        tc = objects["WebTool"]
        bit = objects[value(tc, "Tool")]
        number = 1 if face else 2
        check(int(value(tc, "ToolNumber")) == number
              and list(path_commands(archive, tc)) == [("M6", {"T": number})]
              and value(bit, "BitShape") == ("endmill.fcstd" if face else "drill.fcstd")
              and float(value(bit, "Diameter")) == (3.175 if face else 2)
              and float(value(bit, "CuttingEdgeHeight" if face else "TipAngle")) == (12 if face else 118),
              "Archived web tool")
        # The shared parser checks every feed is zero, then strips that word.
        expected = [(code, {k: v for k, v in words.items() if k != "F"})
                    for code, words in reference_commands(stage)]
        check(list(path_commands(archive, objects[op])) == expected
              and list(path_commands(archive, objects["Stop"])) == STOP
              and links("Stop", "Gcode") == ["G0 Z18", "G0 X0 Y-25", "M5", "M0"],
              "Archived web motion or manual pause")


def validate(breps: Path, out: Path):
    path = out / "web.json"
    hashes = {path.name: digest(path)}
    report = json.loads(path.read_bytes())
    check(report["status"] == "PASS" and report["manufacturing"] == "BLOCKED"
          and report["FreeCAD"] == "1.0.0" and report["OCCT"] == "7.7.2", "Web status")
    names = {f"{part}-{stage}.FCStd": (part, stage) for part in WEBS for stage in STAGES}
    check(set(report["jobs"]) == set(names) and
          set(p.name for p in out.iterdir()) == set(names) | {path.name}, "Web job inventory")
    for name, (part, stage) in names.items():
        job = report["jobs"][name]
        hashes[name] = digest(out / name)
        check(job["sha256"] == hashes[name] and job["inputs"] == stock_files(part, breps)
              and job["setup"] == datum(part, stage), f"Wrong web setup or hash {name}")
        archived(out / name, part, stage)
        check(job["rejected"] == CONTROLS, "Missing web controls")
        for mode in ("saved", "recomputed"):
            row = job[mode]
            check(row["commands"] == (449 if stage == "Face" else 10)
                  and row["stop"] == ["G0", "G0", "M5", "M0"]
                  and 0 <= row["missing_land_mm3"] < 1e-4
                  and 0 <= row["max_difference_mm3"] < 1e-4
                  and abs(row["removed_mm3"] - removed(stage)) < 1e-4,
                  f"{name} {mode} web replay")
    return hashes


def run(breps: Path, out: Path):
    from r13.profile import CONSOLE
    breps, out = Path(breps).resolve(), Path(out).resolve()
    check(not out.is_relative_to(Path(__file__).resolve().parents[2]), "External web output required")
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="maryport-web-") as temp:
        env = dict(os.environ, HOME=temp, PYTHONNOUSERSITE="1", QT_QPA_PLATFORM="offscreen",
                   PYTHONDONTWRITEBYTECODE="1",
                   NATIVE=str(Path(__file__).with_name("web_native.py").resolve()),
                   WEB_BREPS=str(breps), WEB_OUT=str(out))
        for key in ("PYTHONPATH", "PYTHONHOME", "LD_LIBRARY_PATH", "PYTHONOPTIMIZE"):
            env.pop(key, None)
        proc = subprocess.run([env["FREECAD_CMD"], "-c"], cwd=temp, env=env,
                              input=CONSOLE.encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        check(proc.returncode == 0 and (out / "web.json").is_file(),
              f"Native web CAM failed {proc.stdout[-3500:]!r}")
    return validate(breps, out)
