import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from koflab.runtime import ROOT, mame_command, openings

directory = Path(__file__).resolve().parent
(original,) = openings(ROOT / "local/level8.toml", "regression")


def run(case):
    name, state, mode = case
    command = mame_command(None, directory / "play_trace.lua")
    if os.getenv("PLAYBACK_RTC"):
        command += ["-rtc", os.environ["PLAYBACK_RTC"]]
    env = dict(
        os.environ,
        TZ="Asia/Shanghai",
        SDL_VIDEO_DRIVER="dummy",
        SDL_MAC_BACKGROUND_APP="1",
        STUDY_DIR=str(directory),
        CASE_ID=name,
        INPUT_MODE=mode,
    )
    with TemporaryDirectory() as scratch, (directory / (name + ".log")).open("w") as log:
        subprocess.run(
            command + ["-state", str(state), "-seconds_to_run", "1800"],
            cwd=scratch,
            env=env,
            stderr=log,
            stdout=log,
            check=True,
        )
    print(name, flush=True)


cases = [
    (name, directory / (name + ".sta"), "replay") for name in ("repeat", "sec1", "hour", "day")
]
cases += [(mode, original.path().resolve(), mode) for mode in ("idle", "approach")]
if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(run, cases))
