# Maryport PyCharm development setup

Use the existing local Git clone as the project root. Do not create another repository. Prefer Python 3.12 on Linux Mint; Python 3.13 is also accepted by this dependency-free bootstrap. Setup also installs a local pre-push guard without replacing custom hooks. No system packages, global IDE settings or other projects are changed.

From the checked-out project branch:

    bash scripts/setup_local.sh

If Python 3.12 is unavailable and Python 3.13 is installed, use `MARYPORT_PYTHON=python3.13 bash scripts/setup_local.sh`. The script preserves an existing `.venv`; diagnose an incompatible interpreter rather than overwriting it. It checks the clone's origin and uses only standard-library modules. The initial infrastructure tests use unittest, not a substitute for the framework's Pytest engineering suite.

In PyCharm open the clone directory (`Maryport-Baseboards`) via File > Open. Select the existing interpreter at `.venv/bin/python` in Settings > Project > Python Interpreter. The shared `.run/` configurations use the project SDK and project-relative paths. Select the Maryport-Baseboards module if PyCharm names the opened module differently. Actual PyCharm loading and execution must be confirmed on the owner's machine.

| Shared run configuration | Equivalent terminal command |
| --- | --- |
| 01 Environment readiness | `.venv/bin/python scripts/project_checks.py doctor` |
| 02 Infrastructure tests | `.venv/bin/python scripts/project_checks.py test` |
| 03 R12 reference integrity | `.venv/bin/python scripts/project_checks.py references` |
| 04 Engineering release gate | `.venv/bin/python scripts/project_checks.py release` |
| 05 R12 holding-tabs import integrity | `.venv/bin/python scripts/project_checks.py cam` |

The current R12 holding-tabs package is already available under `sources/R12/nine-sheet-holding-tabs/files`. The `Sheet_01` to `Sheet_09` folders contain 32 FreeCAD CAM documents; `Trials` contains three more. See [the import record](HOLDING_TABS_IMPORT.md) for provenance and verification limits. Configuration 05 checks the original archive and extracted files; it does not run CAM simulation.

Import the recovered ZIP from the previous delivery without altering originals:

    .venv/bin/python scripts/project_checks.py import "$HOME/Downloads/Maryport_R12_Recovered_References.zip"

Adjust the ZIP path if necessary. This verifies all expected file hashes, refuses different existing files, and runs the original reference checker. Inspect `git status` and submit the recovered reference bytes through a pull request; the importer does not commit, push or merge. The current GitHub tree contains the manifest but not the reference bytes.

## Framework integration

See `integration/framework.json`. The public framework's inspected main tree is documentation/licence only. No dependency is installed or pinned until an actual tested implementation is approved. Maintain the existing requirement register and baseline manifest. Do not invent the framework's CLI or change its acceptance criteria. The release command deliberately exits nonzero even after a successful reference import: native CAD, CAM simulation, approval and governance evidence are outstanding. See [the enforced main policy](ENGINEERING_CHECKS.md#main-branch). No engineering release may rely on the bootstrap tests alone.
