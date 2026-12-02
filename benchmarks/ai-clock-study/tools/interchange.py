import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from run_cases import directory, run

if len(sys.argv) == 3:
    name, value = sys.argv[1:]
    os.environ.update(
        TRACE_DRAW="1",
        FORCE_DRAW=value,
        FORCE_AT_FRAME="32537",
        FRAME_LIMIT="34600",
        PLAYBACK_RTC="20261202095905",
    )
    run(("swap_" + name, directory / (name + ".sta"), "replay"))
else:

    def start(pair):
        subprocess.run([sys.executable, __file__, *pair], check=True)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(start, [("repeat", "220"), ("sec1", "10")]))
