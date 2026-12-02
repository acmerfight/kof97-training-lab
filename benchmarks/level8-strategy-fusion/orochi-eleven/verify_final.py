"""Check Orochi's rush counter, meter spending and the MAX finisher from a fresh audit."""

import argparse
import csv
import itertools
import json
from pathlib import Path

from verify_style import calculate, family

ROUTE = Path(__file__).resolve().parent


def signed_hp(raw):
    return raw - 256 if raw >= 128 else raw


def verify(audit):
    reference = json.loads((ROUTE / "orochi.json").read_text())
    result = json.loads((ROUTE / "results.json").read_text())["final"]
    bout = result["rounds"][-1]
    with (audit / "combat.csv").open() as stream:
        rows = [
            {k: int(v) for k, v in row.items()}
            for row in csv.DictReader(stream)
            if bout["start"] <= int(row["frame"]) <= bout["end"]
        ]

    def require(test, message):
        if not test:
            raise ValueError(message)

    require(bout["op"] == 30 and bout["hp"] == 103, "Expected a full-health win over Orochi")
    require(
        [r["frame"] for r in rows] == list(range(bout["start"], bout["end"] + 1)),
        "Final bout has missing frames",
    )
    coins = []
    supers = []
    chain_hits = []
    max_hits = []
    for prev, row in itertools.pairwise(rows):
        frame = row["frame"]
        if prev["p1_stock"] > row["p1_stock"]:
            coins.append([frame, prev["p1_stock"], row["p1_stock"]])
        move = family(row["p1_action"])
        if move in {"MAX八稚女", "八稚女", "八酒杯", "MAX八酒杯"} and move != family(
            prev["p1_action"]
        ):
            supers.append([frame, move])
        if reference["chain_start"] <= frame <= reference["peak_frame"]:
            require(row["p1_max"] == 0 and row["rush"] > 0, "Broken or powered-up chain")
        if row["p2_hp"] == prev["p2_hp"]:
            continue
        hit = {
            "frame": frame,
            "before": signed_hp(prev["p2_hp"]),
            "after": signed_hp(row["p2_hp"]),
            "action": hex(row["p1_action"]),
        }
        if reference["chain_start"] <= frame <= reference["peak_frame"]:
            rush = 10 * (row["rush"] >> 4) + (row["rush"] & 15)
            chain_hits.append(dict(**hit, move=move, rush=rush))
        if frame >= reference["max_start"]:
            require(move == "MAX八稚女", "Different move caused damage after MAX started")
            max_hits.append(hit)
    lookup = {r["frame"]: r for r in rows}
    require(chain_hits == reference["chain_hits"], "Meterless chain damage or moves diverged")
    require(
        [h["rush"] for h in chain_hits] == list(range(1, reference["peak"] + 1))
        and reference["peak"] >= 10,
        "Expected at least ten uninterrupted hits",
    )
    require(
        reference["peak_frame"] < reference["reset"] < reference["activate"]
        and lookup[reference["reset"]]["rush"] == 0,
        "Counter did not reset before activation",
    )
    require(
        coins == [[reference["activate"], 2, 1], [reference["max_start"], 1, 0]],
        "Meter spending diverged",
    )
    require(
        all(row["p1_max"] == 0 for row in rows if row["frame"] < reference["activate"])
        and lookup[reference["activate"]]["p1_max"] == 1,
        "MAX activated early or failed to activate",
    )
    require(supers == [[reference["max_start"], "MAX八稚女"]], "Expected only the finishing super")
    require(
        max_hits == reference["max_hits"] and len(max_hits) == 9, "MAX damage sequence diverged"
    )
    require(
        max_hits[-1]["frame"] == bout["end"] == reference["ko"] and max_hits[-1]["after"] < 0,
        "Last MAX hit did not KO",
    )
    _, rounds = calculate(audit / "combat.csv", result["rounds"])
    require(rounds[-1] == reference["final_style"], "Final bout attack statistics diverged")
    print(
        f"PASS {reference['peak']} meterless hits, two final stock spends, nine MAX damage ticks and KO"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    verify(parser.parse_args().audit)
