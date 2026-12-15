# Curved support replacement · collar trial

[Exploded sheet](C1A-collar.svg) · [PNG proof](C1A-collar.png) · [Register](C1A-collar.json) · [Native survey](sections.json)

The decision is whether to replace the two short curved supports and tapered packers with a flange integral to each leg collar. The reference photograph suggests the end flange and the pair of leg fixings on one face. All dimensions below come from Web 07 or from this proposal. No dimensions or material properties were inferred from the photograph.

## Scope

| Location | Leg and collar | Upper / lower former | Cheek retained | Support proposed for removal |
| --- | --- | --- | --- | --- |
| C1A | C1-02 | 04A-01 / 03A-01 | 06D-09 | 09D-02 |
| C2A | C2-04 | 06A-01 / 05A-01 | 06D-10 | 02D-02 |

The drawing uses C1A. Mirror the local collar arrangement at C2A and retain the measured curve of each corner. Leave all other collars and straight front walls in place. Retire each outer wing, its tapered packing, its three fixing paths and the old support's top and bottom fixings. Restore continuous outer stock across each 50 mm interruption on both layers. The sheet connects the original tangencies with a trial cubic confined to that interval. The wider west edge review remains separate.

## Measured interfaces and proposed dimensions

- The existing 70 × 70 × 72 mm open collar bears on B at Z 1362 and ends at Z 1434. The slotted 40 × 40 mm leg bears directly on A at Z 1438. Preserve the 41.2 mm open notch in B, the two perpendicular 10 mm jaws, all four Ø6.2 mm leg holes at Z 1382 and 1412, and the three Ø3.2 mm cheek holes at Z 1376, 1394 and 1412.
- The trial L flange is 70 × 68 × 4 mm. It fills the existing gap and leaves the leg tip uncovered. Relieve the flange 0.5 mm from both adjacent leg faces. Keep the existing curved rib and cheek wing. Remove the return beyond local X 53 and depth 50.1 mm where the outer wing stood. The flange ends 2.25 mm before Web 02 at each corner. These are nominal dimensions. There is no tolerance allowance in the 4 mm vertical stack.
- In the plan, local X increases right. Depth runs away from the cheek, towards positive Y on C1A and negative Y on C2A. The local origins are (421.128073, 2017) and (421.128045, 1323) mm. The two proposed Ø3.2 mm clearance holes are at local (9, 59) and (61, 59) mm. Section X–X passes through the latter. Trial Ø2 × 9 mm blind pilots leave 3 mm of the 12 mm upper former. Screw length, head, thread, material and method of making the collar remain open.
- Fit from below before closing B. A diagnostic Ø8 × 45 mm driver cylinder at each axis clears the trimmed collar by 3.829 and 4.000 mm respectively on both modules. Both pilot volumes lie inside A. B occupies both access axes after assembly. The driver probe covers only the retained collar. Check the complete build order and service access with actual hardware and tools.

## Evidence and limits

The survey reopens a temporary copy of the Web 07 assembly from commit `1d5e5c12efc9376e290dd06d07bfe1256a75db65`, SHA-256 `9e528e5b72dbdc5eb739c6a401fdc1db372072971d0d60ce934835b10246dbe6`. It measures both corners, records sections and probes the two trial stations without saving CAD. The same survey must reproduce both local interfaces on the [integrated item 3a assembly](../../sources/ParallelWeb/Curves_Assembly.FCStd) at `24f86166169e90814558cefb0cfa879839ed8d20`, SHA-256 `d846febc4a678170df83048b88ce34d7991b760e0be22118bd397a59a5720d17`. The CAD stamp identifies the independent Web 07 reference. The drawing uses measured profiles, a cropped extrusion and a simplified section without T slots. P and L share the C1-02 station number. The register names their distinct native objects.

**PASS** for the source probes, drawing checks and negative controls. **NOT RUN** for revised native assembly fit, interference, tolerance stack, fastener engagement, strength, service access, CAM, simulation and physical testing. **BLOCKED** for manufacture. The CAD, drilling jobs and viewer retain the original supports. No new setup is assigned. Integration would require revised upper and lower former profiles, two underside pilots per upper former, the adapted collar parts and a full audit of removed fixing operations and schedules.

## Reproduction

Use FreeCAD 1.1.4 with OCCT 7.8.1. Set `u` to its extracted usr directory. Use Node 22, playwright-core and Chromium 151.0.7922.34 as in the [drawing standard](../drawing-standard/README.md). Run from the repository root.

```bash
set -e
out=$(mktemp -d)
d=docs/collar-review
s=C1A-collar
HOME="$out" LD_LIBRARY_PATH="$u/lib" PYTHONPATH="$u/lib" "$u/bin/python" -B "$d/measure.py" "$out/sections.json"
cmp "$d/sections.json" "$out/sections.json"
node "$d/draw.cjs" "$out/proof"
node docs/drawing-standard/render.cjs "$out/proof/$s.svg"
python3 -B docs/drawing-standard/check.py "$out/proof/$s.svg"
for ext in svg png json; do cmp "$d/$s.$ext" "$out/proof/$s.$ext"; done
python3 -B -m unittest discover -s tests -p test_collar_review.py
```
