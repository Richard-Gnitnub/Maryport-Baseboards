# Maryport · Curved web ends

These three drawings record a design review. Only sheet 01 represents the existing joint. Sheets 02 and 03 show proposed changes to local sections. The assembly, CAM, viewer and existing acceptance limits are unchanged. No option has manufacturing approval.

| Drawing | Decision |
|---|---|
| [01 · C1A Web 07](01-C1A-07-exploded.svg) | Use the substantial shoulder with R4 transitions, two flush fingers and one centred fixing on each face as the common detail. |
| [02 · C1B Webs 03 and 09](02-C1B-03-09-exploded.svg) | Keep the crossing and both original fingers. Join the two widened shoulders. Shorten the upper pitch on 03 to retain riser 10. |
| [03 · C3B Web 02](03-C3B-02-exploded.svg) | Compare a 2 mm axial trim against retaining the existing tip. A wider upper shoulder and replacement lower finger are needed either way. |

## Dimensions and datums

All dimensions are in millimetres. Each set lists the first finger centre, screw axis and second finger centre, measured inward along the web. A is upper and B is lower. The drawing keys identify local parts by sheet number. The native object name is recorded in [sections.json](sections.json). Each sheet has a matching JSON register and PNG proof. [study.json](study.json) keeps assembly-relative coordinates using the old tip throughout.

| End | Blank | Inward direction | A stations | B stations | A / B pitch |
|---|---|---|---|---|---|
| C1A 07 | 05D-09 | −X | 10 / 28 / 46 | 10 / 33 / 56 | 36 / 46 |
| C1B 03 | 01C-04 | +Y | 29.5 / 42.5 / 55.5 | 29.5 / 52.5 / 75.5 | 26 / 46 |
| C1B 09 | 03D-01 | −X | 42 / 60 / 78 | 42 / 65 / 88 | 36 / 46 |
| C3B 02, from old tip | 02A-02 | −Y | 12 / 30 / 48 | 12 / 35 / 58 | 36 / 46 |
| C3B 02, from trimmed tip | Same centres | −Y | 10 / 28 / 46 | 10 / 33 / 56 | 36 / 46 |

The 12 × 12 fingers fit nominal 12.2 × 12.2 relieved sockets. The outward seat is Ø6.2 × 90°, with a Ø3.5 through bore and a Ø2 pilot 14 deep including the point. Web 07 retains a 2.00 minimum trial setback. The upper rebate returns to full stock at 62.15 and the lower at 72.15. The extra 0.15 is a modelled clearance. These dimensions are not workshop tolerances. The drawing shows the lower former from above. Its countersink is on the underside.

### C1B crossing

Web 03 has its upper lap at 7.440–19.440 from the tip. The original finger covers 23.5–35.5. A direct copy would run the first finger into the lap and both screw axes into the existing finger. The original lower lap of Web 09 covers 18.566–30.566. Leave both laps in place. Retain the existing seats elsewhere.

Riser 10 starts approximately 74.533 from the end of Web 03. A 36 pitch from 29.5 puts the rear rebate at 81.65. A 26 pitch stops at 71.65. The proposed nominal margin is 2.88. The replacement shoulder occupies part of the former opening. Stock in the existing Web 09 lower finger envelope at 88 measures 0 of 1,728 mm³. Use a replacement blank in the design study. Check the return of the R4 shoulder and partial-width lower stock at that interface before fixing the rear rebate. The drawing crops the lower web at station 108, before the proposed return at 108.15. The Web 09 section cuts off the outboard continuation of both formers.

### C3B options

Moving the entire web sideways would affect risers 09 and 11, two half-laps and the rear joint. The option on sheet 03 keeps the web at X 2250 and moves only the tip from Y 619.770852 to Y 617.770852. The new minimum distance to the exposed edge is 3.083717 on both layers. The nearest point lies off the web axis. The proposed trim **fails** the existing digital band of 1.95–2.05. The orange edge in section shows the centreline intercept, not the minimum.

Retaining the current tip at 619.770852 keeps the existing 2.00 setback with the same proposed fixing centres and 12 to the first finger. Either option needs a new web blank. The proposed lower finger envelope contains 0 of 1,728 mm³ of original stock. Keep the broad lower former and cut its second socket. Retain the deep rebate behind that finger. Widen the upper land to contain the new seat and socket.

### Other curved ends

[Scope register](scope.json) tracks all 15 contacts on both layers. Six currently have pairs and nine have singles. The two drawings of proposed adaptations cover three of those nine. Six singles still need individual solutions. The following is a screening record. It does not authorise substitutions.

| End | Constraint under a direct copy |
|---|---|
| C1A 06 and C2A 10 | The second lower finger would reach station 62. The Web 02 laps start near 58.32. The upper rebates must clear risers 15 and 23. |
| C2A 08 | Both faces lack stock for full second fingers. Preserve riser 21. |
| C2B 04 and 07 | Resolve the crossing, narrow finger, lower pilot and riser 22 together. |
| C3A 05 | A lower second finger centred at 58 would extend to 64 on a web only 60.30 long. Keep the opposite cheek joint. |

The other five paired ends also require review before any global change. Retain S1, the straight interfaces, the angular return, the diamond operations, the existing wiring and all riser contacts. Review any necessary departures separately.

## Evidence and limits

The reviewed source is the [six-run drawing schedule](../CURVED_PERIMETERS.md) and the retained assembly at PR #13 head `e25b1e6ced734951a0a252bf26ff586f3662d58d`, tree `36c02f2af11f19f2abf940fbe3ae91cfff08fd83`. Its integration base is `5eec1bfe527984f0fd175ee16fd7cabebb0c392d`. The native SHA-256 is `a028fa95f42481efd988907dd3a778cc9986231a0b1b46e9ff85c13d371b6287`. The S1 parent SHA-256 is `eda3fc539f17581a3952e511191bf2dad13312b604f988772c940b17a15f00e1`.

[extract.py](extract.py) opens a temporary copy and checks the four web profiles and both former levels before and after recompute. It slices the formers at Z 1444 and 1356 and the webs 0.1 inside a broad face. Local coordinates follow the existing web axis and a transverse axis. Web height starts at Z 1350. Native measurements use the source solids and edge curves. The sections use 0.005 mm curve deflection and 0.003 mm planar simplification for illustration only. The projection uses enlarged vertical separation. Section views use different horizontal and vertical scales.

[geometry.cjs](geometry.cjs) preserves the source profiles on sheet 01. On the other sheets it sketches the two proposed inner boundaries, translates copies of the first socket, and draws schematic rebates with the original half-lap sections. New cutter reliefs at the web roots, hidden faces, fastener solids, surrounding structure and workholding are omitted. New shoulder returns, final clearances, access and machining still require native model checks. Only the present assembly has been reopened. No new native candidate exists.

### Reproduction

Use a clean checkout. Run the [input and regression checks](../ENGINEERING_CHECKS.md) before trusting project code. Use the project-pinned FreeCAD 1.1.4 runtime, OCCT 7.8.1 and its pinned Shapely 2.1.2 wheel. That wheel bundles GEOS 3.13.1 for clipping the drawing views. The separate GEOS 3.14 requirement for full regression remains unchanged. For drawing proofs use Node 22.23.2, playwright-core 1.66.0 and Chromium 151.0.7922.34 with Liberation Sans. Set NODE_PATH and CHROMIUM_PATH for this installation.

In the following commands RUNTIME is the directory containing the two digest-verified inputs. Work from the repository root. Compare all fresh output, without updating any reference.

```bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
out=$(mktemp -d)
python3 scripts/project_checks.py test --report "$out/unit.json"
mkdir "$out/runtime" "$out/render" "$out/home"
python3 -B - "$RUNTIME" "$out/runtime" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, 'scripts')
from run_assembly_regression import verified_runtime
verified_runtime(Path(sys.argv[1]),Path(sys.argv[2]))
PY
u="$out/runtime/squashfs-root/usr"
HOME="$out/home" LD_LIBRARY_PATH="$u/lib" PYTHONPATH="$u/lib:$out/runtime/wheel" \
  "$u/bin/python" -B docs/web07/extract.py "$out/sections.json"
cmp "$out/sections.json" docs/web07/sections.json
node docs/web07/draw.cjs "$out/render"
for s in docs/web07/*-exploded.svg; do
  stem=$(basename "$s" .svg)
  cmp "$s" "$out/render/$stem.svg"
  node docs/drawing-standard/render.cjs "$s" "$out/$stem.png"
  cmp "${s%.svg}.png" "$out/$stem.png"
  python3 -B docs/drawing-standard/check.py "$s"
done
```

The new tests require every layer, part identity and sheet, independent dimensions, original CAD digests, fresh SVG generation and matching proof records. Missing and duplicate entries, moved pilots, false stock claims, suppressed failures and coordinated edits to a file and its local checksum are permanent defect cases. The retained tests themselves need trusted base comparison and owner review. The new cases enter remote enforcement only after an owner-reviewed integration. Do not regenerate their expected data from a revised model.

**Digital drawing review only.** Complete CAD and CAM regression for a new revision is NOT RUN. Physical trials are NOT RUN. Manufacturing remains BLOCKED.
