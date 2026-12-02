"""Cold-boot and replay both sides of the two joystick interventions."""

import argparse
import csv
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "level8-score-finale"))
from replay import cold_opening, run_mame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--roms", type=Path, default=Path(os.getenv("KOF97_ROMS", Path.home() / "Downloads"))
    )
    parser.add_argument(
        "--mame",
        default=os.getenv("KOF97_MAME") or shutil.which("mame") or "/opt/homebrew/bin/mame",
    )
    parser.add_argument("--state", type=Path, help="Optional fixed Level 8 opening")
    args = parser.parse_args()
    roms = args.roms.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        env = dict(os.environ, TZ="Asia/Shanghai", KOF_INPUTS=str(HERE / "inputs.csv"))
        state = args.state.resolve() if args.state else cold_opening(args.mame, roms, work, env)
        for case in json.loads((HERE / "reads.json").read_text()):
            traces = {}
            for key, frames in [("actual", 0), ("neutral", case["neutral_frames"])]:
                path = work / f"{key}.csv"
                opts = dict(
                    env, KOF_START=str(case["frame"]), KOF_NEUTRAL=str(frames), KOF_TRACE=str(path)
                )
                run_mame(
                    args.mame,
                    roms,
                    HERE / "read_trial.lua",
                    work,
                    opts,
                    4200,
                    "20261202095905",
                    state=state,
                )
                with path.open() as stream:
                    traces[key] = [
                        {k: int(v) for k, v in row.items()} for row in csv.DictReader(stream)
                    ]
            a, b = traces["actual"], traces["neutral"]
            if len(a) != 51 or len(b) != 51 or a[0] != b[0]:
                raise ValueError("Mismatched initial state or incomplete trace")
            for label, row in [("before", a[0]), ("actual", a[-1]), ("neutral", b[-1])]:
                if row != case[label]:
                    raise ValueError(f"Frame {row['frame']}: {label} differs: {row}")
            print(
                f"PASS fight {case['stage']}, frame {case['frame']}, opponent HP {a[-1]['p2hp']} / {b[-1]['p2hp']}"
            )


if __name__ == "__main__":
    main()
