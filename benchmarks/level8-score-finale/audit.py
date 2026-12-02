"""Compare measured native awards and the per-fight RUSH and super statistics."""

import csv
import json
from collections import Counter


def family(action):
    for low, high, name in (
        (0xA0, 0xA6, "八稚女"),
        (0xA7, 0xB2, "MAX八稚女"),
        (0xC0, 0xC9, "八酒杯"),
        (0xCA, 0xCE, "MAX八酒杯"),
    ):
        if low <= action <= high:
            return name
    return ""


def audit(measured, reference):
    def read_rows(path):
        with path.open() as stream:
            return list(csv.DictReader(stream))

    awards = read_rows(measured / "awards.csv")
    if awards != read_rows(reference / "awards.csv"):
        raise ValueError("Native award events differ from awards.csv")
    totals = Counter()
    for r in awards:
        amount = int(r["amount"])
        if r["event"] == "round":
            hp = int(r["hp"])
            totals["life_bonus"] += 100 * ((hp + 9) // 10 if hp < 100 else hp - 90)
            totals["time_bonus"] += 100 * int(format(int(r["time"]), "x"))
            totals["perfect_bonus"] += 10000 * bool(int(r["phase"]) & 64)
        elif r["event"] == "attack":
            totals["hit_points"] += amount
        elif r["event"] == "straight":
            totals["straight_bonus"] += amount
    expected = json.loads((reference / "results.json").read_text())["final"]
    if sum(totals.values()) != expected["totals"]["score"] or any(
        totals[k] != expected["totals"][k] for k in totals
    ):
        raise ValueError(f"Score breakdown differs: {totals}")
    frames = read_rows(measured / "combat.csv")
    for bout in expected["rounds"]:
        seq = frames[bout["start"] - 1 : bout["end"]]
        old_hp = int(seq[0]["p2_hp"])
        peak = previous_rush = 0
        previous_family = ""
        landed = False
        chains = []
        casts = Counter()
        hits = Counter()
        for f in seq:
            rush, action, hp = (int(f[k]) for k in ("rush", "p1_action", "p2_hp"))
            rush = 10 * (rush >> 4) + (rush & 15)
            if rush < previous_rush or rush == 0:
                if peak:
                    chains.append(peak)
                peak = 0
            if rush < 70:
                peak = max(peak, rush)
            current = family(action)
            if current != previous_family:
                landed = False
                if current:
                    casts[current] += 1
            damage = old_hp < 128 and (hp < old_hp or hp >= 128)
            capture = 0xAA <= action <= 0xB1
            if current and not landed and damage and (rush or capture):
                hits[current] += 1
                landed = True
            old_hp, previous_family, previous_rush = hp, current, rush
        if peak:
            chains.append(peak)
        actual = {"casts": dict(casts), "landed": dict(hits), "max_combo": max(chains, default=0)}
        for k, n in (("chains", 2), ("five", 5), ("eight", 8)):
            actual[k] = sum(c >= n for c in chains)
        if any(v != bout[k] for k, v in actual.items()):
            raise ValueError(f"Combat statistics differ at fight {bout['stage']}: {actual}")
    print(f"PASS native awards and 23 fight statistics: {measured}")
