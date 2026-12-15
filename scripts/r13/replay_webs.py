"""Run the native R13 half-lap previews after the corrected profile solve."""
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import web_cam

out = Path(os.environ['R13_RESULTS'])
report = web_cam.run(out / 'webs', out / 'breps', out / 'profiles')
with (out / 'webs.json').open('x') as stream:
    json.dump(report, stream, indent=2, allow_nan=False)
    stream.write('\n')
