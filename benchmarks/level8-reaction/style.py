"""Verify variation against a continuous MAME combat.csv produced by replay.py --audit."""

import argparse
import csv
import itertools
import json
from pathlib import Path


def family(action):
    if 0x50 <= action <= 0x73:
        button, pose = divmod(action - 0x50, 9)
        posture = "站" if pose < 2 else "蹲" if pose == 8 else "跳"
        return posture + "ABCD"[button]
    for first, last, name in (
        (0x74, 0x76, "CD"),
        (0x80, 0x85, "鬼烧"),
        (0x86, 0x8C, "琴月阴"),
        (0x8D, 0x98, "葵花"),
        (0x99, 0x9C, "暗勾手"),
        (0x9D, 0x9F, "屑风"),
        (0xA0, 0xA6, "八稚女"),
        (0xA7, 0xB2, "MAX八稚女"),
        (0xB3, 0xB4, "梦弹"),
        (0xB5, 0xB6, "轰斧"),
        (0xB7, 0xB8, "百合折"),
        (0xB9, 0xBB, "普通投"),
        (0xC0, 0xC9, "八酒杯"),
        (0xCA, 0xCE, "MAX八酒杯"),
    ):
        if first <= action <= last:
            return name
    return ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("combat", type=Path)
    args = parser.parse_args()
    summary = json.loads((Path(__file__).parent / "summary.json").read_text())
    with args.combat.open() as stream:
        frames = [{k: int(v) for k, v in r.items()} for r in csv.DictReader(stream)]
    repeats = attacks = unconfirmed = 0
    for bout in summary["rounds"]:
        sequence = []
        for name, span in itertools.groupby(
            frames[bout["start"] - 1 : bout["end"]], key=lambda row: family(row["p1_action"])
        ):
            if not name:
                continue
            feedback = False
            for row in span:
                old = frames[max(0, row["frame"] - 2)]
                damage = old["p2_hp"] < 128 and (row["p2_hp"] < old["p2_hp"] or row["p2_hp"] >= 128)
                feedback |= damage or row["rush"] > old["rush"] or row["score"] > old["score"]
            sequence.append(name)
            unconfirmed += not feedback
        runs = [len(list(group)) for _, group in itertools.groupby(sequence)]
        if max(runs) != bout["streak"] or max(runs) > 3:
            raise SystemExit(f"Unexpected attack streak in bout {bout['stage']}")
        attacks += len(sequence)
        repeats += len(sequence) - len(runs)
    result = (attacks, repeats, unconfirmed)
    if result != (summary["attempts"], summary["repeated"], summary["unconfirmed"]):
        raise SystemExit(f"Attack totals differ: {result}")
    print(
        f"PASS 23 streak limits, {attacks} attack episodes, {repeats} repeats, {unconfirmed} without feedback"
    )


if __name__ == "__main__":
    main()
