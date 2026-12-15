"""Independent Web 07 acceptance schedule. Dimensions in mm from each curved tip."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARENT = "a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287"
MODEL = ROOT / "sources/Web07/Curves_Assembly.FCStd"
# Each tuple is (front, screw, rear). Existing pairs keep all protected stations.
# The C3A05 rear upper position is measured on the pre-existing 10 mm cheek tongue.
# None on C3B02 explicitly forbids the front socket on that face.
TARGETS = {
    "C1A06": ((10, 23, 36), (10, 23, 36)),
    "C1A07": ((10, 28, 46), (10, 33, 56)),
    "C1A08": ((10, 33, 56), (10, 33, 56)),
    "C1B03": ((29.5, 42.5, 55.5), (29.5, 52.5, 75.5)),
    "C1B09": ((42, 60, 78), (42, 65, 88)),
    "C2A08": ((10, 25, 40), (10, 33, 56)),
    "C2A09": ((10, 23, 36), (10, 33, 56)),
    "C2A10": ((10, 23, 36), (10, 23, 36)),
    "C2B03": ((11, 32.5, 54), (11, 43.5, 76)),
    "C2B04": ((30, 43, 56), (30, 53, 76)),
    "C2B07": ((19.5, 37.5, 55.5), (19.5, 50.5, 81.5)),
    "C3A01": ((10, 33, 56), (10, 33, 56)),
    "C3A05": ((12, 31.60005, 51.2001), (12, 30, 48)),
    "C3B02": ((None, 28, 46), (None, 33, 56)),
    "C3B06": ((10, 33, 56), (10, 33, 56)),
}
LAYERS = ("Upper", "Lower")
AFFECTED = {
    "Module_" + m + layer + "Former"
    for m in ("C1A", "C1B", "C2A", "C2B", "C3A", "C3B")
    for layer in LAYERS
}
AFFECTED.update(
    "Module_" + k[:3] + "Web" + k[3:] + "_1"
    for k in [
        "C1A06",
        "C1B03",
        "C1B09",
        "C2A08",
        "C2A10",
        "C2B04",
        "C2B07",
        "C3A05",
        "C3B02",
        "C3B04",
        "C3B05",
    ]
)
AFFECTED.add("Module_C3BPerimeter03_1")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def check_stations(rows):
    expected = {
        key + layer: values
        for key, layers in TARGETS.items()
        for layer, values in zip(LAYERS, layers, strict=True)
    }
    need(set(rows) == set(expected) and len(rows) == 30, "Missing web layer")
    for name, (a, m, b) in expected.items():
        row = rows[name]
        need(abs(row["screw"] - m) < 1e-4, "Screw station " + name)
        wanted = [b] if a is None else [a, b]
        for feature in ("fingers", "sockets"):
            seen = row[feature]
            need(
                len(seen) == len(wanted)
                and all(abs(q - v) < 1e-4 for q, v in zip(seen, wanted)),
                feature + " " + name,
            )
        need(1.95 <= row["setback"] <= 2.05, "Setback " + name)
        need(row["access"] == "PASS", "Driver " + name)


# Identity of the separately saved review artefact. Geometry limits above are
# independent of the ZIP. A fresh rebuild must still match every shape.
CANDIDATE = "9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6"
