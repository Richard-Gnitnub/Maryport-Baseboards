# Maryport · Curved perimeter regression coverage

[Current FreeCAD assembly](../sources/Perimeters/Curves_Assembly.FCStd) · [Approved shoulder drawing](perimeter-coverage/Collar-chamfer.svg) · [Dimensions and trial measurements](perimeter-coverage/probe.json) · [Registered acceptance tests](../requirements/feature_acceptance.json)

On 16 December 2026 the owner approved the relieved shoulder on both square collars. The two shoulder additions are the only geometry changes since [the C3 assembly](SOUTHEAST.md). The review drawing retains its original date, source and review status. The later approval applies to its 2 × 2 mm transition with four screw clearances per collar.

## Independent inputs

| Record | Identity |
| --- | --- |
| C3 parent commit | `782b1381a7c7c72748de1890a9777ebdd10302d7` |
| C3 parent SHA-256 | `6f99c6f218020266f2842ce3211257f21da5f84b8d7e3e552bd4da79879e7b20` |
| Shoulder drawing SHA-256 | `380e5c515a5873e567baaeea099d96209b4bb5896a97c6c53e1d4cdb6c9fb1bf` |
| Shoulder trial SHA-256 | `3b953162b66604e1a1f2cf82ab35f8b8eef3d7fc476fdebd20c748a1119fb229` |
| Integrated model SHA-256 | `0a81b098b9e510a7316c345bb35cb64dae32beccbeb4365a02ed2f318a46c687` |

The accepted drawing, trial, earlier CAD and design stations provide the expectations. The last digest identifies the output. The original square collar and southeast assemblies stay unchanged. No requirement, previous test, baseline or prior expected result is replaced.

## What the required workflow checks

The inputs job runs the unit suite and three native FreeCAD inspections. The final required job depends on successful completion of the inputs job and all replay workers. See the evidence archives for the exact event commit. Dimensions are in millimetres.

| Design decision | Checks on the saved and recomputed assembly | Examples rejected |
| --- | --- | --- |
| [Web 07 and crossings](WEB07_INTEGRATION.md) | 17 curved ends including S1, 34 layers, 66 fingers, eight crossing layers, sockets, pilots, support and continuous shoulders | Lost finger, altered crossing, missing pilot or socket |
| C3B Web 02 | X 2285, one rear finger on each layer, no nose finger or nose socket | Reintroduced front finger or cutout |
| Parallel web margins | 48 webs against 22 panels. 204 parallel pairs only. Minimum 40, target 50. C2A Web 08 clears its cheek by 50. C2B Web 03 keeps its centreline. C1B Web 09 is the one pair below target at 43.731477 | Original C2A position, missing web, unknown grid part |
| [Collars](SQUARE_COLLARS.md) and legs | 20 open collars, two square collars, 22 legs, 70 corner risers, 114 retained pilot entries, four retired support or packing parts. Square flange clearances of 2 to the cheek and 2.25 to Web 02 | Missing collar, displaced leg, restored support, plugged bore |
| Relieved square shoulders | Both 45° transitions from Z 1432 to 1434, R4.8 reliefs at ±28 along both axes, 0.80 radial clearance to an Ø8 driver, 0.20 to the leg. Check each flange and bolt axis and access before fitting the lower former | Missing, short or unrelieved shoulder, undersized scallop |
| [Square ends](SQUARE_ENDS.md) and seats | 22 panels, 132 end sections, 224 shoulders. Six cheeks have 24 front and rear seat faces with 0.012 nominal clearance. S1 has 12 flush seats. Preserve both identified internal pilot recesses | Inclined ends, rotated seat, shifted S1 former, lost notch or unclassified part |
| [West](WESTERN.md) | Four stock surfaces across five modules, 5,280 central radius and both tangent returns. All 26 tip clearances remain in the approved 1.95–2.05 interval | Missing return, moved web, curvature change |
| [Southeast](SOUTHEAST.md) | C3A and C3B at all four levels, 180 offset on the circular section, 603 track vertices, eight full-width 2 mm web setbacks, unchanged cheek stops | Segmented rim, overlong tip, wrong centre, kink or missing surface |
| Complete assembly | 647 objects, 372 stable shapes, groups, visibility and placements. Only the two named collar solids change relative to C3. Check stock added against the rest of the layout | Swapped shape link, changed unrelated part or seat, missing view |

The added material is approximately 388.085 mm³ per collar. A ruled loft creates each transition. A separate checker trims an envelope with four 45° planes, compares the actual added solids, and measures the screw and leg access. A third check derives the expected intersection coordinates from the square sleeve and relief radii in the archive. The existing global tolerances and the separate digital comparisons in the linked records still apply.

## How the checks coexist

Each revision has its own change allowance. The original Web 07, parallel web and square collar replays still rebuild and measure their original files. Tests of historical proposals and viewers use the original inputs. They do not prescribe obsolete end stations, collar shoulders or presentation settings for new assemblies.

The square-end gate recognises the original four bevel faults. The southeast gate rejects the earlier segmented C3 profile. The perimeter gate rejects the earlier square collar only for the missing shoulder. Each exemption requires the original path and digest. An assembly copied under another name receives the current rules. A replacement at an exempt path fails identity checks.

The current model must also preserve the preceding 370 shapes and pass the S1 stock comparison. These two revision-specific checks stay with this model. Subsequent assemblies are checked directly for carried design rules. Register a new, independent change-scope check for each subsequent revision. New unclassified grid parts, cheek roles and collars require explicit coverage. The new tests are PERIMETER-SHOULDERS under MP-GEO-003 and PERIMETER-ASSEMBLY and PERIMETER-COVERAGE under MP-GEO-002.

## Reproduce

Use the [engineering procedure](ENGINEERING_CHECKS.md), an independently verified event base and a clean checkout. RUNTIME contains the pinned AppImage and wheel. PY denotes its Python with FreeCAD 1.1.4, OCCT 7.8.1 and Shapely 2.1.2. APP is its AppRun executable. The GUI check needs Xvfb.

```bash
set -euo pipefail
w=$(mktemp -d)
m=sources/Perimeters/Curves_Assembly.FCStd
export PYTHONPATH="$PWD/scripts:${PYTHONPATH:-}"
python3 -B scripts/project_checks.py test --report "$w/unit.json"
for step in square_ends southeast perimeter_coverage; do
    python3 -B scripts/$step/gate.py "$RUNTIME" "$w/$step"
done
"$PY" -B scripts/perimeter_coverage/integrate.py "$w/build"
python3 -B scripts/square_cheeks/rebuild_check.py "$m" "$w/build/Curves_Assembly.FCStd"
python3 -B scripts/western/reopen.py "$m" "$APP" "$w/gui"
```

Full local checks include the independent rebuild and GUI reopening. Separate evidence records the exact tested commit, runtime, original and new test IDs, native controls and results. The PR and main workflow runs have their own event commits.

## Remaining work

Two inherited door lip contacts and three small C3 contacts remain. The S1 return, fascia support, actual fastener fit and printed or machined collar tolerances require separate engineering review. The model uses 12 mm structural sheets, with three 6 mm internal gussets. Confirm measured stock before CAM decisions. The curved scenic fascia is a later operation.

The existing CAM replays cover their named historical revisions. Revised profiles, matching stock and setup verification, workholding, simulation and physical trials for this model are NOT RUN. Engineering baseline approval and manufacturing remain BLOCKED.
