"""Replay and verify the Level 8 Iori score route with MAME 0.289."""

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", type=Path, required=True, help="Level 8 first bout, level8-v1-000")
    p.add_argument(
        "--roms", type=Path, default=Path(os.getenv("KOF97_ROMS", Path.home() / "Downloads"))
    )
    p.add_argument(
        "--mame",
        default=os.getenv("KOF97_MAME") or shutil.which("mame") or "/opt/homebrew/bin/mame",
    )
    p.add_argument("--watch", action="store_true", help="Show the match at normal speed with sound")
    args = p.parse_args()
    if not args.state.is_file():
        p.error(f"Opening state missing: {args.state}")
    version = subprocess.check_output([args.mame, "-version"], text=True).strip()
    if not version.startswith("0.289"):
        p.error(f"Expected MAME 0.289; found {version}")
    for filename in ("kof97.zip", "neogeo.zip"):
        if not (args.roms / filename).is_file():
            p.error(f"Missing {(args.roms / filename)}")
    env = dict(os.environ, KOF_REPLAY=str(HERE), TZ="Asia/Shanghai")
    cmd = [
        args.mame,
        "kof97",
        "-noreadconfig",
        "-rompath",
        str(args.roms.resolve()),
        "-state",
        str(args.state.resolve()),
        "-rtc",
        "20261202095905",
        "-nonvram_save",
        "-skip_gameinfo",
        "-noautoframeskip",
        "-frameskip",
        "0",
        "-autoboot_delay",
        "0",
        "-autoboot_script",
        str(HERE / "replay.lua"),
        "-keyboardprovider",
        "none",
        "-joystickprovider",
        "none",
        "-seconds_to_run",
        "4000",
    ]
    if args.watch:
        cmd.extend(["-window", "-throttle"])
    else:
        env.update(SDL_VIDEO_DRIVER="dummy", SDL_MAC_BACKGROUND_APP="1")
        cmd.extend(["-video", "none", "-sound", "none", "-nothrottle"])
    with tempfile.TemporaryDirectory() as tmp:
        receipt = Path(tmp) / "result.txt"
        env["KOF_RESULT"] = str(receipt)
        subprocess.run(cmd, env=env, cwd=tmp, check=True)
        result = (
            receipt.read_text().strip() if receipt.exists() else "Replay ended before validation."
        )
    print(result)
    if not result.startswith("PASS "):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
