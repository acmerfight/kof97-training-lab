"""Watch the final bout at normal speed, or verify the same route with --headless."""

import argparse
import csv
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROUTE = Path(__file__).resolve().parent
ROOT = next(p for p in ROUTE.parents if (p / "benchmarks/level8-score-finale/replay.py").is_file())
sys.path.insert(0, str(ROOT / "benchmarks/level8-score-finale"))
from replay import cold_opening, run_mame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument(
        "--roms", type=Path, default=Path(os.getenv("KOF97_ROMS", Path.home() / "Downloads"))
    )
    args = parser.parse_args()
    mame = os.getenv("KOF97_MAME") or shutil.which("mame") or "/opt/homebrew/bin/mame"
    with (ROUTE / "checks.csv").open() as stream:
        last = list(csv.reader(stream))[-2]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        seed = ROUTE / "boss-start.sta"
        env = dict(
            os.environ,
            TZ="Asia/Shanghai",
            BOSS_DIR=str(ROUTE),
            BOSS_END=last[0],
            BOSS_SCORE=last[-1],
            BOSS_HP=last[2],
            BOSS_ENEMY=last[3],
            BOSS_RESULT=str(work / "result"),
        )
        if not seed.is_file():
            start = cold_opening(mame, args.roms.resolve(), work, env)
            seed = work / "boss-start.sta"
            run_mame(
                mame,
                args.roms.resolve(),
                ROUTE / "watch_boss.lua",
                work,
                dict(env, BOSS_PREPARE=str(seed)),
                4000,
                "20261202095905",
                state=start,
            )
        run_mame(
            mame,
            args.roms.resolve(),
            ROUTE / "watch_boss.lua",
            work,
            env,
            4000,
            "20261202095905",
            state=seed,
            watch=not args.headless,
        )
        result = (work / "result").read_text().strip()
        print(result)
        if result != "PASS Orochi KO":
            raise SystemExit(1)


if __name__ == "__main__":
    main()
