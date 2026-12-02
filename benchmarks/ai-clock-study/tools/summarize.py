"""Verify the native replay, match endpoint images, and compare both cold-boot series."""

import csv
import hashlib
import json
from itertools import zip_longest
from pathlib import Path

from PIL import Image

from koflab.runtime import ROOT

D = Path(__file__).resolve().parent


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rows(name):
    with (D / (name + ".csv")).open() as source:
        for row in csv.reader(source):
            yield list(map(int, row))


def first_difference(left, right, columns, start=1):
    for a, b in zip(rows(left), rows(right)):
        if a[0] >= start and any(a[i] != b[i] for i in columns):
            return {"native_frame": a[0], "reference": a, "comparison": b}


def same_image(name, frame, reference):
    pixels = (D / f"{name}.{frame}.pixels").read_bytes()
    actual = Image.frombytes("RGB", (320, 224), pixels, "raw", "BGRX")
    with Image.open(ROOT / "benchmarks/ending-level8" / reference) as expected:
        return actual.tobytes() == expected.convert("RGB").tobytes()


# The opening images and work RAM match across the four cabinet clocks.
for suffix in (".4.pixels", ".124.pixels", ".ram"):
    assert len({sha(D / (name + suffix)) for name in ("repeat", "sec1", "hour", "day")}) == 1

result = {}
for name in ["repeat", "sec1", "hour", "day"]:
    count = 0
    first = None
    loss = None
    for base, run in zip_longest(rows("baseline"), rows(name)):
        assert base is not None and run is not None and base[:2] == run[:2]
        count += 1
        if base != run[:13] and first is None:
            first = {"native_frame": base[0], "reference": base, "comparison": run}
        p1, p2, phase, timer = run[6:10]
        if (
            run[13]
            and loss is None
            and (p1 >= 128 > p2 or (timer == 0 and phase & 31 == 3 and p1 < p2 < 128))
        ):
            loss = run
    assert count == 99853
    independent = "independent_" + name
    assert sha(D / (name + ".csv")) == sha(D / (independent + ".csv"))
    for frame in (4, 124, 92437, 99853):
        assert sha(D / f"{name}.{frame}.pixels") == sha(D / f"{independent}.{frame}.pixels")
    result[name] = {
        "frames": count,
        "independent_identical": True,
        "trace_sha256": sha(D / (name + ".csv")),
        "first_difference": first,
        "first_p1_defeat": loss,
        "boss_image_matches": same_image(name, 92437, "orochi-victory.png"),
        "credits_image_matches": same_image(name, 99853, "credits.png"),
    }
result["idle_checks"] = {}
for case in ("idle", "approach", "draw0", "draw255"):
    result["idle_checks"][case] = {
        label: first_difference("observe", case, cols)
        for label, cols in [("p2_anim", [3]), ("hp", [6, 7])]
    }
for name in ("repeat", "sec1"):
    other = "sec1" if name == "repeat" else "repeat"
    swap = "swap_" + name
    assert sum(1 for _ in rows(swap)) == 34600
    with (D / (swap + ".draws")).open() as stream:
        changes = [r for r in csv.reader(stream) if r[-1] != "nil"]
    expected_pair = ["10", "220"] if name == "repeat" else ["220", "10"]
    assert len(changes) == 1 and changes[0][0] == "32537" and changes[0][-2:] == expected_pair
    result["swap_" + name] = {
        label: first_difference("swap_" + name, other, cols, 32538)
        for label, cols in [("p2_anim", [3]), ("hp", [6, 7]), ("any", range(2, 14))]
    }
(D / "results.json").write_text(json.dumps(result, indent=2) + "\n")
