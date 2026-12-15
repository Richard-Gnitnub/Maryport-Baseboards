"""Corner joint stations. Dimensions in assembly mm, measured from the S1 parent."""

# The retained single finger fixes each front datum. Register the added finger
# beyond the *lower* stock rebate, which is deeper than the upper rebate.
# part, web end, transverse centre, outward direction, first/second centre
STATIONS = {
    "C1A07": ("05D-09", 543.900054, 2450, (1, 0), 10, 56),
    "C1A08": ("03D-06", 538.026175, 2672.5, (1, 0), 10, 56),
    "C2A09": ("03D-07", 537.238876, 890, (1, 0), 10, 56),
    "C2B03": ("02A-03", 608.944398, 667.5, (0, 1), 11, 76),
    "C3A01": ("02C-10", 447.868712, 2000, (0, 1), 10, 56),
    "C3B06": ("02C-09", 2302.130128, 750, (-1, 0), 10, 56),
}


# Three feet overlap the standard upper land. Bring the upper finger
# forward so the entire foot remains on uninterrupted web stock.
UPPER = {"C1A07": 46, "C2A09": 36, "C2B03": 54}


def arrangement(key, upper=False):
    part, end, transverse, (dx, dy), a, b = STATIONS[key]

    if upper:
        b = UPPER.get(key, b)

    def point(inset):
        return (end - dx * inset, transverse) if dx else (transverse, end - dy * inset)

    return {
        "part": part,
        "web": "Module_" + key[:3] + "Web" + key[3:] + "_1",
        "front": point(a),
        "seat": point((a + b) / 2),
        "finger": point(b),
        "start": point(b + 16),
    }


PAIRS = {k: arrangement(k) for k in STATIONS}


def pairs(upper):
    return {k: arrangement(k, True) for k in STATIONS} if upper else PAIRS
