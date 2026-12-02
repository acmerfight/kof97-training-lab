"""Recompute the attack profile from the shared replay command's --audit output."""

import argparse
import csv
import json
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
HERE = Path(__file__).resolve().parent


def family(action):
    if 0x50 <= action <= 0x73:
        button, pose = divmod(action - 0x50, 9)
        return NORMALS[button + (0 if pose < 2 else 4 if pose == 8 else 8)]
    return next((name for low, high, name in SPECIALS if low <= action <= high), "")


def profile(combat, rounds):
    with combat.open() as stream:
        frames = [{k: int(v) for k, v in r.items()} for r in csv.DictReader(stream)]
    counts = Counter(attempts=0, unconfirmed=0, repeated=0, max_captures=0)
    contacts = Counter()
    for bout in rounds:
        previous_name = ""
        for name, group in groupby(
            frames[bout["start"] - 1 : bout["end"]], lambda row: family(row["p1_action"])
        ):
            if not name:
                continue
            damage = feedback = captured = False
            for row in group:
                previous = frames[max(0, row["frame"] - 2)]
                hp, old = row["p2_hp"], previous["p2_hp"]
                damage |= old < 128 and (hp < old or hp >= 128)
                feedback |= row["rush"] > previous["rush"] or row["score"] > previous["score"]
                captured |= 0xAA <= row["p1_action"] <= 0xB1
            counts["attempts"] += 1
            counts["unconfirmed"] += not (feedback or damage)
            counts["repeated"] += previous_name == name
            counts["max_captures"] += name == "MAX八稚女" and captured and damage
            if damage:
                contacts[name] += 1
            previous_name = name
    return dict(
        counts,
        contacts=dict(contacts),
        damaging_families=len(contacts),
        damaging_episodes=sum(contacts.values()),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    args = parser.parse_args()
    rounds = json.loads((HERE / "results.json").read_text())["final"]["rounds"]
    actual = profile(args.audit / "combat.csv", rounds)
    expected = json.loads((HERE / "attack-profile.json").read_text())["exhibition"]
    if actual != expected:
        raise ValueError(f"Attack profile differs: {actual}")
    print(json.dumps(actual, ensure_ascii=False))


if __name__ == "__main__":
    main()
