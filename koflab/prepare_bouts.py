"""Rebuild all 23 Level 8 single-bout training starts from the verified arcade replay."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .prepare_level8 import TRACE
from .prepare_openings import capture
from .runtime import (
    BOUT_MANIFEST,
    ROOT,
    STATE_DIR,
    Opening,
    mame_command,
    openings,
    session,
    sha256,
)

ROUTE = ROOT / "benchmarks/level8-strategy-fusion/orochi-eleven"
REFERENCE = ROOT / "configs/bouts-level8.json"


def verify_bout(opening, expected):
    with session(opening, route=True, visual=True) as game:
        obs = game.obs
        if game.round_index + 1 != expected["member"]:
            raise ValueError(f"Team round differs at {opening.name}")
        trace = hashlib.sha256(obs.pixels)
        actual = (
            obs.opponent_id,
            obs.p1,
            obs.p2,
            obs.stocks,
            obs.power_gauge,
            obs.max_active,
            obs.timer_raw,
        )
        if actual != tuple(
            expected[k]
            for k in ("opponent", "p1_hp", "p2_hp", "stocks", "power_gauge", "max_active", "timer")
        ):
            raise ValueError(f"Fighter, health, meter or clock differs at {opening.name}")
        for _ in range(12):
            obs, _, verdict, truncated = game.step_result(0, frames=10)
            if verdict or truncated:
                raise ValueError(f"Early termination at {opening.name}")
            trace.update(obs.pixels)
        if trace.hexdigest() != expected["trace_sha256"]:
            raise ValueError(f"Neutral 120-frame trace differs at {opening.name}")


def check_pool(manifest, reference):
    pool = openings(manifest, "practice")
    for opening, row in zip(pool, reference["bouts"], strict=True):
        if (opening.name, opening.source, opening.difficulty) != (
            f"bout-{row['stage']:02d}",
            reference["source"],
            8,
        ):
            raise ValueError(f"Unexpected practice opening: {opening.name}")
        verify_bout(opening, row)


def prepare(manifest=BOUT_MANIFEST):
    reference = json.loads(REFERENCE.read_text())
    for name, digest in reference["replay_sha256"].items():
        if sha256(ROUTE / name) != digest:
            raise ValueError(f"Changed practice source: {name}")
    if manifest.exists():
        check_pool(manifest, reference)
        return
    source, opponent, trace = capture(("regression", 0), level=8)
    if (source.source, opponent, trace) != (reference["source"], 16, TRACE):
        raise ValueError("Unexpected Level 8 source game")
    states = Path(os.getenv("KOF97_STATES", STATE_DIR)).resolve()
    with tempfile.TemporaryDirectory(dir=states) as tmp:
        work = Path(tmp)
        receipt = work / "result"
        shutil.copyfile(source.path(), work / "bout-01.sta")
        subprocess.run(
            mame_command(source, ROOT / "benchmarks/level8-score-finale/replay.lua")
            + ["-rtc", "20261202095905", "-seconds_to_run", "1800"],
            cwd=work,
            env={
                **os.environ,
                "SDL_VIDEO_DRIVER": "dummy",
                "SDL_MAC_BACKGROUND_APP": "1",
                "TZ": "Asia/Shanghai",
                "KOF_REPLAY": str(ROUTE),
                "KOF_BOUT_DIRECTORY": tmp,
                "KOF_RESULT": str(receipt),
            },
            check=True,
            timeout=600,
        )
        if receipt.read_text().strip() != "PASS Level 8, 23 wins, TOTAL SCORE 573100":
            raise RuntimeError("Source replay failed verification")
        lines = ["difficulty = 8"]
        for row in reference["bouts"]:
            name = f"bout-{row['stage']:02d}"
            captured = work / f"{name}.sta"
            digest = sha256(captured)
            filename = f"level8-{name}-{digest[:16]}.sta"
            dest = states / filename
            try:
                os.link(captured, dest)
            except FileExistsError:
                if sha256(dest) != digest:
                    raise ValueError(f"State digest mismatch: {dest}") from None
            opening = Opening(name, source.source, "practice", filename, digest, 8)
            verify_bout(opening, row)
            lines.extend(["", "[[opening]]"])
            lines.extend(
                f"{k} = {json.dumps(v)}" for k, v in vars(opening).items() if k != "difficulty"
            )
        manifest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=manifest.parent) as scratch:
            stage = Path(scratch) / "bouts.toml"
            stage.write_text("\n".join(lines) + "\n")
            try:
                os.link(stage, manifest)
            except FileExistsError:
                check_pool(manifest, reference)


if __name__ == "__main__":
    prepare()
    print(f"Verified 23 Level 8 practice bouts: {BOUT_MANIFEST}")
