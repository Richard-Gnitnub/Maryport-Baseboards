"""Recheck every parallel web-to-panel gap against item 5 native geometry."""

from parallel_web import spacing


def measure(doc):
    profiles = {
        name: spacing._measure(name, obj.Shape)
        for name, obj in spacing._objects(doc).items()
    }
    gaps = {}
    for web in spacing.WEBS:
        for panel in (*spacing.CHEEKS, *spacing.SEAMS):
            gap = spacing.gap(profiles[web], profiles[panel])
            if gap is not None:
                spacing.grade(gap)
                gaps[web + " / " + panel] = gap
    return gaps


def check(base_doc, doc):
    """Use actual overlap lengths. The old reference bounds predate item 6."""
    old, new = measure(base_doc), measure(doc)
    if len(old) != 204 or old.keys() != new.keys():
        raise ValueError("Parallel pair inventory")
    for pair, mm in old.items():
        if abs(new[pair] - mm) >= spacing.EPS:
            raise ValueError("Parallel clearance changed " + pair)
    return {
        "parallel_pairs": len(new),
        "minimum_mm": round(min(new.values()), 6),
        "below_target_mm": {
            k: round(v, 6)
            for k, v in new.items()
            if spacing.grade(round(v, 6)) == "below target"
        },
    }
