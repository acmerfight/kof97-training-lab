"""Compare complete visual episodes, including resets, with and without prefetch."""

import hashlib
import json
from contextlib import closing

from koflab.runtime import BOUT_MANIFEST, FORMAL_MANIFEST, openings
from koflab.vision import COMMANDS, BoutOutcomeVisionEnv


def play(pool, task, prefetch):
    action = next(i for i, command in enumerate(COMMANDS) if command.name == "right_aoihana_A")
    records = []
    with closing(BoutOutcomeVisionEnv(pool, task=task, prefetch_openings=prefetch)) as env:
        for seed in (197, None, None, 297):
            obs, start = env.reset(seed=seed)
            digest = hashlib.sha256()
            digest.update(obs["frames"].tobytes())
            digest.update(obs["meter"].tobytes())
            while True:
                obs, reward, terminated, truncated, info = env.step(action)
                digest.update(obs["frames"].tobytes())
                digest.update(obs["meter"].tobytes())
                digest.update(
                    json.dumps([reward, terminated, truncated, info], sort_keys=True).encode()
                )
                if terminated or truncated:
                    records.append(
                        [start["opening"], info["frames"], info["reason"], digest.hexdigest()]
                    )
                    break
    return records


if __name__ == "__main__":
    results = {}
    for task, pool in (
        ("route", openings(FORMAL_MANIFEST, "train")),
        ("round", openings(BOUT_MANIFEST, "practice")),
    ):
        baseline = play(pool, task, False)
        assert play(pool, task, True) == baseline, f"Gameplay changed for {task}"
        results[task] = baseline
    print(json.dumps(results, indent=2))
