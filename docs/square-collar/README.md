# Maryport leg collars · item 4

[Compare both types](01-Collar-types.svg) · [Exploded view and clearances](02-Square-collar-exploded.svg) · [C1-03 measurements](supported.json) · [Curved corner probes](probes.json)

**For review only.** Keep the two-jaw L collar where two straight walls support the leg. At the two curved corners below, a square sleeve encloses all four leg faces and fixes to the underside of the upper former. The leg itself still seats directly on the former. This proposal supersedes the open flanged concept at those corners. The retained CAD, viewer and CAM still include the original supports.

| Module | Leg and collar | Upper A | Lower B | Keep cheek | Proposed removal with packer |
| --- | --- | --- | --- | --- | --- |
| C1A | C1-02 | 04A-01 | 03A-01 | 06D-09 | 09D-02 |
| C2A | C2-04 | 06A-01 | 05A-01 | 06D-10 | 02D-02 |

## Margins at the cheek

The [approved 40 mm minimum and 50 mm target](../PARALLEL_WEBS.md) apply to facing edges of parallel webs and mating panels with a positive common span. Web 02 ends perpendicular to the cheek at each of these locations. Neither web nor cheek moves. There is no approved numerical collar margin.

The available depth is 70.25 mm. A proposed 66 mm square flange leaves 4.25 mm to share. A first trial left 1 mm to the cheek and 3.25 mm to the web. The drawings move the assembly another millimetre from the cheek. This gives **2 mm to the cheek and 2.25 mm to Web 02**. These nominal gaps apply to this proposal only. The nearest flange screw centre is 7 mm from the cheek. The centred leg face clears the cheek by 15 mm and its lower opening by 14.4 mm.

## Proposed interfaces

- The 40 × 40 mm slotted leg moves 2.9 mm inboard and 14.9 mm away from the cheek. Use local depth increasing towards positive Y on C1A and negative Y on C2A. Local origins are (421.128073, 2017) and (421.128045, 1323) mm. The new centre (47, 35) gives assembly centres (468.128073, 2052) and (468.128045, 1288) mm.
- A 48.4 mm square body with a 40.4 mm through bore has four 4 mm walls. The bore continues through the flange. The body runs from Z 1362 to 1434 and the flange from 1434 to 1438 mm. The nominal 76 mm stack fills the gap between A and B. Check height tolerance and direct leg bearing before acceptance.
- Retain four Ø6.2 mm leg fixing paths, two per accessible face at Z 1382 and 1412 mm. The sleeve wall is 4 mm thick compared with the existing 10 mm jaw. Verify bolt length, head seating, slot nut engagement and local strength with actual hardware. The L reference at C1-03 stays unchanged.
- Replace the open notch in B with a closed 41.2 mm square opening. The moved leg intersects the existing B by about 5,510 mm³ per corner. The centred leg has 0.2 mm clearance per face inside the sleeve and 0.6 mm at B. Pulling it against two adjacent walls would reduce the corresponding lower gaps to 0.4 mm before tolerance. Check tool relief at all four corners.
- Fit the flange from below before fitting B. Four proposed Ø3.2 mm holes on a 56 mm square align with trial Ø2 × 9 mm blind pilots in A. Local stations use X 19 and 75 with depths 7 and 63 mm. The 12 mm former retains 3 mm over each pilot. B blocks all four mounting axes once fitted. Slide the leg up through B and the sleeve, seat it on A, then secure the leg through the two accessible faces.
- Retire the curved support, packer, old collar wings and associated fixing paths at each site. Retain unrelated cheek fixings and web sockets. Restore the outside stock of both former layers over the 50 mm interruption between local depths 31 and 81 mm. Match the actual tangents at each site with a cubic. The wider western curve remains a separate decision. No revised machining setup exists.

## Evidence and limits

The drawings use the [item 3a assembly](../../sources/ParallelWeb/Curves_Assembly.FCStd) from commit `24f86166169e90814558cefb0cfa879839ed8d20`, SHA-256 `d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17`. The independent [Web 07 sections](../collar-review/sections.json) have SHA-256 `a111c620c5ec3ec9719cf4a752bb35414deb35a8b77069fc865509bf790d111f`. The two registers identify the surveys, drawings and PNG proofs. The photograph establishes the wraparound form only. All new dimensions are proposals.

**PASS** for the drawing checks and local probes. The scripts reopen and recompute temporary copies. They measure the existing L collar and compare both curved corners with the earlier sections. They use temporary envelope solids and planar witnesses for the revised stock, screening the other 370 physical objects at each corner. The flange clears the restored glue edge by at least 2.019 mm. A Ø8 × 45 mm driver gauge clears the cheek by 3 mm, Web 02 by 3.25 mm and the sleeve by 1.374 mm at the tightest flange stations. The trial pilots lie inside A. The section omits the extrusion slots. Bearing areas in the probes are gross contact before reliefs and fixing holes.

**NOT RUN** for revised full CAD, actual fasteners, material and strength, tolerance stack, physical assembly, service access, CAM and simulation. **BLOCKED** for manufacture. Owner review is required before changing the assembly. Integration would require a fresh survey of all joints, routes, openings and fixing schedules, including the redundant cheek pilots.

## Reproduce

Use the [drawing standard](../drawing-standard/README.md) with Node 22, playwright-core and Chromium 151.0.7922.34. Set u to FreeCAD 1.1.4's extracted usr directory with OCCT 7.8.1. Run from the repository root.

```bash
set -e
out=$(mktemp -d)
d=docs/square-collar
for pair in measure:probes measure_l:supported; do
  HOME="$out" LD_LIBRARY_PATH="$u/lib" PYTHONPATH="$u/lib" "$u/bin/python" -B "$d/${pair%:*}.py" "$out/${pair#*:}.json"
  cmp "$d/${pair#*:}.json" "$out/${pair#*:}.json"
done
node "$d/draw.cjs" "$out/proof"
for s in 01-Collar-types 02-Square-collar-exploded; do
  node docs/drawing-standard/render.cjs "$out/proof/$s.svg"
  python3 -B docs/drawing-standard/check.py "$out/proof/$s.svg"
  for ext in svg png json; do cmp "$d/$s.$ext" "$out/proof/$s.$ext"; done
done
python3 -B -m unittest discover -s tests -p test_square_collar.py
python3 -B scripts/project_checks.py test --report "$out/unit.json"
```
