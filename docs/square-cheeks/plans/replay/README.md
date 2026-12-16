# Reproduce the module plans

The source assembly is the item 4 model at `d74fcbd5d0f992c4bd0bf9e74d8423a0de44bc9b`, SHA-256 `5882f45d967e2889ce3ff3b683deda6f9fcd203bfc6533fb115900689432c8d3`. The independent end survey is from `33c51b4073d65fda111a73d364fe01ad617d35cf`, SHA-256 `a6a41e99c84211a18b0cb2e998b78bf0bf646f59f3dead7387b596fc724af075`. No reference model is overwritten. These are local checks for MP-GEO-002. Manufacturing remains blocked.

Run the [project checks](../../../ENGINEERING_CHECKS.md) first from the repository root. Use the project's verified FreeCAD 1.1.4 runtime with OCCT 7.8.1 and Shapely 2.1.2. Set NATIVE to its Python executable with the runtime libraries and wheel available. Use the drawing standard's Chromium and Playwright environment. The browser proof used Chromium 151.0.7922.34 and playwright-core 1.66.0. Do not enable Python optimisation, which disables assertions.

## Check the committed files

```bash
set -euo pipefail
doc=docs/square-cheeks
plans="$doc/plans"
assembly=sources/SquareCollar/Curves_Assembly.FCStd
work=$(mktemp -d)
cp -R "$plans"/replay/{tools,checks,outline,corners} "$work/"
cp "$doc"/{sections.json,measure.py} "$work/corners/"
mkdir "$work/proof" "$work/ready"
cp -R "$plans"/{FreeCAD,Drawings,Plans.html} "$work/ready/"
fc="$work/ready/FreeCAD"
python3 -B "$work/checks/review_check.py" "$assembly" "$fc/Maryport-All-visible.FCStd"
"$NATIVE" -B "$work/checks/recompute.py" "$fc/Maryport-All-visible.FCStd"
"$NATIVE" -B "$work/outline/plans.py" "$PWD" "$work/outline/plans.json"
"$NATIVE" -B "$work/outline/test_plan_profiles.py" "$work/outline/plans.json" "$fc"
python3 -B "$work/tools/check_drawings.py" "$work"
cp "$assembly" "$work/corners/assembly.FCStd"
cp "$fc"/C*.FCStd "$work/corners/"
for pair in C1 C2 C3; do
  (cd "$work/corners" && "$NATIVE" -B check_corners.py "$pair")
done
node "$work/tools/render.cjs" "$work"
diff -qr "$plans/Drawings" "$work/ready/Drawings"
node "$work/tools/check_viewer.cjs" "$work"
```

The renderer writes PNGs only in the scratch copy. Saved plan profiles are compared to slices of the original assembly. The browser proof checks each embedded sheet and all local links on desktop and phone layouts. The six pairs of contact checks per section cover the two cheeks and two former shoulders locally. The complete proposed assembly has not been built.

## Regenerate independently

Use a fresh directory for this pass. Set RUNTIME to the project's pinned runtime input directory. Use Xvfb with software GL. Keep the repository root as the current directory.

```bash
fresh=$(mktemp -d)
cp -R "$plans"/replay/{tools,checks,outline,corners} "$fresh/"
cp "$doc"/{sections.json,measure.py} "$fresh/corners/"
mkdir "$fresh/proof" "$fresh/runtime"
PYTHONPATH=scripts python3 -B - "$RUNTIME" "$fresh/runtime" <<'PY'
from pathlib import Path
import sys
from run_assembly_regression import verified_runtime
verified_runtime(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
PY
"$NATIVE" -B "$fresh/corners/make_plans.py" "$assembly" "$doc/sections.json" "$fresh/corners"
PYTHONPATH=scripts python3 -B "$fresh/tools/review.py" "$fresh" full
PYTHONPATH=scripts python3 -B "$fresh/tools/review.py" "$fresh" plans
mkdir -p "$fresh/ready/FreeCAD"
cp "$fresh"/{full,plans}/*.FCStd "$fresh/ready/FreeCAD/"
"$NATIVE" -B "$fresh/outline/plans.py" "$PWD" "$fresh/outline/plans.json"
"$NATIVE" -B "$fresh/outline/test_plan_profiles.py" "$fresh/outline/plans.json" "$fresh/ready/FreeCAD"
python3 -B "$fresh/checks/review_check.py" "$assembly" "$fresh/ready/FreeCAD/Maryport-All-visible.FCStd"
python3 -B "$fresh/tools/sheets.py" "$fresh"
python3 -B "$fresh/tools/check_drawings.py" "$fresh"
node "$fresh/tools/render.cjs" "$fresh"
python3 -B "$fresh/tools/gallery.py" "$fresh"
node "$fresh/tools/check_viewer.cjs" "$fresh"
diff -qr "$plans/Drawings" "$fresh/ready/Drawings"
cmp "$plans/Plans.html" "$fresh/ready/Plans.html"
```

The GUI worker saves the view and camera separately, then restores the native shape payloads. It reopens each copy without revealing or refitting anything. Review the reopened PNGs and visibility reports. Archive timestamps can vary between runs. Keep the item 4 BReps byte-identical and compare the proposed sections against the original survey.
