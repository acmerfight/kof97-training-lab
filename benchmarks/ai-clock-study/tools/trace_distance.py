import os
import subprocess
import tempfile
from pathlib import Path

from koflab.runtime import ROOT, mame_command, openings

D = Path(__file__).resolve().parent
(o,) = openings(ROOT / "local/level8.toml", "regression")
with tempfile.TemporaryDirectory() as t:
    subprocess.run(
        mame_command(o, D / "decision_trace.lua") + ["-seconds_to_run", "60"],
        cwd=t,
        env=dict(
            os.environ,
            SDL_VIDEO_DRIVER="dummy",
            SDL_MAC_BACKGROUND_APP="1",
            TAP_OUT=str(D / "distance.csv"),
        ),
        check=True,
    )
