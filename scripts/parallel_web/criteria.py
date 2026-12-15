"""Independent acceptance measurements for MP-GEO-002. Millimetres in assembly space."""

from math import isfinite

from web07.limits import need

PARTS = {
    "Module_C2A" + k
    for k in (
        "Web08_1",
        "Web01_1",
        "Web02_1",
        "UpperFormer",
        "LowerFormer",
        "Perimeter03_1",
    )
}
# Approved tip, retained pitches and fixed rear and riser references. The 10 mm
# intermediate tabs and three bores retain the Web 07 parent X coordinates.
EXPECTED = {
    "tip": [601.027027, 702.623312],
    "cheek_gap": [50.0],
    "corner_web_tip": [667.5, 608.944398],
    "rear": [702.623312, 1426.75],
    "crossings": [222.5, 445.0],
    "tab_x": [240.6176, 397.0853],
    "wire_x": [170.0, 287.5, 333.128],
    "upper_x": [591.027027, 576.027027, 561.027027],
    "lower_x": [591.027027, 568.027027, 545.027027],
}


def accept(row):
    need(set(row) == set(EXPECTED), "Incomplete parallel joint")
    for key, wanted in EXPECTED.items():
        seen = row[key]
        need(
            len(seen) == len(wanted)
            and all(
                isfinite(x) and abs(x - y) < 1e-4
                for x, y in zip(seen, wanted, strict=True)
            ),
            "Parallel joint " + key,
        )
