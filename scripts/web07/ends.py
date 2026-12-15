"""Adapt the Web 07 pattern to the four tight A-side ends in native assembly space."""

import Part
from curves.accept import former, web
from curves.model import prism
from r14.plan import require
from s1.model import UP, R, V, bore, clean

# Existing first socket is the datum. Opposite shoulder and screw are set
# independently at each layer to clear lap roots, riser feet and the mating cheek.
STATIONS = {
    "C1A06": (10, 36, 36),
    "C2A10": (10, 36, 36),
    "C2A08": (10, 40, 56),
    "C3A05": (12, 51.2001, 48),
}


def _opening(rail, z):
    face = max(
        (
            f
            for f in rail.Faces
            if f.BoundBox.ZLength < 1e-6 and abs(f.CenterOfMass.z - z) < 1e-6
        ),
        key=lambda f: f.Area,
    )
    inside = max(
        (w for w in face.Wires if not w.isSame(face.OuterWire)), key=lambda w: w.Length
    )
    return Part.Face(inside).extrude(UP * 12)


def _land(rail, key, point, z):
    # Work on the inner loop only. The swept glue edge, existing sockets
    # and all independent openings stay on the source solid.
    if z == 1350 and key in ("C2A08", "C3A05"):
        return rail
    if key == "C2A08":
        # The opening meets the long side strip here. Return into the strip
        # at d60, before the riser begins at d61.607.
        outline = [(-5, -12), (56, -12), (56, 12), (-5, 51)]
    elif key == "C3A05":
        # Round the end of the triangular opening clear of the new pilot.
        outline = [(-24, -12), (50, -12), (50, 16), (-24, 16)]
    else:
        width = 54 if z == 1438 else 130
        outline = [(-20, -width), (52, -12), (52, 12), (-20, width)]
    void = _opening(rail, z)
    chain = [point(d, t, z - 1) for d, t in outline]
    trimmed = clean(void.cut(prism(chain, 14), 1e-6), key + " opening")
    sides = [Part.makeLine(a, b) for a, b in zip(chain, chain[1:] + chain[:1])]
    corners = [
        edge
        for edge in trimmed.Edges
        if abs(edge.BoundBox.ZLength - 12) < 1e-6
        and min(
            side.distToShape(Part.Vertex(edge.BoundBox.Center - UP * 7))[0]
            for side in sides
        )
        < 1e-5
    ]
    require(
        len(corners) == {"C3A05": 2, "C2A08": 3}.get(key, 4),
        f"{key} R4 corners {z} {len(corners)}",
    )
    rounded = clean(trimmed.makeFillet(4, corners), key + " R4")
    pad = clean(void.cut(rounded, 1e-6), key + " shoulder")
    return clean(rail.fuse(pad, 1e-6), key + " full former")


def _socket(rail, at, z):
    faces = [
        f
        for f in rail.Faces
        if f.BoundBox.ZLength < 1e-6 and abs(f.CenterOfMass.z - z) < 1e-6
    ]
    (w,) = [
        w
        for f in faces
        for w in f.Wires
        if (w.BoundBox.Center - at).Length < 1e-4 and w.Length < 65
    ]
    return Part.Face(w).extrude(UP * 14)


def _joint(rail, member, key, upper):
    z, sign = (1438, -1) if upper else (1350, 1)
    a, high, low = STATIONS[key]
    b = high if upper else low
    sense = 1 if key == "C3A05" else -1
    box = member.BoundBox
    edge = box.XMin if sense == 1 else box.XMax

    def point(d, t, h):
        return V(edge + sense * d, box.Center.y + t, h)

    def block(lo, hi):
        return prism(
            [
                point(d, t, z - int(sign > 0))
                for d, t in ((lo, -7), (hi, -7), (hi, 7), (lo, 7))
            ],
            13,
        )

    rail = _land(rail, key, point, z)
    # C3A05 already has its 10 mm far upper tongue against the cheek.
    # Use that keeper and seat the screw exactly between the native centres.
    if key == "C3A05" and upper:
        (far,) = [
            f
            for f in member.Faces
            if f.BoundBox.ZLength < 1e-6
            and abs(f.CenterOfMass.z - 1450) < 1e-6
            and f.CenterOfMass.x > edge + 40
        ]
        b = far.CenterOfMass.x - edge
    else:
        socket = _socket(rail, point(a, 0, z), z)
        socket.translate(V(sense * (b - a), 0, -1))
        require(
            abs(socket.common(rail).Volume - socket.Volume * 12 / 14) < 1e-4,
            "Socket land " + key,
        )
        rail = rail.cut(socket, 1e-6)
        # Cut the replacement rebate without touching either end of a lap.
        # At the split there is already a deep full rebate on the lower face.
        reliefs = [a + 6 + R, b - 6 - R, b + 6 + R]
        if key in ("C1A06", "C2A10") or (key == "C2A08" and upper):
            stop = 60.15 if key == "C2A08" else b + 16.15
            member = member.cut(block(a + 6, stop), 1e-6)
            reliefs.append(stop - R)
        # Restore full stock at the proposed finger on a fresh blank, including
        # C2A08 where the old stock has only a partial upper return.
        tab = prism(
            [
                point(d, t, z)
                for d, t in [(b - 6, -6), (b + 6, -6), (b + 6, 6), (b - 6, 6)]
            ],
            12,
        )
        member = clean(member.fuse(tab, 1e-6), key + " finger")
        for centre in reliefs:
            member = member.cut(
                Part.makeCylinder(
                    R, 16, point(centre, -8, 1438 if upper else 1362), V(0, 1, 0)
                ),
                1e-6,
            )
    p = point((a + b) / 2, 0, z)
    seat, pilot = bore(p.x, p.y, z, sign)
    return clean(rail.cut(seat, 1e-6), key + " former"), clean(
        member.cut(pilot, 1e-6), key + " web"
    )


def apply(doc):
    for key in STATIONS:
        obj = doc.getObject(web(key))
        member = obj.Shape.copy()
        for layer in ("Upper", "Lower"):
            plate = doc.getObject(former(key[:3], layer))
            rail, member = _joint(plate.Shape.copy(), member, key, layer == "Upper")
            plate.Shape = rail
        obj.Shape = member
        print("Paired", key, flush=True)
    doc.recompute()
