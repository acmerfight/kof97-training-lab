"""Capture and verify single-player arcade openings using cabinet and P1 menu inputs."""

import hashlib
import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .runtime import (
    FORMAL_MANIFEST,
    ROOT,
    STATE_DIR,
    Opening,
    mame_command,
    openings,
    session,
    sha256,
)

# Preassign games before examining opponents or scores. One credit per clean process.
RECIPE = json.loads((ROOT / "configs/cold-boots.json").read_text())
SPLITS = ("train", "validation", "test")


def capture(entry, *, level=4):
    split, delay = entry
    if level not in (4, 8):
        raise ValueError("Supported cabinet recipes are Level 4 and Level 8")
    source = f"boot-v1-{delay:03d}" if level == 4 else f"level8-v1-{delay:03d}"
    states = Path(os.getenv("KOF97_STATES", STATE_DIR)).resolve()
    states.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=states) as scratch:
        file = Path(scratch) / "opening.sta"
        env = {
            **os.environ,
            "SDL_VIDEO_DRIVER": "dummy",
            "SDL_MAC_BACKGROUND_APP": "1",
            "KOF97_BOOT_DELAY": str(delay),
            "KOF97_OPENING_OUTPUT": str(file),
        }
        clock_args = []
        if level == 8:
            # The RTC is consulted during cold boot; equal HUD pixels alone
            # did not guarantee the same CPU behaviour in the late fights.
            env["TZ"] = "Asia/Shanghai"
            clock_args = ["-rtc", "20261202095905"]
            settings = ROOT / "benchmarks/ending-level8/settings.lua"
            subprocess.run(
                mame_command(None, settings, save_nvram=True)
                + ["-rtc", "20261202095903", "-seconds_to_run", "40"],
                cwd=scratch,
                env=env,
                stdout=subprocess.DEVNULL,
                check=True,
                timeout=120,
            )
            backup = Path(scratch) / "nvram/kof97/saveram"
            if sha256(backup) != "6cbb506484efb325bd1dbd10a50b91d4987328930bf0c9ef1e8088f6a039c5fe":
                raise RuntimeError("Cabinet NVRAM differs after Level 8 service-menu setup")
        subprocess.run(
            mame_command(None, ROOT / "koflab/opening.lua")
            + clock_args
            + ["-seconds_to_run", "110"],
            cwd=scratch,
            env=env,
            stdout=subprocess.DEVNULL,
            check=True,
            timeout=120,
        )
        if not file.is_file():
            raise RuntimeError(f"{source} failed to reach an ordinary Iori start")
        digest = sha256(file)
        filename = f"{source}-{digest[:16]}.sta"
        dest = states / filename
        try:
            os.link(file, dest)
        except FileExistsError:
            pass  # Concurrent capture of the same content. Verify it below.
        if sha256(dest) != digest:
            raise ValueError(f"Stored state digest mismatch: {dest}")
    opening = Opening(source, source, split, filename, digest)
    opponent, trace = probe(opening, level=level)
    return opening, opponent, trace


def probe(opening, *, level=4):
    """Replay two seconds of neutral input. Pixels are hashed before policy resizing."""
    trace = hashlib.sha256()
    with session(opening, route=True, visual=True) as game:
        if game.difficulty != level or game.obs.timer_raw != 0x60 or not game.route_from_start:
            raise ValueError(f"Unexpected difficulty or opening clock: {opening.name}")
        opponent = game.obs.opponent_id
        trace.update(game.obs.pixels)
        for _ in range(12):
            obs, _, verdict, _ = game.step_result(0, frames=10)
            if verdict:
                raise ValueError(f"Unexpected early verdict: {opening.name}")
            trace.update(obs.pixels)
    return opponent, trace.hexdigest()


def main():
    manifest = FORMAL_MANIFEST
    if manifest.exists():
        for split in SPLITS:
            openings(manifest, split)
        print(f"Verified existing splits in {manifest}")
        return
    with ThreadPoolExecutor(max_workers=2) as executor:
        rows = list(executor.map(capture, [(r["split"], r["delay"]) for r in RECIPE]))
    for (opening, opponent, trace), expected in zip(rows, RECIPE, strict=True):
        if (opponent, trace) != (expected["opponent"], expected["trace_sha256"]):
            raise RuntimeError(f"Cold boot differs from reference replay: {opening.name}")
    if len({row[2] for row in rows}) != len(rows):
        raise RuntimeError("Duplicate 120-frame visual trajectories in generated openings")
    lines = ["# Local MAME captures. Input recipe in koflab/opening.lua."]
    for opening, opponent, trace in rows:
        lines.extend(["", "[[opening]]"])
        lines.extend(f"{key} = {json.dumps(value)}" for key, value in vars(opening).items())
        lines.extend(
            [
                "",
                "[[verification]]",
                f'name = "{opening.name}"',
                f"opponent = {opponent}",
                f'trace_sha256 = "{trace}"',
            ]
        )
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=manifest.parent, delete=False) as out:
        out.write("\n".join(lines) + "\n")
    temp = Path(out.name)
    try:
        for split in SPLITS:
            openings(temp, split)
        try:
            os.link(temp, manifest)
        except FileExistsError:
            for split in SPLITS:
                openings(manifest, split)
    finally:
        temp.unlink()
    print(f"Prepared {len(rows)} starts in {manifest}")


if __name__ == "__main__":
    main()
