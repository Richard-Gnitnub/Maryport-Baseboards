#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
    printf 'Usage: %s FCSTD_FOLDER REPORT.json [EXPECTED_FILE_COUNT]\n' "$0" >&2
    exit 2
fi

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ -z ${FREECAD_CMD:-} ]]; then
    for candidate in FreeCADCmd freecadcmd freecadcmd-python3 /usr/lib/freecad/bin/freecadcmd-python3; do
        if command -v "$candidate" >/dev/null 2>&1; then
            FREECAD_CMD=$candidate
            break
        fi
    done
fi
if [[ -z ${FREECAD_CMD:-} ]]; then
    printf 'Set FREECAD_CMD to the path of the FreeCAD command-line executable.\n' >&2
    exit 2
fi

export MARYPORT_SIM_CODE="$script_dir"
export MARYPORT_SIM_ROOT="$1"
export MARYPORT_SIM_OUT="$2"
export MARYPORT_SIM_REQUIRE_STAGE_1="${MARYPORT_SIM_REQUIRE_STAGE_1:-1}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"
if [[ $# -eq 3 ]]; then
    export MARYPORT_SIM_EXPECTED="$3"
fi

exec "$FREECAD_CMD" -c <<'PY'
import os, sys, traceback
sys.path.insert(0, os.environ["MARYPORT_SIM_CODE"])
exec("try:\n    import native_voxel\n    passed = native_voxel.main()\nexcept Exception:\n    traceback.print_exc()\n    passed = False")
sys.exit(0 if passed else 1)
PY
