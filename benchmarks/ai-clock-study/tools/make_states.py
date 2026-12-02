import hashlib
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from koflab.runtime import ROOT, mame_command

D = Path(__file__).resolve().parent
env = dict(
    os.environ,
    SDL_VIDEO_DRIVER="dummy",
    SDL_MAC_BACKGROUND_APP="1",
    TZ="Asia/Shanghai",
    KOF97_BOOT_DELAY="0",
)
with tempfile.TemporaryDirectory() as t:
    subprocess.run(
        mame_command(None, ROOT / "benchmarks/ending-level8/settings.lua", save_nvram=True)
        + ["-rtc", "20261202095903", "-seconds_to_run", "40"],
        cwd=t,
        env=env,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    source = Path(t) / "nvram/kof97/saveram"
    assert (
        hashlib.sha256(source.read_bytes()).hexdigest()
        == "6cbb506484efb325bd1dbd10a50b91d4987328930bf0c9ef1e8088f6a039c5fe"
    )

    def capture(item):
        name, clock = item
        with tempfile.TemporaryDirectory() as scratch:
            dest = Path(scratch) / "nvram/kof97/saveram"
            dest.parent.mkdir(parents=True)
            shutil.copyfile(source, dest)
            state = D / (os.getenv("STATE_PREFIX", "") + name + ".sta")
            subprocess.run(
                mame_command(None, ROOT / "koflab/opening.lua")
                + ["-rtc", clock, "-seconds_to_run", "110"],
                cwd=scratch,
                env=dict(env, KOF97_OPENING_OUTPUT=str(state)),
                stdout=subprocess.DEVNULL,
                check=True,
            )
            assert state.is_file()
            print(name, clock, state.stat().st_size, flush=True)

    with ThreadPoolExecutor(2) as ex:
        list(
            ex.map(
                capture,
                [
                    ("repeat", "20261202095905"),
                    ("sec1", "20261202095906"),
                    ("hour", "20261202105905"),
                    ("day", "20261203095905"),
                ],
            )
        )
