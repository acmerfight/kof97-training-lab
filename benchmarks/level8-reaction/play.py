"""Play the delayed controller live from a clean Level 8 cabinet and verify its decisions."""

import argparse
import csv
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "level8-score-finale"))
from replay import cold_opening, run_mame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roms", type=Path, required=True)
    parser.add_argument("--mame", default=shutil.which("mame") or "mame")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--trace", type=Path, help="Write a CSV of all observed cues and decisions")
    args = parser.parse_args()
    if subprocess.check_output([args.mame, "-version"], text=True).split()[0] != "0.289":
        parser.error("MAME 0.289 is required for this replay")
    roms = args.roms.resolve()
    with (HERE / "checks.csv").open() as stream:
        checks = list(csv.reader(stream))
    total = int(checks[-1][2])
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        trace = work / "decisions.csv"
        result = work / "result.txt"
        env = dict(
            os.environ,
            TZ="Asia/Shanghai",
            REACTION_ROUTE=str(HERE),
            REACTION_TRACE=str(trace),
            REACTION_RESULT=str(result),
        )
        state = cold_opening(args.mame, roms, work, env)
        run_mame(
            args.mame,
            roms,
            HERE / "live.lua",
            work,
            env,
            4500,
            "20261202095905",
            state=state,
            watch=args.watch,
        )
        message = result.read_text().strip() if result.is_file() else "Incomplete run"
        if message != f"KO 23 TOTAL {total}":
            raise SystemExit(message)
        if trace.read_bytes() != (HERE / "decisions.csv").read_bytes():
            raise SystemExit("Live decision trace differs from the published run")
        if args.trace:
            shutil.copyfile(trace, args.trace)
        print("PASS LEVEL 8", message, "and complete live decision trace")


if __name__ == "__main__":
    main()
