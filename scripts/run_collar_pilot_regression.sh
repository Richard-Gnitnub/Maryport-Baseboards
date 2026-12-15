#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
    printf 'Usage: %s RESULTS_DIRECTORY\n' "$0" >&2
    exit 2
fi

scripts=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
mkdir -p -- "$1"
results=$(cd -- "$1" && pwd)
for name in Collar_Pilot_Coverage.json Collar_Pilot_Stock.json; do
    if [[ -e "$results/$name" || -L "$results/$name" ]]; then
        printf 'FAIL: use a fresh output directory. Existing report: %s\n' "$results/$name" >&2
        exit 1
    fi
done
staging=$(mktemp -d -- "$results/.collar.XXXXXXXXXX")
trap 'rm -rf -- "$staging"' EXIT
python3 -B "$scripts/verify_collar_cam.py" --report "$staging/Collar_Pilot_Coverage.json"

freecad=${FREECAD_CMD:-}
if [[ -z "$freecad" ]]; then
    freecad=$(command -v FreeCADCmd || command -v freecadcmd || command -v freecadcmd-python3 || true)
fi
if [[ -z "$freecad" ]]; then
    printf 'BLOCKED: set FREECAD_CMD to run collar pilot stock replay.\n' >&2
    exit 1
fi

export MARYPORT_COLLAR_STOCK_SCRIPT="$scripts/simulate_collar_pilot_stock.py"
export MARYPORT_COLLAR_STOCK_REPORT="$staging/Collar_Pilot_Stock.json"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"
"$freecad" -c <<'PY'
import os, runpy, sys, traceback
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.environ["MARYPORT_COLLAR_STOCK_SCRIPT"]))
exec("try:\n    runpy.run_path(os.environ['MARYPORT_COLLAR_STOCK_SCRIPT'], run_name='__main__')\n    passed = True\nexcept Exception:\n    traceback.print_exc()\n    passed = False")
raise SystemExit(0 if passed else 1)
PY
python3 -B "$scripts/verify_collar_evidence.py" "$staging"
mv -- "$staging/Collar_Pilot_Coverage.json" "$staging/Collar_Pilot_Stock.json" "$results/"
