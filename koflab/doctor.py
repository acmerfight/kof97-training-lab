"""Exercise the Gym interface, deterministic round and same-process opponent transition."""

import argparse
import subprocess
import tomllib
from collections import Counter
from contextlib import closing
from pathlib import Path

from stable_baselines3.common.env_checker import check_env

from .env import MASKS, SCRIPT, KofEnv
from .prepare_openings import probe
from .runtime import DEFAULT_MANIFEST, FORMAL_MANIFEST, emulator, openings, rom_dir
from .vision import VisionEnv


def verify_regression():
    version = subprocess.check_output([emulator(), "-version"], text=True).strip()
    if version.split()[0] != "0.289":
        raise RuntimeError(f"Expected MAME 0.289, got {version}")
    print(version)
    subprocess.run([emulator(), "kof97", "-rompath", str(rom_dir()), "-verifyroms"], check=True)
    env = KofEnv(openings(DEFAULT_MANIFEST, "regression"))
    try:
        check_env(env, warn=True)
        env.reset(seed=97)
        game = env.game
        first_id, phase = game.obs.opponent_id, game.obs.phase_raw
        step = 0
        while True:
            _, _, terminated, truncated, info = env.step(SCRIPT[step % len(SCRIPT)])
            step += 1
            if terminated or truncated:
                break
        result = (info["frames"], info["winner"], info["p1_hp"], info["p2_hp"])
        if result != (1734, "p1", 56, 0):
            raise RuntimeError(f"Unexpected fixed-opening verdict: {result}")
        print("Verified Gym and round:", result)
        arrival = None
        while game.frames < 4000:
            mask = (
                0
                if arrival is None
                else MASKS[SCRIPT[((game.frames - arrival) // 4) % len(SCRIPT)]]
            )
            obs = game.follow(mask)
            if arrival is None and obs.opponent_id != first_id and obs.phase_raw == phase:
                arrival = game.frames
                hp = obs.p2_raw
            elif arrival is not None and obs.p2_raw < hp:
                if (arrival, game.frames, obs.p2) != (2777, 2802, 97):
                    raise RuntimeError("Unexpected next-opponent trajectory")
                print("Verified Mai → King, first hit:", arrival, game.frames, obs.p2)
                return
        raise RuntimeError("Next opponent did not enter and take damage")
    finally:
        env.close()


def verify_formal(manifest):
    with manifest.open("rb") as stream:
        data = tomllib.load(stream)
    level = data.get("difficulty", 4)  # Historical manifests predate the difficulty field.
    captures = {r["name"]: r for r in data.get("verification", [])}
    seen = {}
    for split in ("train", "validation", "test"):
        counts = Counter()
        pool = openings(manifest, split)
        for opening in pool:
            opponent, trace = probe(opening, level=level)
            if trace in seen:
                raise ValueError(
                    f"Duplicate fixed-input trajectory: {opening.name} and {seen[trace]}"
                )
            seen[trace] = opening.name
            recorded = captures.get(opening.name)
            if recorded and (recorded["opponent"], recorded["trace_sha256"]) != (opponent, trace):
                raise ValueError(f"Reference trajectory changed: {opening.name}")
            counts[opponent] += 1
        print(f"{split}: {len(pool)} Level {level} openings; first opponents {dict(counts)}")
    with closing(VisionEnv(openings(manifest, "train"), task="route")) as env:
        check_env(env, warn=True)
    print("Verified visual Gym API, P1-only starts and disjoint replay traces")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=FORMAL_MANIFEST)
    parser.add_argument("--regression-only", action="store_true")
    args = parser.parse_args()
    verify_regression()
    if not args.regression_only:
        if not args.manifest.exists():
            parser.error("Prepare independent openings with python -m koflab.prepare_openings")
        verify_formal(args.manifest)


if __name__ == "__main__":
    main()
