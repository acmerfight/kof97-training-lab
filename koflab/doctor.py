"""Exercise the Gym interface, deterministic round and same-process opponent transition."""

import subprocess

from stable_baselines3.common.env_checker import check_env

from .env import MASKS, SCRIPT, KofEnv
from .runtime import DEFAULT_MANIFEST, emulator, openings, rom_dir


def main():
    print(subprocess.check_output([emulator(), "-version"], text=True).strip())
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


if __name__ == "__main__":
    main()
