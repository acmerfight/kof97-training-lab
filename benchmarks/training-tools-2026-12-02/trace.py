"""Time a deterministic MAME action trace and hash every policy observation and outcome."""

import hashlib
import json
from contextlib import closing
from time import perf_counter

from koflab.runtime import DEFAULT_MANIFEST, openings
from koflab.vision import COMMANDS, VisionEnv

COMMAND_NAMES = (
    "right_yamibarai_A",
    "idle",
    "right_run",
    "left_aoihana_C",
    "right_kototsuki_B",
    "down_A",
    "right_yaotome_C",
    "right",
)


class TimedVisionEnv(VisionEnv):
    command_seconds = 0.0
    vision_seconds = 0.0

    def _fight_action(self, action):
        start = perf_counter()
        result = super()._fight_action(action)
        self.command_seconds += perf_counter() - start
        return result

    def _observation(self):
        start = perf_counter()
        result = super()._observation()
        self.vision_seconds += perf_counter() - start
        return result


def measure():
    pool = openings(DEFAULT_MANIFEST, "regression")
    indices = {c.name: i for i, c in enumerate(COMMANDS)}
    actions = [indices[name] for name in COMMAND_NAMES]
    digest = hashlib.sha256()
    with closing(TimedVisionEnv(pool, task="route")) as env:
        env.reset(seed=97)
        for index in range(144):
            if index == 16:
                env.command_seconds = env.vision_seconds = 0.0
                first_frame, first_request = env.game.frames, env.game.steps
                start = perf_counter()
            obs, reward, done, cap, info = env.step(actions[index % len(actions)])
            digest.update(obs["frames"].tobytes())
            digest.update(obs["meter"].tobytes())
            digest.update(str((reward, done, cap, info["frames"])).encode())
            if done or cap:
                raise RuntimeError("Reference trace ended early")
        return {
            "seconds": perf_counter() - start,
            "decisions": 128,
            "frames": env.game.frames - first_frame,
            "requests": env.game.steps - first_request,
            "commands": env.command_seconds,
            "vision": env.vision_seconds,
            "trace_sha256": digest.hexdigest(),
        }


if __name__ == "__main__":
    print(json.dumps([measure() for _ in range(3)], indent=2))
