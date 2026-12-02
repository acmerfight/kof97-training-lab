"""Verify the reaction floor and replay one matched pair of punish experiments."""

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path

from play import HERE, cold_opening, run_mame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roms", type=Path, required=True)
    parser.add_argument("--mame", default=shutil.which("mame") or "mame")
    args = parser.parse_args()
    evidence = json.loads((HERE / "punish.json").read_text())
    env = dict(os.environ, TZ="Asia/Shanghai", TEST_ROUTE=str(HERE), REACTION_ROUTE=str(HERE))
    roms = args.roms.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        env["DELAY_RESULT"] = str(work / "delay.txt")
        run_mame(args.mame, roms, HERE / "check_delay.lua", work, env, 30, "20261202095905")
        print((work / "delay.txt").read_text().strip())
        state = cold_opening(args.mame, roms, work, env)
        impact = evidence["impact_frame"]
        for label, mute, expected in (
            ("original", impact + 1, evidence["original_hp"]),
            ("neutral", evidence["decision_frame"], evidence["neutral_hp"]),
        ):
            receipt = work / (label + ".txt")
            variant = dict(env, MUTE_AT=str(mute), IMPACT=str(impact), RECEIPT=str(receipt))
            run_mame(
                args.mame,
                roms,
                HERE / "check_punish.lua",
                work,
                variant,
                4500,
                "20261202095905",
                state=state,
            )
            pair = [int(v) for v in receipt.read_text().strip().split(",")]
            if pair != expected:
                raise SystemExit(f"{label}: expected {expected}, got {pair}")
            print(f"{label} at {impact}: Iori {pair[0]}, opponent {pair[1]}")


if __name__ == "__main__":
    main()
