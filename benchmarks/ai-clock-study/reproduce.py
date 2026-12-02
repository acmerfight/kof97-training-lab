"""Rebuild the clock experiments in a fresh directory and compare the measured outputs."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out.resolve()
    here = Path(__file__).resolve().parent
    shutil.copytree(here / "tools", out, ignore=shutil.ignore_patterns("__pycache__"))
    env = dict(os.environ, PYTHONPATH=str(here.parents[1]))
    for script in (
        "trace-baseline",
        "make_states",
        "run_cases",
        "repeat_and_trace",
        "short_draws",
        "interchange",
        "tap",
        "trace_distance",
        "summarize",
    ):
        subprocess.run([sys.executable, str(out / f"{script}.py")], env=env, check=True)
    for name in (
        "results.json",
        "zoom_repeat.draws",
        "zoom_sec1.draws",
        "swap_repeat.video-register",
        "swap_sec1.video-register",
        "distance.csv",
    ):
        actual = (out / name).read_bytes()
        expected = (here / "evidence" / name).read_bytes()
        matches = (
            json.loads(actual) == json.loads(expected)
            if name.endswith(".json")
            else actual == expected
        )
        if not matches:
            raise SystemExit(f"Mismatch in {out / name}")
    print(f"PASS clock study: {out}")


if __name__ == "__main__":
    main()
