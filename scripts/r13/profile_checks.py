"""Independent material checks for saved and solved outer profiles."""
import math

# R12 audit of 091622e, 37 near-face intersections and 13 vertex-screen cases.
# Positions are in each original nest's millimetre frame. 02D-11 includes a
# boundary vertex with a positive-volume intersection confirmed in OCCT.
RADIUS = 3.175 / 2
WITNESSES = {
    "01A-05": [(204.07498908, 1033.233, -6.77866)],
    "02A-02": [(578.0184259, 1122.7705, -0.05)],
    "02D-10": [(30.5322826, 803.233583, -11.95), (53.1405727, 803.233583, -0.05), (52.85358059, 798.064833, -0.05)],
    "02D-11": [(40.8472677, 909.253583, -0.05), (40.48189764, 904.034833, -0.0)],
    "03C-12": [(24.1777159, 901.57175, -11.95), (20.0286954, 946.0248274, -0.05), (102.98858415, 983.553, -0.05000255)],
    "05D-05": [(423.7759331, 648.0539314, -0.05), (511.3458767, 626.5003893, -11.95), (513.768, 647.84332073, -0.05)],
    "06D-01": [(114.2601564, 635.8104654, -11.95), (119.96, 635.92800618, -11.92303191)],
    "06D-03": [(326.2860305, 599.5226597, -11.95), (326.2860296, 577.6962771, -0.05), (332.0, 577.93111654, -0.05)],
    "06D-04": [(432.286105, 588.1903678, -0.05), (438.02, 588.44745238, -0.05)],
    "06D-09": [(31.2713528, 711.277, -0.05)],
    "06D-10": [(31.2700349, 817.297, -11.95)],
    "06D-11": [(20.0239522, 973.2881192, -0.05), (77.675027, 878.53575, -11.95), (20.0070931, 873.332, -0.015)],
    "07A-09": [(543.5127055, 1308.07, -11.95), (496.1607483, 1258.1488714, -0.05), (496.12, 1258.12, -0.05)],
    "07A-11": [(20.0472453, 1369.6715841, -0.05), (20.04, 1369.68258664, -0.03)],
    "07A-12": [(80.0676916, 1369.6714601, -11.95)],
    "07D-01": [(20.0271507, 57.4777141, -11.95), (77.6713404, 20.0421191, -0.05), (77.6913561, 20.025, -0.015)],
    "08A-01": [(194.5719146, 913.5755551, -0.05), (194.5719146, 913.5755551, -11.95)],
    "08B-02": [(456.750677, 68.0, -0.01)],
    "09A-01": [(194.5719123, 913.5755486, -0.05), (194.5719123, 913.5755486, -11.95)],
    "09B-01": [(146.6400024, 817.7839212, -0.05), (146.6400024, 817.7839212, -11.95)],
    "09C-02": [(164.3653478, 249.3150309, -0.05), (164.3653478, 249.3150309, -11.95)],
    "09C-03": [(270.2363428, 249.3150514, -0.05), (270.2363428, 249.3150514, -11.95)],
    "09C-04": [(376.1073428, 249.3150514, -0.05), (376.1073428, 249.3150514, -11.95)],
    "09C-05": [(482.0312555, 249.1049136, -0.05), (482.0312555, 249.1049136, -11.95)],
    "09C-08": [(540.6813889, 969.5028531, -11.95)],
}


def arc_points(a, b, params, direction):
    i, j = params.get("I", 0), params.get("J", 0)
    cx, cy = a[0] + i, a[1] + j
    radius = math.hypot(i, j)
    if (not radius or abs(math.hypot(b[0] - cx, b[1] - cy) - radius) > 0.005
            or params.get("K", 0)):
        raise ValueError("invalid XY arc")
    start = math.atan2(-j, -i)
    stop = math.atan2(b[1] - cy, b[0] - cx)
    sweep = (direction * (stop - start)) % math.tau or math.tau
    # Bound XY chord error to 0.0005 mm.
    step = min(math.pi / 12, 2 * math.acos(max(-1, 1 - 0.0005 / radius)))
    count = max(1, math.ceil(sweep / step))
    for k in range(1, count):
        angle = start + direction * sweep * k / count
        yield (cx + radius * math.cos(angle), cy + radius * math.sin(angle),
               a[2] + (b[2] - a[2]) * k / count)
    yield b


def read_segments(raw):
    """Read FreeCAD's native path serialization, including ramps and arcs."""
    segments = []
    pos = (0, 0, 10)
    for line in raw.splitlines():
        words = line.partition("(")[0].split()
        if not words:
            continue
        kind = words[0]
        values = {word[0]: float(word[1:]) for word in words[1:]}
        if (kind not in ("G0", "G1", "G2", "G3") or values.keys() - set("XYZFIJK")
                or not all(map(math.isfinite, values.values()))):
            raise ValueError(f"unsupported move {line}")
        dest = tuple(values.get(k, v) for k, v in zip("XYZ", pos))
        if kind == "G0":
            if dest[2] < 0 or (pos[2] < 0 and pos[:2] != dest[:2]):
                raise ValueError("rapid below stock")
            pos = dest
            continue
        points = (dest,) if kind == "G1" else arc_points(pos, dest, values, -1 if kind == "G2" else 1)
        for end in points:
            if min(pos[2], end[2]) <= 0:
                segments.append((pos, end))
            pos = end
    return segments


def check_material(key, segments, points=None):
    """Fail a missing operation or a cutter crossing any reviewed material witness."""
    if not segments or min(min(a[2], b[2]) for a, b in segments) > -12 + 0.000002:
        raise ValueError(f"{key} missing full-depth outside profile")
    for x, y, z in WITNESSES[key] if points is None else points:
        if point_clearance(segments, x, y, z) < -0.001:
            raise ValueError(f"{key} gouge at {(x, y, z)}")


# Native R12 external_residuals.csv, material still present at Z = -6 mm.
RESIDUALS = {
    "08C-02": (366.1802197, 46.0688636),
    "08B-01": (211.5984255, 1082.9669429),
    "05B-01": (210.3799081, 346.6254973),
    "02A-04": (59.5615003, 1256.9402611),
    "02D-03": (297.0142614, 610.9775007),
    "05B-04": (326.1603769, 1276.1192613),
}


def point_clearance(segments, x, y, z):
    minimum = math.inf
    for a, b in segments:
        if min(a[2], b[2]) > z:
            continue
        if a[2] > b[2]:
            a, b = b, a
        dx, dy = b[0] - a[0], b[1] - a[1]
        extent = 1 if b[2] <= z else (z - a[2]) / (b[2] - a[2])
        fraction = ((x - a[0]) * dx + (y - a[1]) * dy) / max(1e-30, dx * dx + dy * dy)
        t = max(0, min(extent, fraction))
        minimum = min(minimum, math.hypot(x - a[0] - t * dx, y - a[1] - t * dy))
    return minimum - RADIUS


def same_brep(before, after):
    """The R12 audit's fast path for numerical drift on re-solving a linked clone."""
    if before == after:
        return True
    try:
        for saved, solved in zip(before.splitlines(), after.splitlines(), strict=True):
            if saved == solved:
                continue
            for a, b in zip(saved.split(), solved.split(), strict=True):
                if a != b and not abs(float(a) - float(b)) <= 1e-9:
                    return False
    except ValueError:
        return False
    return True


def arc_motion_bound(start1, start2, line1, line2):
    """Bound XY motion difference over the whole minor arc when only I/J differ."""
    import cmath

    def fields(line):
        op, *words = line.split()
        values = {word[0]: float(word[1:]) for word in words}
        if len(values) != len(words) or not all(map(math.isfinite, values.values())):
            raise ValueError('Invalid arc parameters')
        return op, values

    if not start1 or not start2:
        return math.inf
    _, a = fields(start1)
    _, b = fields(start2)
    op, left = fields(line1)
    after, right = fields(line2)
    if (op not in ("G2", "G3") or op != after or not set("XYZ") <= a.keys()
            or any(a[k] != b.get(k) for k in "XYZ")
            or not set("XYIJ") <= left.keys() or left.keys() != right.keys()
            or any(left[k] != right[k] for k in left.keys() - {"I", "J"})
            or left.get("K", 0)):
        return math.inf
    start = complex(a["X"], a["Y"])
    stop = complex(left["X"], left["Y"])
    c, d = (complex(p["I"], p["J"]) for p in (left, right))
    angles = []
    sense = 1 if op == "G3" else -1
    for offset in (c, d):
        end_ray = stop - start - offset
        if not offset or abs(abs(end_ray) - abs(offset)) > 0.00001:
            return math.inf
        angle = cmath.phase(end_ray / -offset)
        if not 0 < sense * angle < math.pi / 2:
            return math.inf
        angles.append(angle)
    u, v = angles
    # q(t) = start + c*(1-exp(i*u*t)). The second derivative difference
    # is bounded using |exp(i*u*t)-exp(i*v*t)| <= |u-v| for t in [0,1].
    second = abs(c*u*u - d*v*v) + min(abs(c)*u*u, abs(d)*v*v) * abs(u-v)
    endpoint = abs(c*(1-cmath.exp(1j*u)) - d*(1-cmath.exp(1j*v)))
    rounding = 64 * math.ulp(max(abs(c), abs(d), abs(start), abs(stop)))
    # Linear interpolation error on [0,1] is at most max |q''| / 8.
    return endpoint + second / 8 + rounding
