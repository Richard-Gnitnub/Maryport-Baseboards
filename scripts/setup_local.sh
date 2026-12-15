#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ ! -e .venv ]]; then
    PYTHON="${MARYPORT_PYTHON:-python3.12}"
    "$PYTHON" -c 'import sys; assert sys.version_info[:2] in {(3, 12), (3, 13)}, "Use Python 3.12 or 3.13"'
    "$PYTHON" -m venv .venv
fi
.venv/bin/python scripts/project_checks.py doctor
.venv/bin/python scripts/project_checks.py test
bash scripts/install_main_guard.sh
