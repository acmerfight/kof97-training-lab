"""Search for a time-over win from the same Orochi bout start."""

import itertools
import json
from concurrent.futures import ThreadPoolExecutor

from search import D, base, progress, run

start = base / "stage-22.sta"
seq = progress[-1]["moves"]
actions = [D[k] for k in ("down_left", "down_right", "left", "right", "down", "idle")]


def attempt(pair):
    n, a = pair
    candidate = seq[:n] + [a] * 1100
    r = run(start, candidate)
    if r["result"] == "WIN" and r["q"] < 128:
        return {"moves": candidate[: r["n"]], "record": r}


with ThreadPoolExecutor(5) as ex:
    for result in ex.map(attempt, itertools.product((128, 150, 100, 135, 80, 155), actions)):
        if result:
            (base / "time-win.json").write_text(json.dumps(result))
            print(result["record"])
            break
