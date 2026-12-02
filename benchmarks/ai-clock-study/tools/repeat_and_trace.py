import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from run_cases import directory, run

subprocess.run(
    [sys.executable, str(directory / "make_states.py")],
    env=dict(os.environ, STATE_PREFIX="independent_"),
    check=True,
)
os.environ["PLAYBACK_RTC"] = "20261202095905"
with ThreadPoolExecutor(4) as pool:
    list(
        pool.map(
            run,
            [
                (f"independent_{n}", directory / f"independent_{n}.sta", "replay")
                for n in ("repeat", "sec1", "hour", "day")
            ],
        )
    )
os.environ.update(TRACE_DRAW="1", FRAME_LIMIT="32700")
with ThreadPoolExecutor(2) as pool:
    list(
        pool.map(run, [(f"zoom_{n}", directory / f"{n}.sta", "replay") for n in ("repeat", "sec1")])
    )
