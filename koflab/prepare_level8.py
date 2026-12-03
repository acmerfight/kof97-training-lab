"""Reproduce the maximum-difficulty first bout using the original MVS service menu."""

import json
from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile

from .prepare_openings import capture, probe
from .runtime import ROOT, openings

MANIFEST = ROOT / "local/level8.toml"
TRACE = "fe81aef232ad27159f5b6a3886d3c8ade2cfb18711748a34e0e2a207ec609c26"


def prepare(manifest=MANIFEST):
    existing = manifest.exists()
    if existing:
        (opening,) = openings(manifest, "regression")
        observed = probe(opening, level=8)
    else:
        opening, opponent, trace = capture(("regression", 0), level=8)
        observed = (opponent, trace)
    if opening.source != "level8-v1-000" or observed != (16, TRACE):
        raise ValueError("Level 8 opening differs from the reference 120-frame visual trace")
    if existing:
        return opening
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=manifest.parent, delete=False) as out:
        out.write("[[opening]]\n")
        for key, value in asdict(opening).items():
            if value is None:
                continue
            out.write(f"{key} = {json.dumps(value)}\n")
    Path(out.name).replace(manifest)
    return opening


if __name__ == "__main__":
    opening = prepare()
    print(f"Verified LEVEL 8, Iori vs Mai: {MANIFEST}, local state SHA-256 {opening.sha256}")
