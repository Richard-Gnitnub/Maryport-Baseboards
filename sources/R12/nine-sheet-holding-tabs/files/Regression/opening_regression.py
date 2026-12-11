"""Verify cleared source-derived apertures and retained internal waste."""

from geometry import Geometry, line, point, polygon
from opening_plan import operation_names


# Covers approved DXF chord error, CAM approximation and replay tessellation.
XY_REPLAY_TOLERANCE = .065
AREA_RESIDUAL_TOLERANCE = .50
TAB_HEIGHT_MM = 2.
TAB_WIDTH_MM = 8.


def require(condition, message):
    if not condition:
        raise ValueError(message)


def internal_operations(openings, ordered):
    positions = {op.name: (i, op) for i, op in enumerate(ordered)}
    authorised = {}
    for opening in openings:
        inner, outer = operation_names(opening)
        identifier = opening["opening_id"]
        require(outer in positions, f"{identifier}: owning outside profile missing.")
        require(inner in positions,
                f"{identifier}: approved {opening['area_mm2']:.1f} mm² through-opening has "
                "no active inside cut. Outside profiling leaves a filled centre.")
        inner_index, operation = positions[inner]
        require(inner_index < positions[outer][0],
                f"{identifier}: inside cut must precede its owning outside profile.")
        require(operation.base not in positions,
                f"{identifier}: an untagged inside base path is active beside its tabbed path.")
        authorised[inner] = operation
    actual = {op.name for op in ordered if op.name.startswith("Inner")}
    require(actual == set(authorised), "Active inside cuts do not match the approved opening inventory.")
    return authorised


def verify_openings(openings, after, operations, stock, retained, corner, cache, fixture_removal):
    outer = {op.name: op for op in after}
    results = []
    under_stock = {}
    for spec in openings:
        inner_name, outer_name = operation_names(spec)
        inner = operations[inner_name]
        identifier = spec["opening_id"]
        target = polygon(spec["native_boundary"])
        require(target.valid and abs(target.area - spec["area_mm2"]) < .1,
                f"{identifier}: approved opening area or polygon was altered.")
        require(inner.tool and inner.tabs and abs(inner.tab_height - TAB_HEIGHT_MM) <= .001
                and abs(inner.tab_width - TAB_WIDTH_MM) <= .001,
                f"{identifier}: missing or incorrect internal holding tabs.")
        require(len(inner.tabs) >= 3 and abs(inner.minimum_z + stock.thickness) < .025,
                f"{identifier}: internal cut needs three or more tabs and full stock depth.")
        radius = inner.tool.diameter / 2
        centres = target.buffer(-radius, quadrants=32)
        require(not centres.empty and centres.type_id == 3,
                f"{identifier}: given cutter cannot follow a single closed internal contour.")
        centreline = line(centres.exterior.coords)
        reachable = centres.buffer(radius, quadrants=32)
        core = centres.buffer(-(radius + XY_REPLAY_TOLERANCE), quadrants=32)
        wall = centreline.buffer(radius, quadrants=32)
        require(not core.empty, f"{identifier}: no retained waste core expected.")
        witnesses = [point(xyz[:2]) for xyz in inner.tabs]
        require(all(centreline.distance(p) <= XY_REPLAY_TOLERANCE for p in witnesses),
                f"{identifier}: an internal tab is off the approved tool centreline.")
        keeper = max((p for p in retained.difference(cache(outer[outer_name], -.06)).parts()
                      if not p.contains(corner)), key=lambda p: p.area, default=None)
        require(keeper is not None and keeper.contains(target),
                f"{identifier}: intended opening is not enclosed by its own outside profile.")

        z_below_bridge = -stock.thickness + TAB_HEIGHT_MM - .06
        z_above_bridge = z_below_bridge + .12
        z_bottom = -stock.thickness + .02
        tab_allowance = Geometry.union(
            [p.buffer(TAB_WIDTH_MM / 2 + 2 * radius + .8) for p in witnesses])
        under = cache(inner, z_below_bridge)
        allowed_void = target.buffer(XY_REPLAY_TOLERANCE)
        layer_results = []
        for depth in (-.06, -stock.thickness / 2, z_above_bridge, z_bottom):
            cut = cache(inner, depth)
            missing = wall.difference(cut.buffer(XY_REPLAY_TOLERANCE))
            if depth == z_bottom:
                missing = missing.difference(tab_allowance)
            overcut = cut.difference(allowed_void).area
            require(missing.area < AREA_RESIDUAL_TOLERANCE,
                    f"{identifier}: {missing.area:.3f} mm² of approved wall remains at Z{depth:g}.")
            require(overcut < AREA_RESIDUAL_TOLERANCE,
                    f"{identifier}: {overcut:.3f} mm² of retained plywood is overcut at Z{depth:g}.")
            layer_results.append({"z_mm": round(depth, 5),
                                  "uncut_wall_after_tolerance_mm2": round(missing.area, 5),
                                  "cut_outside_approved_opening_mm2": round(overcut, 5)})
        above = cache(inner, z_above_bridge)
        require(all(above.contains(p) and under.distance(p) > 1.50 for p in witnesses),
                f"{identifier}: an inner tab obstructs the upper cut or has no waste bridge below.")

        # At the upper layer, the enclosing inner kerf must isolate a waste slug
        # wholly within this aperture. At the bridge layer it must stay attached
        # when all the other jobs on the blank have also machined.
        top_cut = cache(inner, -.06)
        slug = max(retained.difference(top_cut).parts(),
                   key=lambda p: p.intersection(core).area)
        require(not slug.contains(corner)
                and slug.difference(allowed_void).area < AREA_RESIDUAL_TOLERANCE
                and slug.intersection(core).area / core.area > .995,
                f"{identifier}: internal cut did not isolate the intended waste core at the top.")
        if z_below_bridge not in under_stock:
            combined = Geometry.union([cache(op, z_below_bridge) for op in after]
                                      + [fixture_removal(z_below_bridge)])
            anchored = next((p for p in retained.difference(combined).parts()
                             if p.contains(corner)), None)
            require(anchored is not None, "No stock margin remains beneath the internal tabs.")
            under_stock[z_below_bridge] = (combined, anchored)
        combined, anchored = under_stock[z_below_bridge]
        attachment = anchored.intersection(core).area / core.area
        require(attachment > .995 and all(combined.distance(p) > .03 for p in witnesses),
                f"{identifier}: waste or its tabs became detached during machining.")
        released = Geometry.union([slug, top_cut]).intersection(reachable).area / reachable.area
        require(released > .995, f"{identifier}: virtually released aperture is incomplete.")
        results.append({"opening_id": identifier, "part_id": spec["part_id"], "operation": inner_name,
                        "outer_operation": outer_name, "approved_area_mm2": round(target.area, 5),
                        "cutter_unreachable_corners_mm2": round(target.area - reachable.area, 5),
                        "virtual_release_fraction_of_cutter_reachable_area": round(released, 7),
                        "waste_core_fraction_connected_below_tabs": round(attachment, 7),
                        "internal_tabs": len(witnesses), "wall_layers": layer_results})
    return results
