#!/usr/bin/env bash
# Download only. run_assembly_regression.py verifies both digests before use.
set -euo pipefail
if [[ $# -ne 1 ]]; then
    echo "Usage: $0 EMPTY_RUNTIME_DIRECTORY" >&2
    exit 2
fi
mkdir -p -- "$1"
cd -- "$1"
if [[ -n $(ls -A) ]]; then
    echo "Expected an empty assembly runtime directory" >&2
    exit 2
fi
curl --fail --location --retry 3 --silent --show-error --output freecad.AppImage \
    https://github.com/FreeCAD/FreeCAD/releases/download/1.1.4/FreeCAD_1.1.4-Linux-x86_64-py311.AppImage
curl --fail --location --retry 3 --silent --show-error --output shapely.whl \
    https://files.pythonhosted.org/packages/13/02/58b0b8d9c17c93ab6340edd8b7308c0c5a5b81f94ce65705819b7416dba5/shapely-2.1.2-cp311-cp311-manylinux2014_x86_64.manylinux_2_17_x86_64.whl
