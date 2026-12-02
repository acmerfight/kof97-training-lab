"""Cold-boot and verify a verified Level 8 route with Python and MAME 0.289."""

import argparse
import csv
import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CABINET_SHA256 = "6cbb506484efb325bd1dbd10a50b91d4987328930bf0c9ef1e8088f6a039c5fe"


def run_mame(
    mame, roms, script, directory, env, seconds, clock, *, state=None, watch=False, save=False
):
    cmd = [
        mame,
        "kof97",
        "-noreadconfig",
        "-rompath",
        str(roms),
        "-rtc",
        clock,
        "-nvram_save" if save else "-nonvram_save",
        "-skip_gameinfo",
        "-noautoframeskip",
        "-frameskip",
        "0",
        "-autoboot_delay",
        "0",
        "-autoboot_script",
        str(script),
        "-keyboardprovider",
        "none",
        "-joystickprovider",
        "none",
        "-seconds_to_run",
        str(seconds),
    ]
    if state is not None:
        cmd += ["-state", str(state)]
    if watch:
        cmd += ["-window", "-throttle"]
    else:
        cmd += ["-video", "none", "-sound", "none", "-nothrottle"]
        env = dict(env, SDL_VIDEO_DRIVER="dummy", SDL_MAC_BACKGROUND_APP="1")
    subprocess.run(cmd, cwd=directory, env=env, check=True)


def cold_opening(mame, roms, work, env):
    state = work / "opening.sta"
    run_mame(
        mame,
        roms,
        ROOT / "benchmarks/ending-level8/settings.lua",
        work,
        env,
        40,
        "20261202095903",
        save=True,
    )
    nvram = work / "nvram/kof97/saveram"
    if not nvram.is_file() or hashlib.sha256(nvram.read_bytes()).hexdigest() != CABINET_SHA256:
        raise SystemExit("Level 8 cabinet setup differs from the reference")
    opening_env = dict(env, KOF97_BOOT_DELAY="0", KOF97_OPENING_OUTPUT=str(state))
    run_mame(mame, roms, ROOT / "koflab/opening.lua", work, opening_env, 110, "20261202095905")
    if not state.is_file():
        raise SystemExit("Cold boot did not reach Iori vs Mai")
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--route",
        type=Path,
        default=HERE.parent / "level8-strategy-fusion" / "orochi-eleven",
        help="Directory containing inputs.csv and checks.csv",
    )
    parser.add_argument("--state", type=Path, help="Use an existing level8-v1-000 state")
    parser.add_argument(
        "--roms", type=Path, default=Path(os.getenv("KOF97_ROMS", Path.home() / "Downloads"))
    )
    parser.add_argument(
        "--mame",
        default=os.getenv("KOF97_MAME") or shutil.which("mame") or "/opt/homebrew/bin/mame",
    )
    parser.add_argument("--watch", action="store_true", help="Watch at normal speed with sound")
    parser.add_argument(
        "--audit",
        type=Path,
        help="Save native events to a new directory and verify combat statistics",
    )
    args = parser.parse_args()
    route = args.route.resolve()
    with (route / "checks.csv").open() as stream:
        total_rows = [row for row in csv.reader(stream) if row and row[0] == "TOTAL"]
    if len(total_rows) != 1:
        parser.error("Expected one TOTAL row in checks.csv")
    final_score = int(total_rows[0][2])
    if args.state and not args.state.is_file():
        parser.error(f"Opening state missing: {args.state}")
    mame = shutil.which(args.mame)
    if not mame:
        parser.error("Set --mame to the MAME 0.289 executable")
    mame = str(Path(mame).resolve())
    version = subprocess.check_output([mame, "-version"], text=True).strip()
    if version.split()[0] != "0.289":
        parser.error(f"Expected MAME 0.289; found {version}")
    roms = args.roms.resolve()
    for filename in ("kof97.zip", "neogeo.zip"):
        if not (roms / filename).is_file():
            parser.error(f"Missing {roms / filename}")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        receipt = work / "result.txt"
        env = dict(
            os.environ,
            TZ="Asia/Shanghai",
            KOF_REPLAY=str(route),
            KOF_REPLAY_TOOLS=str(HERE),
            KOF_RESULT=str(receipt),
        )
        if args.audit:
            args.audit = args.audit.resolve()
            args.audit.mkdir(parents=True)
            env["KOF_SCORE_AUDIT"] = str(args.audit)
        if args.state:
            state = args.state.resolve()
        else:
            state = cold_opening(mame, roms, work, env)
        run_mame(
            mame,
            roms,
            HERE / "replay.lua",
            work,
            env,
            4000,
            "20261202095905",
            state=state,
            watch=args.watch,
        )
        result = (
            receipt.read_text().strip() if receipt.is_file() else "Replay ended before validation."
        )
    print(result)
    if result != f"PASS Level 8, 23 wins, TOTAL SCORE {final_score}":
        raise SystemExit(1)
    if args.audit:
        from audit import audit

        audit(args.audit, route)


if __name__ == "__main__":
    main()
