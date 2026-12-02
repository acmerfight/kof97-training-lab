import json

notation = {
    "flower": "2 1 4C",
    "flowerA": "2 1 4A",
    "oni": "6 2 3C",
    "oniA": "6 2 3A",
    "kot": "6 3 2 1 4D",
    "kotB": "6 3 2 1 4B",
    "fire": "2 3 6A",
    "waveC": "2 3 6C",
    "throw": "6C",
    "grab": "4 1 2 3 6A",
    "run": "6 5 6:14",
    "jumpC": "9:9 9C:7",
    "jumpD": "9:11 9D:6",
    "back": "4:6",
    "roll": "6:6 6AB",
    "low": "2B:4 2A:4",
    "heavy": "5C:4",
    "dream": "6A:4",
    "max": "5ABC:5 5:2",
    "super": "2 3 6 3 2 1 4C",
    "superA": "2 3 6 3 2 1 4A",
    "flame": "2 1 4 1 2 3 6C",
    "confirm": "5C:4 6A:3 2:2 3:2 6:2 3:2 2:2 1:2 4C:6",
    "lowSuper": "2B:4 2A:4 2:2 3:2 6:2 3:2 2:2 1:2 4A:6",
    "link": "5C:4 6A:3 2 1 4C",
    "rollGrab": "6AB:8 4 1 2 3 6A",
}


def lua(v):
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, (list, tuple)):
        return "{" + ",".join(lua(x) for x in v) + "}"
    if isinstance(v, dict):
        return "{" + ",".join(k + "=" + lua(x) for k, x in v.items()) + "}"
    return "nil" if v is None else str(v)


def config(seq, side=0, supermove=None, reach=120, period=2, approach=None, travel="run", delay=3):
    return {
        "seq": seq.split(),
        "side": side,
        "super": supermove,
        "reach": reach,
        "period": period,
        "approach": approach,
        "travel": travel,
        "delay": delay,
    }


def pool():
    easy = ["flower", "oni", "kot", "fire", "oniA", "flowerA", "kotB", "grab", "throw", "waveC"]
    patterns = [config(k, s) for s in [0, 1, -1] for k in easy]
    styles = [
        "flower",
        "oni",
        "kot",
        "flower oni",
        "grab flower",
        "link flower",
        "jumpC link flower",
        "low link",
        "jumpD heavy oni",
        "kot flower",
        "grab oni",
        "fire flower",
        "grab confirm",
        "flower flower oni",
        "rollGrab flower",
        "flowerA flower oni",
        "low flower",
        "jumpD kot",
        "flower kot",
        "link flowerA",
    ]
    patterns += [
        config(s, 0, sp, reach, period)
        for s in styles
        for sp, reach, period in [("super", 130, 2), ("confirm", 90, 2), ("superA", 195, 1)]
    ]
    patterns += [
        config(s, side, "super", 150, 3)
        for side in (1, -1)
        for s in ("flower", "oni", "kot", "flower oni", "link flower")
    ]
    patterns += [
        config(s, 0, "confirm", 125, 2, 130, tr)
        for tr in ("run", "jumpC", "roll")
        for s in ("flower", "grab flower", "link", "oni")
    ]
    patterns += [config(s, 0, "flame", 190, 2) for s in ("flower", "oni", "kot", "grab flower")]
    return patterns


FIELDS = [
    "op",
    "hp",
    "q",
    "timer",
    "kind",
    "frames",
    "start_score",
    "end_score",
    "maxrush",
    "chains",
    "longchains",
    "hits",
    "supers",
    "landed",
    "maxsuper",
    "initial_hp",
    "process_frames",
]
PATS = pool()
extras = []
for seq in [
    "flower",
    "oni",
    "kot",
    "grab flower",
    "low link",
    "jumpC flower",
    "flower oni",
    "fire link",
    "low flower",
    "link flower",
    "grab oni",
]:
    for sup in ["confirm", "lowSuper", "super", "flame"]:
        x = config(seq, 0, sup, 150, 2)
        x["burst"] = 3
        extras.append(x)
PATS += extras
