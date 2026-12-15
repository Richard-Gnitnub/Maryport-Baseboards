"""Keep the straight wall joints and the original contact faces at both collar packers."""

import Part
from flush.model import restore
from r14.plan import require
from s1.model import V, clean

# Slabs in the assembly frame. Each cut is inside both straight face boundaries.
# The two collar supports retain the offset bridge, packer and wing pilot seats.
WALLS = {
    "Module_C1APerimeter04_1": ("09D-02", "Y", 2048, 2098),
    "Module_C1BPerimeter04_1": ("01D-05", "X", 769, 1335),
    "Module_C2APerimeter01_1": ("02D-02", "Y", 1242, 1292),
    "Module_C2BPerimeter01_1": ("09C-01", "X", 1065, 1335),
    "Module_C3APerimeter01_1": ("06D-05", "X", 1750, 1905),
    "Module_C3BPerimeter01_1": ("07D-04", "Y", 844, 1000),
}
CHEEKS = {
    "Module_C1AJoinC1_S1_1": ("06D-09", 2005, 2017),
    "Module_C2AJoinS1_C2_1": ("06D-10", 1335, 1323),
}


def assemble(doc):
    """Trim only the six facings. Restore the obsolete angled cheek joints."""
    for name, (part, axis, lo, hi) in WALLS.items():
        obj = doc.getObject(name)
        old = obj.Shape.copy()
        if axis == "X":
            tool = Part.makeBox(hi - lo, 3500, 102, V(lo, -1, 1349))
        else:
            tool = Part.makeBox(3000, hi - lo, 102, V(-1, lo, 1349))
        shape = clean(old.common(tool, 1e-6), part)
        b = shape.BoundBox
        require(
            abs(getattr(b, axis + "Length") - (hi - lo)) < 1e-5
            and abs(b.ZLength - 100) < 1e-5
            and shape.Volume < old.Volume,
            "Wall trim " + part,
        )
        obj.Shape = shape
        role = "local collar support" if hi - lo == 50 else "straight front wall"
        obj.Role = role.capitalize()
        obj.Label = f"{part} · {name[7:10]} {role}"
    for name, (part, outer, inner) in CHEEKS.items():
        obj = doc.getObject(name)
        shape, _ = restore(obj.Shape.copy(), outer, inner)
        require(shape.Volume > obj.Shape.Volume, "Missing cheek restoration " + part)
        obj.Shape = shape
        obj.Label = f"{part} · {name[7:10]} mating cheek"
    doc.recompute()
