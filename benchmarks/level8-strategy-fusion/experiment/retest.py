"""Reproduce the six held-out fights for four policies on the original arcade program."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1]
REF = BENCH / "level8-player-tactics"
sys.path.insert(0, str(BENCH / "level8-score-finale"))
import replay

def lua(value):
    if isinstance(value, dict):
        return "{" + ",".join(f"{key}={lua(v)}" for key, v in value.items()) + "}"
    if isinstance(value, list):
        return "{" + ",".join(map(lua, value)) + "}"
    if isinstance(value, str):
        return json.dumps(value)
    return "nil" if value is None else str(value)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roms", required=True, type=Path)
    parser.add_argument("--mame", default=shutil.which("mame") or "mame")
    args = parser.parse_args()
    roms = args.roms.resolve()
    if subprocess.check_output([args.mame, "-version"], text=True).split()[0] != "0.289":
        parser.error("Use MAME 0.289")
    study = json.loads((HERE / "feedback.json").read_text())
    starts = json.loads((REF / "results.json").read_text())["final"]["rounds"]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        env = dict(os.environ, TZ="Asia/Shanghai", SDL_VIDEO_DRIVER="dummy", SDL_MAC_BACKGROUND_APP="1")
        opening = replay.cold_opening(args.mame, roms, folder, env)
        stages = sorted({r["stage"] for r in study["held"]})
        targets = folder / "targets"
        targets.write_text("".join(f"{starts[n-1]['start']},{folder / f'stage{n}.sta'}\n" for n in stages))
        replay.run_mame(args.mame, roms, HERE / "saveopens.lua", folder,
                        dict(env, INPUTS=str(REF / "inputs.csv"), TARGETS=str(targets)), 4000,
                        "20261202095905", state=opening)
        for row in study["held"]:
            cfg = folder / "candidate.lua"
            cfg.write_text("return " + lua(study["locked"][row["mode"]]))
            cmd = [args.mame,"kof97","-noreadconfig","-rompath",str(roms),"-nonvram_save",
                   "-rtc","20261202095905","-skip_gameinfo","-nothrottle","-noautoframeskip",
                   "-frameskip","0","-video","none","-sound","none","-keyboardprovider","none",
                   "-joystickprovider","none","-autoboot_delay","0","-autoboot_script",str(HERE / "trial.lua"),
                   "-state",str(folder / f"stage{row['stage']}.sta"),"-seconds_to_run","4200"]
            cp = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, check=True,
                                env=dict(env, OUT=str(HERE), CAND=str(cfg), HORIZON="3900"))
            result = next(line.split() for line in cp.stdout.splitlines() if line.startswith("RESULT "))
            actual = (result[1], int(result[3]), int(result[4]), int(result[9])-int(result[8]))
            expected = (row["status"], row["hp"], row["q"], row["attack_score"])
            if actual != expected:
                raise SystemExit(f"Mismatch in fight {row['stage']}, {row['mode']}: {actual} vs {expected}")
            print(f"PASS fight {row['stage']} {row['mode']} {actual}", flush=True)

if __name__=="__main__":
    main()
