"""Verify the attack profile against native MAME combat frames."""

import csv
import json
import sys
from collections import Counter
from itertools import groupby
from pathlib import Path

NORMALS = [pose + button for pose in ("站", "蹲", "跳") for button in ("A", "B", "C", "D")]
SPECIALS = [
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
]


def family(action):
    if 0x50 <= action <= 0x73:
        button, pose = divmod(action - 0x50, 9)
        return NORMALS[button + (0 if pose < 2 else 4 if pose == 8 else 8)]
    return next((name for first, last, name in SPECIALS if first <= action <= last), "")


def calculate(combat, bouts):
    with combat.open() as stream:
        frames = [{k: int(v) for k, v in row.items()} for row in csv.DictReader(stream)]
    contacts = Counter()
    total = Counter()
    rounds = []
    for bout in bouts:
        counts = Counter()
        last_move = ""
        sequence = frames[bout["start"] - 1 : bout["end"]]
        for move, group in groupby(sequence, lambda row: family(row["p1_action"])):
            if not move:
                continue
            damage = feedback = capture = False
            for row in group:
                prev = frames[max(0, row["frame"] - 2)]
                hp = row["p2_hp"]
                damage |= prev["p2_hp"] < 128 and (hp < prev["p2_hp"] or hp >= 128)
                feedback |= row["rush"] > prev["rush"] or row["score"] > prev["score"]
                capture |= 0xAA <= row["p1_action"] <= 0xB1
            counts["attempts"] += 1
            counts["unconfirmed"] += not (damage or feedback)
            counts["repeated"] += move == last_move
            counts["damaging_episodes"] += damage
            counts["max_captures"] += move == "MAX八稚女" and damage and capture
            if damage:
                contacts[move] += 1
            last_move = move
        rounds.append(dict(stage=bout["stage"], **counts))
        total.update(counts)
    return dict(**total, damaging_families=len(contacts), contacts=dict(contacts)), rounds


if __name__ == "__main__":
    route = Path(__file__).resolve().parent
    bouts = json.loads((route / "results.json").read_text())["final"]["rounds"]
    expected = json.loads((route / "profile.json").read_text())
    measured, _ = calculate(Path(sys.argv[1]) / "combat.csv", bouts)
    if measured != expected:
        raise SystemExit(f"Profile diverged: {measured}")
    print("PASS attack counts, feedback, repeated moves and damaging move families")
