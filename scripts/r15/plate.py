"""R15 separate plate blank. Build and independently replay an editable native CAM job."""
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import tempfile
from xml.etree import ElementTree
from zipfile import ZipFile

from verify_collar_cam import parse_commands, path_commands, prop, value, verify_placement

ROOT = Path(__file__).resolve().parents[2]
FILE = "Maryport_R15_Gussets.FCStd"
# Assembly centre and offcut centre. A half turn about X presents the underside.
SITES = {"S1": (251.5640365546422, 1558.3333333333333, 110),
         "C2A": (222.5, 890, 300), "C3B": (2500, 500, 490)}
ARMS = {"E": (1, 0), "N": (0, -1), "W": (-1, 0), "S": (0, 1)}
FIXTURE = [(x, y) for y in (12, 228) for x in (12, 300, 588)]
TOOLS = {3: ("drill", dict(Diameter=3.5, TipAngle=118)),
         4: ("chamfer", dict(Diameter=8, TipDiameter=2, CuttingEdgeAngle=90, CuttingEdgeHeight=3)),
         1: ("endmill", dict(Diameter=3.175, ShankDiameter=3.175, CuttingEdgeHeight=12))}
STAGES = {"Fixture": 3, "SecureBlank": 3, "Through": 3, "ChangeToSeat": 3,
          "Seats": 4, "ChangeToMill": 4, "Slots": 1, "Profiles": 1, "FinishPark": 1}
DEPTHS = {"Fixture": -7.06, "Through": -7.06, "Seats": -2.1}
FAULTS = ["missing_bore", "shifted_seat", "shallow_seat", "missing_stop", "wrong_park",
          "missing_slot", "severed_tabs", "shifted_clone"]


def check(ok, problem):
    if not ok:
        raise ValueError(problem)


def digest(path):
    check(path.is_file() and not path.is_symlink(), f"Not a regular file: {path.name}")
    return sha256(path.read_bytes()).hexdigest()


def inputs(breps):
    return {site: digest(breps / (site + ".brep")) for site in SITES}


def register():
    return [dict(site=site, arm=arm, assembly=[x+44*u, y-44*v, 1350],
                 bore=[cx+44*u, 120+44*v], cross_end=[cx+32.15*u, 120+32.15*v],
                 notch_start=[cx+55.85*u, 120+55.85*v])
            for site, (x, y, cx) in SITES.items() for arm, (u, v) in ARMS.items()]


def raster(open_end=False):
    """Outer notches extend into waste beyond the profile. No tip slug remains."""
    a, b = (57.4375, 85) if open_end else (-30.5625, 30.5625)
    h = 4.5625
    # Start with open zigzag lanes. Closing a perimeter first can detach a slug
    # at final depth. Finish both sides only after clearing the entire interior.
    edge = h if open_end else 6.15
    return [(a, -h), (b, -h), (b, -h/2), (a, -h/2), (a, 0), (b, 0),
            (b, h/2), (a, h/2), (a, h), (b, h),
            *([] if open_end else [(b, edge)]), (b, -edge),
            *([] if open_end else [(b, -h)]), (a, -h), (a, -6.15), (a, 6.15)]


def profile(cx, depth):
    """Mitred outside tool-centre path. Four full-width bridges on the final pass."""
    tip = math.ceil((80 + math.sqrt(2)*1.5875)*1e6)/1e6
    points = [(cx+dx, 120+dy) for dx, dy in ((tip, 0), (0, tip), (-tip, 0), (0, -tip), (tip, 0))]
    yield *points[0], depth
    for a, b in zip(points, points[1:]):
        if depth == -6:
            for sign, levels in ((-1, (-6, -4.5)), (1, (-4.5, -6))):
                t = .5 + sign*(6 + 3.175)/2/math.dist(a, b)
                for z in levels:
                    yield *(u + (v-u)*t for u, v in zip(a, b)), z
        yield *b, depth


def cuts(name):
    """Native custom operations remain editable. No controller file is written."""
    def contour(path):
        x, y, z = path[0]
        yield "G0 Z10"
        yield f"G0 X{x:.6f} Y{y:.6f}"
        yield f"G1 Z{z}"
        for x, y, z in path[1:]:
            yield f"G1 X{x:.6f} Y{y:.6f} Z{z}"
        yield "G0 Z10"

    for _, _, cx in SITES.values():
        for depth in (-1.5, -3, -4.5, -6):
            if name == "Slots":
                for open_end, axes in ((False, ((1, 0), (0, 1))), (True, ARMS.values())):
                    for u, v in axes:
                        yield from contour([(cx+u*x-v*y, 120+v*x+u*y, depth)
                                            for x, y in raster(open_end)])
            else:
                yield from contour(list(profile(cx, depth)))


def custom(name):
    if name in ("Slots", "Profiles"):
        return list(cuts(name))
    return ["G0 Z10", "G0 X130 Y5", "M5"] + ([] if name == "FinishPark" else ["M0"])


def check_paths(paths):
    """Reject wrong handoffs, incomplete drilling, wrong-side seats and altered custom motions."""
    check(list(paths) == list(STAGES), "Plate stage order")
    targets = {(x+dx, 120+dy) for x in (110, 300, 490)
               for dx, dy in ((44, 0), (0, 44), (-44, 0), (0, -44))}
    for name, commands in paths.items():
        if name not in DEPTHS:
            check(commands == list(parse_commands(custom(name))), f"{name} motion")
            continue
        check(commands[:3] == [("G0", {"Z": 10}), ("G90", {}), ("G98", {})] and
              commands[-3:] == [("G80", {}), ("G0", {"Z": 10}), ("G0", {"Z": 10})],
              name + " retract")
        expected = set(FIXTURE) if name == "Fixture" else targets.copy()
        moves = commands[3:-3]
        check(len(moves) == len(expected)*2, name + " inventory")
        for approach, (mode, args) in zip(moves[::2], moves[1::2]):
            xy = (args.get("X"), args.get("Y"))
            check(mode == "G81" and xy in expected and approach == ("G0", dict(zip("XY", xy))),
                  name + " station")
            expected.remove(xy)
            check(args == dict(X=xy[0], Y=xy[1], Z=DEPTHS[name], R=10), name + " depth")


def signature(paths):
    return sha256(json.dumps(paths, sort_keys=True, allow_nan=False).encode()).hexdigest()


def tool_change(number, commands):
    """The stored or recomputed M6 must select the tool linked to this operation."""
    check(number in TOOLS and list(commands) == [("M6", {"T": number})], "Incorrect plate tool change")


def archived(path, sources):
    """Read the actual stored operation group and individual paths without opening FreeCAD."""
    with ZipFile(path) as archive:
        check(len(archive.namelist()) == len(set(archive.namelist())), "Duplicate archive entry")
        objects = {o.get("name"): o for o in ElementTree.fromstring(
            archive.read("Document.xml")).findall("./ObjectData/Object")}
        job = objects["PlateJob"]
        verify_placement(job)
        stock = objects[value(job, "Stock")]
        verify_placement(stock, z=-6)
        check([float(value(stock, k)) for k in ("Length", "Width", "Height")] == [600, 240, 6]
              and [x.get("value") for x in prop(job, "Fixtures")] == ["G54"]
              and not value(job, "PostProcessorOutputFile"), "Invalid plate stock or offset")
        models = objects[value(job, "Model")]
        linked = []
        for link in prop(models, "Group"):
            item, = prop(objects[link.get("value")], "Objects")
            linked.append(item.get("value"))
        check(sorted(linked) == sorted("Gusset"+site for site in SITES)
              and all(value(objects["Gusset"+key], "SourceSHA256") == sha for key, sha in sources.items()),
              "Archived plate registration")
        group = objects[value(job, "Operations")]
        names = [item.get("value") for item in prop(group, "Group")]
        check(names == list(STAGES), "Missing or reordered plate operations")
        result = {}
        for name in names:
            op = objects[name]
            verify_placement(op)
            tc = objects[value(op, "ToolController")]
            bit = objects[value(tc, "Tool")]
            number = STAGES[name]
            tool_change(number, path_commands(archive, tc))
            check(value(op, "Active") == "true" and int(value(tc, "ToolNumber")) == number and
                  all(float(value(bit, k)) == v for k, v in TOOLS[number][1].items()), name + " tool")
            check(all(float(value(tc, k)) == 0 for k in
                      ("VertFeed", "HorizFeed", "VertRapid", "HorizRapid", "SpindleSpeed")),
                  "Unqualified rates")
            if name in DEPTHS:
                raw = archive.read(prop(op, "Locations").get("file"))
                points = FIXTURE if name == "Fixture" else [r["bore"] for r in register()]
                check(struct.unpack("<I", raw[:4])[0] == len(points)
                      and sorted(struct.iter_unpack("<ddd", raw[4:])) == sorted((x, y, 0) for x, y in points)
                      and float(value(op, "FinalDepth")) == DEPTHS[name]
                      and value(op, "AddTipLength") == "false", name+" editable cycle")
            else:
                check(value(op, "Source") == "0" and [v.get("value") for v in prop(op, "Gcode")] == custom(name),
                      name+" editable motions")
            result[name] = list(path_commands(archive, op))
        check_paths(result)
        return result


def run(breps, out):
    from r13.profile import CONSOLE
    from r15.plate_stock import replay
    breps, out = Path(breps).resolve(), Path(out).resolve()
    check(not out.is_relative_to(ROOT), "External plate output required")
    refs = inputs(breps)
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="r15-plate-") as home:
        env = dict(os.environ, HOME=home, QT_QPA_PLATFORM="offscreen", PYTHONNOUSERSITE="1",
                   PYTHONDONTWRITEBYTECODE="1", NATIVE=str(Path(__file__).with_name("plate_native.py")),
                   PLATE_BREPS=str(breps), PLATE_OUT=str(out))
        for key in ("PYTHONHOME", "PYTHONPATH", "LD_LIBRARY_PATH", "PYTHONOPTIMIZE"):
            env.pop(key, None)
        native = Path(home) / "native.json"
        proc = subprocess.run([env["FREECAD_CMD"], "-c"], cwd=home, env=env, input=CONSOLE.encode(),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        if proc.returncode or not native.is_file():
            lines = proc.stdout.decode(errors="replace").splitlines()
            reason = "\n".join(s for s in lines if s.strip() and "%" not in s)
            raise ValueError("Native plate replay failed: " + reason[-2500:])
        result = json.loads(native.read_bytes())
    paths = archived(out / FILE, inputs(breps))
    report = dict(status="PASS", manufacturing="BLOCKED", source=refs, path=FILE, native=result,
                  register=register(), sequence=list(STAGES), stock=replay(paths))
    (out / "plate.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return validate(breps, out)


def validate(breps, out):
    from r15.plate_stock import replay
    breps, out = Path(breps), Path(out)
    check({p.name for p in out.iterdir()} == {FILE, "plate.json"}, "Plate evidence inventory")
    hashes = {name: digest(out / name) for name in (FILE, "plate.json")}
    report = json.loads((out / "plate.json").read_bytes())
    data = report["native"]
    paths = archived(out / FILE, inputs(breps))
    check(report["status"] == "PASS" and report["manufacturing"] == "BLOCKED"
          and report["path"] == FILE and data["sha256"] == hashes[FILE]
          and data["source"] == report["source"] == inputs(breps)
          and data["freecad"] == "1.0.0" and data["occt"] == "7.7.2"
          and data["solved"] == data["saved"] == signature(paths)
          and data["rejected"] == FAULTS and report["sequence"] == list(STAGES)
          and report["register"] == register() and report["stock"] == replay(paths),
          "Plate source, stock, path or control evidence mismatch")
    for key in ("original", "recomputed"):
        check(set(data[key]) == set(SITES) and all(
            len(row) == 2 and all(0 <= v < .0001 for v in row)
            for row in data[key].values()), "Model or clone evidence")
    return hashes
