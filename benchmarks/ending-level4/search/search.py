"""Historical fixed-input search for the Level 4 referee acceptance replays."""

import argparse
import concurrent.futures as cf
import json
import os
import random
import subprocess
import tempfile
from pathlib import Path

from koflab.runtime import DEFAULT_MANIFEST, Opening, mame_command, openings
from koflab.vision import COMMANDS

base = Path(__file__).resolve().parent
state = base / "progress.json"
progress = json.loads(state.read_text()) if state.exists() else []
commands = base / "commands.lua"
commands.write_text(
    "return {"
    + ",".join(
        "[" + str(i) + "]={" + ",".join(f"{{{mask},{frames}}}" for mask, frames in c.inputs) + "}"
        for i, c in enumerate(COMMANDS)
    )
    + "}"
)
D = {c.name: i for i, c in enumerate(COMMANDS)}


def run(start, seq, keep=None):
    with tempfile.TemporaryDirectory() as tmp:
        input = Path(tmp) / "script"
        input.write_text("".join(f"{v}\n" for v in seq))
        opt = Opening("qa", "qa", "regression", str(start), "")
        env = {
            **os.environ,
            "SDL_VIDEO_DRIVER": "dummy",
            "SDL_MAC_BACKGROUND_APP": "1",
            "CMDS": str(commands),
            "INPUTS": str(input),
            "OUT": str(keep or Path(tmp) / "qa"),
        }
        if keep:
            env["KEEP"] = "1"
        res = subprocess.run(
            mame_command(opt, base / "probe.lua"),
            check=True,
            env=env,
            cwd=tmp,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=90,
        )
        lines = res.stdout.decode(errors="replace").splitlines()
        op = next(l for l in lines if l.startswith("OPEN")).split()
        verdict = next(l for l in lines if l.startswith(("WIN", "LOSS", "CUT"))).split()
        return {
            "op": int(op[1]),
            "stage": int(op[5]),
            "initial_hp": int(op[2]),
            "result": verdict[0],
            "frame": int(verdict[1]),
            "p": int(verdict[2]),
            "q": int(verdict[3]),
            "n": int(verdict[4]),
            "log": lines,
        }


def allpatterns():
    pat = []
    for side in ("right", "left"):
        for move in [
            "aoihana_A",
            "aoihana_C",
            "oniyaki_C",
            "yamibarai_A",
            "kototsuki_D",
            "throw_C",
            "kuzukaze_A",
            "oniyaki_A",
            "kototsuki_B",
            "yamibarai_C",
            "goufu",
            "yuriori",
        ]:
            pat.append([D[side + "_" + move]])
        for cmd in ["down_D", "down_C", "CD", "C", "D"]:
            pat.extend(
                [
                    [D[side + "_run"], D[cmd], D["down"], D[cmd]],
                    [D[side], D[cmd], 0, D[cmd]],
                    [D["jump_" + side], D[cmd], 0, D[cmd]],
                ]
            )
        for prefix in ["run", "roll", "aoihana_C", "kuzukaze_A"]:
            for follow in ["aoihana_A", "oniyaki_C", "throw_C", "kototsuki_D"]:
                pat.append([D[side + "_" + prefix], D[side + "_" + follow]])
    pat.extend([[D["down_D"], D["down"]], [D["CD"], 0]])
    return pat


patterns = allpatterns()


def solve(start, bout):
    rng = random.Random(97 + bout)

    def repeat(x, n=1000):
        return (x * (1 + n // len(x)))[:n]

    def evalpattern(x):
        seq = repeat(x)
        r = run(start, seq)
        return seq[: r["n"]], r

    # Try the most common useful moves in both directions first.
    order = list(range(len(patterns)))
    order = (
        order[:14]
        + order[len(patterns) // 2 : len(patterns) // 2 + 14]
        + [
            i
            for i in order
            if i not in set(order[:14] + order[len(patterns) // 2 : len(patterns) // 2 + 14])
        ]
    )
    with cf.ThreadPoolExecutor(6) as ex:
        for j in range(0, len(order), 12):
            res = list(ex.map(evalpattern, [patterns[i] for i in order[j : j + 12]]))
            wins = [pair for pair in res if pair[1]["result"] == "WIN"]
            if wins:
                return max(wins, key=lambda pair: pair[1]["p"])
        print("SEARCH CHUNKS", bout, flush=True)
        # Branch over fixed joystick sequences. Each candidate is replayed from the exact same bout start.
        beams = [([], 0)]
        for depth in range(32):
            tries = []
            for path, _ in beams:
                for j in rng.sample(range(len(patterns)), min(32, len(patterns))):
                    pat = patterns[j]
                    duration = sum(sum(dt for _, dt in COMMANDS[k].inputs) for k in pat)
                    count = max(1, 128 // duration)
                    new = path + pat * count
                    tries.append(new)
            results = list(ex.map(lambda x: run(start, x), tries))
            wins = [(s[: r["n"]], r) for s, r in zip(tries, results) if r["result"] == "WIN"]
            if wins:
                return max(wins, key=lambda pair: pair[1]["p"])
            ranked = sorted(
                [(s, r) for s, r in zip(tries, results) if r["result"] == "CUT"],
                key=lambda sr: sr[1]["p"] - sr[1]["q"] + 0.05 * sr[1]["p"],
                reverse=True,
            )
            beams = []
            seen = set()
            for s, r in ranked:
                key = (r["p"], r["q"], r["frame"] // 32)
                if key in seen:
                    continue
                seen.add(key)
                beams.append((s, r["p"] - r["q"]))
                if len(beams) >= 2:
                    break
            if not beams:
                break
            print("chunk", bout, depth, beams[0][1], flush=True)
    raise RuntimeError("No win")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    (opening,) = openings(args.manifest, "regression")
    identity = base / "opening.sha256"
    if identity.exists() and identity.read_text().strip() != opening.sha256:
        raise ValueError("Use a fresh search directory for a different opening")
    if progress and not identity.exists() and args.manifest != DEFAULT_MANIFEST:
        raise ValueError("Unidentified existing search; use a fresh directory for this opening")
    identity.write_text(opening.sha256 + "\n")
    while len(progress) < 32:
        bout = len(progress)
        start = opening.path() if not bout else base / f"stage-{bout}.sta"
        if bout and progress[-1]["record"]["op"] == 30:
            break
        seq, r = solve(start, bout)
        dst = base / f"stage-{bout + 1}"
        r = run(start, seq, keep=dst)
        print(
            "RESULT",
            bout,
            r["op"],
            r["stage"],
            r["initial_hp"],
            r["frame"],
            r["p"],
            len(seq),
            r["log"][-3:],
            flush=True,
        )
        progress.append({"moves": seq, "record": r})
        state.write_text(json.dumps(progress))
        if not dst.with_suffix(".sta").exists():
            break
