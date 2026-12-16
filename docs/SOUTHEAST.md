# Maryport · Southeast perimeter

[All-visible assembly](../sources/Southeast/Curves_Assembly.FCStd) · [Approved comparison drawing](southeast/C3-southeast.svg) · [Approved dimensions and poles](southeast/c3_curve.json) · [Previous square ends](APPROVED_ENDS.md)

On 16 December 2026 the owner approved the C3A and C3B southeast sweep for both former layers. This revision carries the right-hand profile in the drawing into the complete assembly. The original drawing retains its review label and source revision. The southwest corner remains unchanged.

## Design basis

| Input or output | SHA-256 |
| --- | --- |
| Square ends at `9d3b80f77d1b53b45d9134e7c208be6ad5261260` | `4d59a0944dfc6fe31a089710643c54b7dd0bff0afe844d1311431f026f29e58b` |
| Approved SVG | `c292f9954e389739105d309d69f41cce859facb7ac5e21e42bc3d56be374912c` |
| Approved curve data | `e513a3874ca9e42df625f24aad3de4b813f80d01238809e95e143ae2cf0a046f` |
| Integrated FreeCAD assembly | `6f99c6f218020266f2842ce3211257f21da5f84b8d7e3e552bd4da79879e7b20` |

The comparison drawing and its numerical definition were retained from the approved review. Checks use the independent source file, those reviewed data and the design limits. The integrated file digest identifies the output only.

## Geometry and limits

MP-GEO-002 covers both 12 mm former layers at Z 1350–1362 and 1438–1450 mm. Two degree-five Bézier curves blend into the existing south and east walls. A circular arc of radius 618.499573 mm crosses the module joint. It shares its centre with the fitted inner track and lies 180 mm inside that track between 35° and 45° measured from south towards east. The two arc segments meet at X 2204.258516, Y 591.780893 mm. The tightest radius on the transitions is approximately 255.32 mm.

The additional projection at the common seam is 25.010357 mm along the cheek axis. The front and rear stops, matching seats, collars, legs, track and all 22 square end panels stay fixed. The nearest distances from the new rim to the square C3A and C3B ends are 9.597 and 17.832 mm. The [global crosscut rule](SQUARE_ENDS.md) remains in force.

| Web | Fixed centreline (mm) | New end station (mm) | Extension (mm) |
| --- | --- | --- | ---: |
| C3A Web 01 | X 2000 | Y 458.541214 | 10.672501 |
| C3A Web 05 | Y 500 | X 2097.902859 | 32.342877 |
| C3B Web 02 | X 2285 | Y 692.772372 | 7.811394 |
| C3B Web 06 | Y 750 | X 2296.866331 | 5.263797 |

Only the 12 × 76 mm end faces advance. The closest point across the entire tip must be 2 mm from the new rim on both layers. The single rear finger per layer on C3B Web 02 stays in its original seat. The 40 mm minimum and 50 mm target still apply only to parallel web and cheek pairs.

## Regression contract

- **SOUTHEAST-RIM** measures all four stock surfaces after reopening and recomputation. Match the approved poles, arc, wall endpoints and seam within 0.00001 mm. Require a tangent difference below 0.00000001 and a curvature difference below 0.000000001 per mm. The east wall retains its 0.00000619 mm endpoint discrepancy. These are numerical limits. The 603 retained track vertices independently locate the fitted circle.
- **SOUTHEAST-WEBS** checks all eight setbacks to 0.00001 mm, full-width extensions, the original web axes, reliefs, screw pilots, fingers and openings. Independent solid differences must show only the eight additions. Integrating both outer contours of each former verifies each added volume within 0.00001 mm³. The separate whole-body subtraction can differ by about 0.00013 mm³ due to numerical integration. Check the actual solid differences and profile integrals.
- **SOUTHEAST-SUCCESSORS** requires both native gates in the inputs job. The old C3 geometry must fail on the lower C3A profile. Later assemblies discovered by the square-end audit must pass the approved C3 profile and web checks. The registration protects earlier models by path and digest. The stock comparison applies to this specific revision. A later change needs its own scope and retention checks.

The controls include a changed review file, missing surfaces, shifted poles and radii, a false track centre, missing or unclassified parts, lost material, an overlong tip, an enlarged pilot and an unrelated substituted part. A changed file digest cannot be used to reset the approved geometry.

## Reproduction

Follow the [project procedure](ENGINEERING_CHECKS.md) on a clean checkout and verify the retained inputs first. RUNTIME contains the checksum-pinned FreeCAD 1.1.4 AppImage and Shapely 2.1.2 wheel. PY is its Python with OCCT 7.8.1 and Shapely available. APP is the matching AppRun executable. The two GUI commands require Xvfb.

```bash
set -euo pipefail
w=$(mktemp -d)
s=scripts/southeast
m=sources/Southeast/Curves_Assembly.FCStd
export PYTHONPATH="$PWD/scripts:${PYTHONPATH:-}"
python3 -B scripts/project_checks.py test --report "$w/tests.json"
python3 -B scripts/square_ends/gate.py "$RUNTIME" "$w/ends"
python3 -B "$s/gate.py" "$RUNTIME" "$w/rim"
"$PY" -B "$s/integrate.py" "$w/independent"
python3 -B scripts/square_cheeks/rebuild_check.py "$m" "$w/independent/Curves_Assembly.FCStd"
"$PY" -B "$s/clearance.py" "$m" "$w/assembly.json" 4
"$PY" -B scripts/western/check_edges.py "$m" docs/western/curve.json "$w/west.json"
python3 -B scripts/western/reopen.py "$m" "$APP" "$w/full"
python3 -B "$s/detail.py" "$m" "$APP" "$w/detail"
```

The desktop delivery records the exact local commit, checks and saved views. The detail macro isolates the C3 frame in a disposable copy. The full assembly opens with all 372 shapes visible. Remote CI requires a pull request. Local clearance, western curve, rebuild and GUI checks remain separate from CI.

## Open work

No new interference was found across 2,660 affected pairs and the door sweep against 336 components. Two existing door lip contacts and three minute C3 contacts remain. The support of the extended rim, the existing 4.25 mm S1 return and cutter access still require engineering review. Revised CAM, workholding simulation and physical testing are NOT RUN. Engineering baseline ratification and manufacturing remain BLOCKED.
