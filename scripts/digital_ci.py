"""Present digital CI progress separately from workshop notes in the raw transcript."""

import json
from pathlib import Path
import sys

# Exact informational messages from retained revisions. Preserve unknown blockers
# and all stderr. The workflow retains unedited stdout with the replay evidence.
OFFLINE = {
    "BLOCKED: engineering baseline approval and manufacturing",
    "BLOCKED: physical validation and manufacturing release",
    "BLOCKED: production setup, physical qualification and manufacturing",
    "BLOCKED: manufacturing release",
}
CONTEXT = {
    "Import integrity only; CAD/CAM simulation NOT RUN and manufacturing release remains BLOCKED": "Import integrity only. CAD/CAM replay follows.",
    "BLOCKED: 6 unresolved stock datums, 60 reverse-face pilots and 18 formed-part pilots": "CAM coverage gap · 6 unresolved stock datums, 60 reverse-face pilots and 18 formed-part pilots",
    "PASS 32 sheets, 255 parts, 32 new outlines. Manufacturing BLOCKED.": "PASS 32 sheets, 255 parts, 32 new outlines.",
}


def progress(lines):
    for raw in lines:
        line = raw.rstrip("\r\n")
        if line not in OFFLINE:
            yield CONTEXT.get(line, line)


def summary(report, commit):
    if (
        report.get("digital_regression") != "PASS"
        or report.get("commit") != commit
        or not report.get("reports_sha256")
        or report.get("unit_tests", 0) <= 0
    ):
        raise ValueError("Missing, failed or stale digital regression evidence")
    return (
        "## Digital regression passed\n\n"
        f"Checked `{commit}` with {report['unit_tests']} tests and "
        f"{len(report['reports_sha256'])} evidence files.\n\n"
        "Workshop trials and manufacturing approval are separate. "
        "Neither is a pull request check. See the retained transcript for outstanding work."
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        for message in progress(sys.stdin):
            print(message, flush=True)
    else:
        print(summary(json.loads(Path(sys.argv[1]).read_bytes()), sys.argv[2]))
