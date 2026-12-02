"""Original 350-frame greedy search for fights 1–18 of the Level 8 score route."""

import random
from concurrent.futures import ThreadPoolExecutor

from moves import PATS, extras


def grade(result):
    hp = result["hp"]
    enemy_hp = result["q"] if result["q"] < 128 else 0
    gain = result["end_score"] - result["start_score"]
    victory = 4000 + 100 * result["timer"] if result["status"] == "WIN" else 0
    return (
        hp * 125
        + (hp == 103) * 5000
        - enemy_hp * 94
        + gain * 0.72
        + 270 * min(3, result["landed"])
        + 550 * min(2, result["maxsuper"])
        + 45 * min(12, result["maxrush"])
        + victory
    )


def choose(state, patterns, horizon, trial):
    with ThreadPoolExecutor(5) as executor:
        results = executor.map(lambda pattern: trial(state, pattern, horizon), patterns)
        eligible = [r for r in results if r["status"] in ("CUT", "WIN")]
    return max(eligible, key=grade, default=None)


def search_prefix(stage, state, out, trial, record):
    segments = []
    previous = None
    for index in range(24):
        rng = random.Random(stage * 14171 + index * 273 + 51)
        patterns = [*PATS[:3], *rng.sample(PATS[30:100], 4), *rng.sample(extras, 2)]
        if previous:
            patterns.append(previous)
        if index % 2:
            patterns.extend([PATS[10], PATS[20]])
        horizon = 350
        winner = choose(state, patterns, horizon, trial)
        if winner is None:
            horizon = 150
            winner = choose(state, rng.sample(PATS, 30), horizon, trial)
        if winner is None:
            raise RuntimeError(f"No branch at fight {stage}, segment {index}")
        path = out / f"p{stage}d{index}"
        previous = winner["cfg"]
        saved = trial(state, previous, horizon, path)
        if any(saved[k] != winner[k] for k in ("status", "end_score", "hp", "q")):
            raise RuntimeError(f"Non-repeatable branch at {stage}.{index}")
        state = path.with_suffix(".sta")
        segments.append((path, saved))
        if saved["status"] == "WIN":
            record(stage, segments)
            return state
    raise RuntimeError(f"Exceeded horizon at fight {stage}")
