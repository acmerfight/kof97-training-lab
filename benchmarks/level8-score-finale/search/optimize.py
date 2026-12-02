"""Beam search on the last five opponents, keeping two different promising fight states."""

import csv
import json
import os
import random
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from moves import FIELDS, PATS, config, lua, notation
from prefix import search_prefix

from koflab.runtime import ROOT, mame_command, openings
from koflab.vision import motion

HERE = Path(__file__).resolve().parent
OUT: Path
MOVE = dict(notation)
MOVE.update(
    jabSuper="2B:3 2A:3 2 3 6 3 2 1 4C:6",
    closeSuper="5C:3 6A:3 2 3 6 3 2 1 4A:6",
    jumpLink="9:8 9C:7 5C:4 6A:3 2 1 4C",
    rushLink="6 5 6:9 5C:3 6A:3 2 1 4C",
    lowFlower="2B:3 2A:3 2 1 4A",
    jumpLow="9:7 9D:5 2B:3 2A:3",
    grabLink="4 1 2 3 6A:6 5C:4 6A:3 2 1 4C",
)


def trial(start, cfg, horizon, save=None):
    with tempfile.TemporaryDirectory() as td:
        c = Path(td) / "cfg.lua"
        c.write_text("return " + lua(cfg))
        env = dict(
            os.environ,
            SDL_VIDEO_DRIVER="dummy",
            SDL_MAC_BACKGROUND_APP="1",
            TZ="Asia/Shanghai",
            OUT=str(OUT),
            CAND=str(c),
            HORIZON=str(horizon),
        )
        if save:
            env["SAVE_PREFIX"] = str(save)
        p = subprocess.run(
            mame_command(None, HERE / "trial.lua")
            + ["-state", str(start), "-rtc", "20261202095905", "-seconds_to_run", "4200"],
            cwd=td,
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=80,
        )
        status, *values = next(
            l.split()[1:] for l in p.stdout.splitlines() if l.startswith("RESULT ")
        )
        r = dict(zip(FIELDS, map(int, values), strict=True), status=status, cfg=cfg)
        for l in p.stdout.splitlines():
            if l.startswith("NEXT "):
                r["next_frame"], r["next_op"], r["next_score"] = map(int, l.split()[1:])
        return r


def pool(rng, prior):
    opts = [
        config("flower"),
        config("oni"),
        config("flower kot", 0, "superA", 195, 1),
        config("link flower", 0, "confirm", 150, 2),
        config("flower", 0, "flame", 180, 2),
    ]
    if prior:
        opts.append(prior)
    for seq in rng.sample(
        [
            "jumpLink flower",
            "rushLink flower",
            "grabLink",
            "lowFlower flower",
            "jumpLow oni",
            "lowFlower kot",
            "grab flower",
            "jumpC closeSuper",
            "flower oni",
            "low link",
            "fire grab",
            "grab oni",
            "jumpD kot",
        ],
        6,
    ):
        c = config(
            seq,
            0,
            rng.choice(["superA", "flame", "jabSuper", "closeSuper"]),
            rng.choice([100, 135, 190]),
            rng.choice([1, 2, 3]),
            delay=rng.choice([1, 3, 5, 8]),
        )
        c["react"] = rng.choice(["superA", "super", "closeSuper"])
        c["burst"] = 1
        opts.append(c)
    return opts + rng.sample(PATS[30:], 4)


@dataclass
class Branch:
    state: Path
    segments: list


def rank(b, r, initial):
    q = max(0, r["q"]) if r["q"] < 128 else 0
    win = r["status"] == "WIN"
    prev = [s for _, s in b.segments]
    high = max([r["maxrush"]] + [s["maxrush"] for s in prev])
    land = sum(s["landed"] for s in prev) + r["landed"]
    return (
        r["end_score"]
        - initial
        + 100 * r["timer"]
        + 105 * r["hp"]
        + 12500 * (r["hp"] == 103)
        - 115 * q
        + 430 * min(6, land)
        + 1050 * max(0, high - 7)
        + 2400 * (r["maxsuper"] > 0)
        + 1850 * win
    )


def record(stage, segments):
    off = 0
    changes = []
    for path, v in segments:
        changes += [(off + int(f), m) for f, m in csv.reader(path.with_suffix(".inputs").open())]
        off += v["frames"]
    r = dict(segments[-1][1])
    r["frames"] = off
    if "next_frame" in r:
        r["next_frame"] += off - segments[-1][1]["frames"]
    r["maxrush"] = max(v["maxrush"] for _, v in segments)
    for k in ["landed", "supers", "maxsuper", "longchains", "chains", "hits"]:
        r[k] = sum(v[k] for _, v in segments)
    (OUT / f"{stage:02d}.json").write_text(json.dumps(r))
    (OUT / f"{stage:02d}-segments.json").write_text(json.dumps([s for _, s in segments]))
    (OUT / f"{stage:02d}.inputs").write_text("".join(f"{f},{m}\n" for f, m in changes))
    return r


def search(stage, start):
    parents = [Branch(start, [])]
    wins = []
    rng = random.Random(20261202 + stage)
    init = None
    horizon = 360
    for depth in range(13):
        jobs = [
            (b, c)
            for b in parents
            for c in pool(rng, b.segments[-1][1]["cfg"] if b.segments else None)
        ]
        with ThreadPoolExecutor(7) as ex:
            res = list(ex.map(lambda j: trial(j[0].state, j[1], horizon), jobs))
        if init is None:
            init = res[0]["start_score"]
        ranked = sorted(
            [
                (rank(b, r, init), b, r)
                for (b, c), r in zip(jobs, res)
                if r["status"] in ("WIN", "CUT")
            ],
            key=lambda x: x[0],
            reverse=True,
        )
        for score, b, r in ranked:
            if r["status"] == "WIN":
                wins.append((score, b, r, horizon))
        if wins and (
            depth >= 8
            or not ranked
            or max(x[0] for x in wins) > ranked[0][0]
            or max(x[2]["hp"] for x in wins) == 103
            and depth >= 4
        ):
            break
        parents = []
        seen = set()
        for score, b, r in ranked:
            key = (r["hp"], r["q"], r["end_score"], r["timer"])
            if r["status"] != "CUT" or key in seen:
                continue
            seen.add(key)
            pref = OUT / f"b{stage}d{depth}k{len(parents)}"
            saved = trial(b.state, r["cfg"], horizon, pref)
            assert all(saved[k] == r[k] for k in ("end_score", "hp", "q", "frames"))
            parents.append(Branch(pref.with_suffix(".sta"), b.segments + [(pref, saved)]))
            if len(parents) == 2:
                break
        if not parents:
            break
    if not wins:
        raise ValueError(f"no winner {stage}")
    _, b, r, h = max(wins, key=lambda item: item[0])
    dest = OUT / f"w{stage}"
    saved = trial(b.state, r["cfg"], h, dest)
    assert (saved["hp"], saved["end_score"]) == (r["hp"], r["end_score"])
    row = record(stage, b.segments + [(dest, saved)])
    print(
        stage, row["hp"], row["timer"], row["end_score"], row["maxrush"], row["landed"], flush=True
    )
    return dest.with_suffix(".sta")


def main():
    import argparse

    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--from-opening", action="store_true", help="Also rediscover all inputs for fights 1–18"
    )
    args = parser.parse_args()
    OUT = args.out.resolve()
    OUT.mkdir(parents=True)
    bench = HERE.parent
    moves = {
        side + name: motion(seq, side == "R") for side in ("L", "R") for name, seq in MOVE.items()
    }
    (OUT / "moves.lua").write_text("return " + lua(moves))
    (opening,) = openings(ROOT / "local/level8.toml", "regression")
    if args.from_opening:
        state = opening.path().resolve()
        cut = 0
        first = 1
    else:
        first = 19
        receipt = OUT / "checkpoint.txt"
        state = OUT / "stage19.sta"
        cut = json.loads((bench / "results.json").read_text())["final"]["rounds"][18]["start"]
        env = dict(
            os.environ,
            SDL_VIDEO_DRIVER="dummy",
            SDL_MAC_BACKGROUND_APP="1",
            TZ="Asia/Shanghai",
            KOF_REPLAY=str(bench),
            KOF_CHECKPOINT_FILE=str(state),
            KOF_CHECKPOINT_FRAME=str(cut),
            KOF_RESULT=str(receipt),
        )
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                mame_command(opening, bench / "replay.lua")
                + ["-rtc", "20261202095905", "-seconds_to_run", "2000"],
                env=env,
                cwd=tmp,
                check=True,
            )
        if (
            not receipt.is_file()
            or receipt.read_text().strip() != "PASS stage 19 opening"
            or not state.is_file()
        ):
            raise RuntimeError("Failed to recreate stage 19")
    reference = json.loads((bench / "finish-moves.json").read_text())
    with (bench / "inputs.csv").open() as f:
        inputs = {int(r["frame"]): int(r["mask"]) for r in csv.DictReader(f)}
    reference.update(json.loads((HERE / "prefix-moves.json").read_text()))
    previous = 0
    for stage in range(first, 24):
        if stage < 19:
            state = search_prefix(stage, state, OUT, trial, record)
        else:
            state = search(stage, state)
        segments = json.loads((OUT / f"{stage:02d}-segments.json").read_text())
        chosen = [{"frames": s["frames"], "controls": s["cfg"]} for s in segments]
        if chosen != reference[str(stage)]:
            raise RuntimeError(f"Stage {stage} selected different controls")
        changes = {int(f): int(m) for f, m in csv.reader((OUT / f"{stage:02d}.inputs").open())}
        length = sum(s.get("next_frame", s["frames"]) for s in segments)
        masks = []
        for t in range(1, length + 1):
            masks.append(previous)
            previous = changes.get(t, previous)
        seam = 0
        for seg in segments:
            seam += seg.get("next_frame", seg["frames"])
            if seg["status"] == "CUT":
                masks[seam - 1] = 0
        expected = 0
        for i, mask in enumerate(masks, 1):
            expected = inputs.get(cut + i, expected)
            if mask != expected:
                raise RuntimeError(f"Input differs at frame {cut + i}")
        cut += length
    print(f"PASS fights {first}–23: all selected controls and joystick frames match")


if __name__ == "__main__":
    main()
