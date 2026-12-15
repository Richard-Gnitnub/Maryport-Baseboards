"""R13 MP-GEO-002. Relieve the square half-lap roots in assembly and sheet space."""
from collections import defaultdict
from hashlib import sha256
from itertools import combinations, product
import json
import math
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parents[2] / "sources/R12/nine-sheet-holding-tabs/files"
ALIGNMENT = SOURCE / "Approved_Features/Feature_Source_Alignment.json"


def _alignment():
    raw = ALIGNMENT.read_bytes()
    if sha256(raw).hexdigest() != "180f3ac8824d1c2768c89a0600e14fb6fb290ed3bc841c9567fa71bfced1b3a7":
        raise ValueError("Unexpected R12 stock alignment")
    return {p["part_id"]: p for p in json.loads(raw)["parts"] if p["role"] == "Half-lapped grid"}


GRID = _alignment()
# Two end webs have no full crossing. Keep their profiles unchanged.
WEBS = {k: v for k, v in GRID.items() if k not in {"05B-04", "01D-07"}}
RADIUS = 3.175 / 2
# FreeCAD writes six decimals in saved Path commands, including Z-11.999999.
PATH_EPS = 0.000002


def _axis(p):
    return p["stock_normal"].index(1.0)


def _spans(p, q):
    """Project the locked sheet envelope back onto the longitudinal axis."""
    m = p["rigid_transform"]
    bounds = p["xy_bounds_mm"]
    axis = _axis(q)
    lo, hi = sorted(sum(m[i][axis] * (bounds[i + k] - m[i][3]) for i in range(2))
                    for k in (0, 2))
    a, b = q["register_planes_mm"]
    return lo <= a < b <= hi


def _sheet(p, xyz):
    return tuple(sum(a * b for a, b in zip(row, (*xyz, 1))) for row in p["rigid_transform"][:2])


def plan():
    """Derive crossings from frozen stock planes, independent of candidate solids."""
    rows = {}
    for p, q in combinations(GRID.values(), 2):
        if _axis(p) == _axis(q) or not (_spans(p, q) and _spans(q, p)):
            continue
        centre = [0., 0., 1400.]
        for stock in (p, q):
            lo, hi = stock["register_planes_mm"]
            if abs(hi - lo - 12) > 1e-6:
                raise ValueError("Expected a 12 mm web")
            centre[_axis(stock)] = (lo + hi) / 2
        for part, mate in ((p, q), (q, p)):
            for side, edge in enumerate(mate["register_planes_mm"]):
                drill = centre.copy()
                drill[_axis(mate)] = edge + (1 if side == 0 else -1)
                drill[2] += 1 if _axis(part) == 0 else -1
                key = f"{part['part_id']}/{mate['part_id']}/{side}"
                rows[key] = dict(part=part["part_id"], mate=mate["part_id"], side=side,
                                 blank=part["blank_id"], crossing=tuple(centre),
                                 centre=tuple(drill), xy=_sheet(part, drill))
    if len(rows) != 180 or {row["part"] for row in rows.values()} != WEBS.keys():
        raise ValueError("Incomplete half-lap inventory")
    return rows


def _full_depth_lines(commands):
    old = (None, None, None)
    for line in commands.splitlines():
        words = line.partition("(")[0].partition(";")[0].split()
        if not words or not words[0].startswith("G"):
            continue
        coords = {w[0]: float(w[1:]) for w in words[1:] if w[0] in "XYZ"}
        end = tuple(coords.get(k, val) for k, val in zip("XYZ", old))
        if (words[0] in ("G1", "G01") and None not in (*old, *end)
                and max(old[2], end[2]) <= -12 + PATH_EPS):
            yield old[:2], end[:2]
        old = end


def read_profiles(folder):
    """Read the actual saved, active, full-depth tangent passes for all webs."""
    profiles = {}
    grouped = defaultdict(list)
    for pid, p in WEBS.items():
        filename = p["project"] if Path(folder) == SOURCE else p["project"].replace("R12_", "R13_")
        grouped[Path(folder) / filename].append(pid)
    for path, pids in grouped.items():
        with ZipFile(path) as zip_file:
            objects = {o.get("name"): o for o in ET.fromstring(zip_file.read("Document.xml"))
                       .findall("./ObjectData/Object")}

            def prop(obj, attr):
                return objects[obj].find(f"./Properties/Property[@name='{attr}']/*")

            operations = prop(prop("Job", "Operations").get("value"), "Group")
            for job in ("Job", "JobFixture"):
                if [w.get("value") for w in prop(job, "Fixtures")] != ["G54"]:
                    raise ValueError(f"{path.name} incorrect work offset")
            for pid in pids:
                name = "Tabs" + pid.replace("-", "_")
                tool = prop(prop(name, "ToolController").get("value"), "Tool").get("value")
                profile = prop(name, "Base").get("value")
                for item in ("Job", profile, name):
                    transform = prop(item, "Placement")
                    if any(float(transform.get(k)) != 0 for k in ("Px", "Py", "Pz", "Q0", "Q1", "Q2")):
                        raise ValueError(f"{pid} shifted path placement")
                if (name not in [item.get("value") for item in operations]
                        or prop(profile, "Active").get("value") != "true"
                        or prop(name, "Disabled").get("count") != "0"
                        or float(prop(tool, "Diameter").get("value")) != 3.175):
                    raise ValueError(f"{pid} inactive or wrong profile cutter")
                raw = zip_file.read(prop(name, "Path").get("file")).decode()
                profiles[pid] = list(_full_depth_lines(raw))
    return profiles


def _root(row, lines):
    """Prove that both tangent walls reach the full-depth tool centre."""
    part = WEBS[row["part"]]
    axis = _axis(part)
    sign = 1 - 2 * row["side"]

    def point(u, v):
        xyz = list(row["crossing"])
        xyz[1 - axis] += sign * (u - 6)
        xyz[2] += (1 - 2 * axis) * v
        return _sheet(part, xyz)

    pivot = point(RADIUS, RADIUS)
    for target in (point(2 * RADIUS, RADIUS), point(RADIUS, 2 * RADIUS)):
        # Straight runs may be split near a holding tab. Require at least
        # one additional radius of straight travel leaving the root.
        if not any(math.dist(pivot, a) <= PATH_EPS and math.dist(a, b) >= RADIUS
                   and abs(math.dist(a, b) - math.dist(target, b) - RADIUS) <= PATH_EPS
                   and min(abs(a[0] - b[0]), abs(a[1] - b[1])) <= PATH_EPS
                   for pair in lines for a, b in (pair, pair[::-1])):
            raise ValueError(f"Missing full-depth profile tangent at {row['part']} {pivot}")
    return point


def measure(profiles, cuts):
    """Cover the entire residual corner square and replay the 360 R12 witnesses."""
    rows = plan()
    if cuts.keys() - rows.keys():
        raise ValueError("Unexpected plunge")
    failed = set()
    contacts = defaultdict(list)
    margins = []
    for key, row in rows.items():
        point = _root(row, profiles[row["part"]])
        # The full stock left by a circular tool between two tangent walls
        # lies in [0, radius]². A disc covers this convex hull iff it covers
        # its four vertices. This also covers the maximum residual fillet.
        corners = [point(u, v) for u, v in product((0, RADIUS), repeat=2)]
        xy, z, diameter = cuts.get(key, ((0, 0), 0, 0))
        radius = diameter / 2 if z <= -12 + PATH_EPS else 0
        margin = radius - max(math.dist(xy, corner) for corner in corners)
        margins.append(margin)
        if margin < 0:
            failed.add(row["crossing"])
        # At each original sample the nearest point of the two tangent
        # segments is their common endpoint. Both members must be assessed.
        for other, dz in product((0, 1), (-0.2, 0.2)):
            pair = (other, row["side"]) if _axis(WEBS[row["part"]]) == 0 else (row["side"], other)
            sample = point(0.2, dz if _axis(WEBS[row["part"]]) == 0 else -dz)
            swept = (math.dist(sample, point(RADIUS, RADIUS)) <= RADIUS
                     or math.dist(sample, xy) <= radius)
            contacts[row["crossing"], pair, dz].append(swept)
    if len(contacts) != 360 or any(len(v) != 2 for v in contacts.values()):
        raise ValueError("Missing paired witness")
    return dict(crossings=len({r["crossing"] for r in rows.values()}), roots=len(rows),
                samples=len(contacts),
                interference_samples=sum(not any(v) for v in contacts.values()),
                failed_crossings=len(failed), uncut_roots=sum(v < 0 for v in margins),
                minimum_root_coverage_mm=min(margins))


def check_fit(profiles, cuts):
    result = measure(profiles, cuts)
    if result["uncut_roots"] or result["interference_samples"]:
        raise ValueError(f"Half-lap obstruction {result}")
    for key, row in plan().items():
        xy, z, diameter = cuts[key]
        if not (math.dist(xy, row["xy"]) <= PATH_EPS and abs(z + 12) <= PATH_EPS
                and diameter == 3.175):
            raise ValueError(f"{key} plunge outside nominal relief")
    return result


def _by_part():
    groups = defaultdict(list)
    for row in plan().values():
        groups[row["part"]].append(row)
    return groups


def apply(doc):
    """Cut only the 180 cylinders. Check removed timber against the analytic area."""
    import FreeCAD as App
    import Part

    # Area of a disc centred (1, 1) outside the open slot quadrant, in mm².
    area = (RADIUS ** 2 * (math.acos(1 / RADIUS) + math.pi / 4)
            - math.sqrt(RADIUS ** 2 - 1) - 1)
    volumes = {}
    for pid, rows in _by_part().items():
        p = WEBS[pid]
        obj = doc.getObject(p["cad_object"])
        normal = App.Vector(*p["stock_normal"])
        tools = [Part.makeCylinder(RADIUS, 14, App.Vector(*r["centre"]) - normal * 7, normal)
                 for r in rows]
        before = obj.Shape
        result = before.cut(Part.makeCompound(tools))
        removed = before.Volume - result.Volume
        if (not result.isValid() or len(result.Solids) != 1
                or abs(removed - area * 12 * len(rows)) > 0.0001):
            raise ValueError(f"{pid} relief intersects unexpected stock, removed {removed} mm³")
        volumes[pid] = removed
        obj.Shape = result
    doc.recompute()
    return dict(removed_mm3=volumes, reliefs=180, webs=len(volumes))


def verify(doc):
    """Measure the reopened cylindrical walls, allowing OCCT seams on a face."""
    import FreeCAD as App
    import Part

    matched = 0
    expected_area = 12 * RADIUS * (math.pi / 2 + 2 * math.acos(1 / RADIUS))
    for pid, rows in _by_part().items():
        p = WEBS[pid]
        axis = _axis(p)
        shape = doc.getObject(p["cad_object"]).Shape
        if not shape.isValid() or len(shape.Solids) != 1:
            raise ValueError(f"{pid} invalid web")
        walls = []
        for face in shape.Faces:
            surface = face.Surface
            if (isinstance(surface, Part.Cylinder) and abs(surface.Radius - RADIUS) < 1e-7
                    and abs(abs(surface.Axis[axis]) - 1) < 1e-9):
                bounds = face.BoundBox
                span = [bounds.XMin, bounds.YMin][axis], [bounds.XMax, bounds.YMax][axis]
                if math.dist(span, p["register_planes_mm"]) < 1e-6:
                    walls.append(((surface.Center[1-axis], surface.Center[2]), face.Area))
        for row in rows:
            c = row["centre"]
            area = sum(a for xy, a in walls if math.dist(xy, (c[1-axis], c[2])) < 1e-6)
            if abs(area - expected_area) > 0.0001:
                raise ValueError(f"{pid} missing or damaged through relief at {c}, area {area}")
            matched += 1
    overlaps = []
    samples = 0
    for row in plan().values():
        if row["part"] >= row["mate"] or row["side"]:
            continue
        members = [doc.getObject(WEBS[row[k]]["cad_object"]).Shape for k in ("part", "mate")]
        overlap = abs(members[0].common(members[1]).Volume)
        if overlap > 0.0001:
            raise ValueError(f"Overlapping webs at {row['crossing']}, {overlap} mm³")
        overlaps.append(overlap)
        # Replay the original physical points on both reopened parts. A
        # 0.2 mm inset from each edge of the 12 mm stock means ±5.8 mm.
        for delta in product((-5.8, 5.8), (-5.8, 5.8), (-0.2, 0.2)):
            xyz = App.Vector(*row["crossing"]) + App.Vector(*delta)
            if any(member.isInside(xyz, 1e-7, False) for member in members):
                raise ValueError(f"Unrelieved nominal corner at {xyz}")
            samples += 1
    if len(overlaps) != 45 or samples != 360:
        raise ValueError("Incomplete native half-lap fit checks")
    return dict(webs=len(WEBS), reliefs=matched, cylindrical_area_mm2=expected_area,
                crossings=len(overlaps), samples=samples, maximum_common_mm3=max(overlaps))
