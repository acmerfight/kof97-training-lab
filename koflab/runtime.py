"""Local assets and the pinned MAME bridge, shared by evaluation and training."""

import hashlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVISION = "2f4724691ede9d2f52eb45a2ac47459e65d0f28a"
DEFAULT_MANIFEST = ROOT / "configs/openings.toml"
STATE_DIR = Path.home() / "Library/Application Support/KOF97-MAME/sta/kof97"


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class Opening:
    name: str
    source: str
    split: str
    file: str
    sha256: str

    def path(self):
        return Path(os.getenv("KOF97_STATES", STATE_DIR)) / self.file


def openings(manifest, split):
    with Path(manifest).open("rb") as stream:
        entries = [Opening(**item) for item in tomllib.load(stream)["opening"]]
    if len({o.name for o in entries}) != len(entries):
        raise ValueError("Duplicate opening names")
    seen = {}
    for o in entries:
        if o.split not in {"train", "validation", "test", "regression"}:
            raise ValueError(f"Unknown split: {o.split}")
        if not o.source.strip() or Path(o.file).name != o.file:
            raise ValueError(f"Expected source game ID and local save filename: {o.name}")
        for key in (("source", o.source), ("sha256", o.sha256)):
            if seen.setdefault(key, o.split) != o.split:
                raise ValueError(f"Opening leaks across splits: {o.name}")
    chosen = [o for o in entries if o.split == split]
    if not chosen:
        raise ValueError(f"No openings in {split!r} split of {manifest}")
    for o in chosen:
        if sha256(o.path()) != o.sha256:
            raise ValueError(f"Save digest mismatch: {o.name}")
    return chosen


def emulator():
    candidates = [
        os.getenv("KOF97_MAME"),
        ROOT / "kof97-rl/.venv/bin/mame",
        "/opt/homebrew/bin/mame",
        shutil.which("mame"),
    ]
    for p in candidates:
        if p and os.access(p, os.X_OK):
            return str(Path(p).resolve())
    raise FileNotFoundError("Set KOF97_MAME to the MAME 0.289 executable")


@cache
def bridge():
    directory = ROOT / "local/bridge"
    spec = importlib.util.spec_from_file_location("kof97_bridge", directory / "kof97.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def rom_dir():
    return Path(os.getenv("KOF97_ROMS", Path.home() / "Downloads")).resolve()


@contextmanager
def session(opening):
    module = bridge()
    with tempfile.TemporaryDirectory(prefix="koflab-") as working:
        command = [
            emulator(),
            "kof97",
            "-rompath",
            str(rom_dir()),
            "-state",
            str(opening.path().resolve()),
            "-skip_gameinfo",
            "-noautoframeskip",
            "-frameskip",
            "0",
            "-nonvram_save",
            "-autoboot_delay",
            "0",
            "-autoboot_script",
            str(ROOT / "local/bridge/step.lua"),
            "-video",
            "none",
            "-sound",
            "none",
            "-nothrottle",
            "-keyboardprovider",
            "none",
            "-joystickprovider",
            "none",
        ]

        def start():
            return subprocess.Popen(
                command,
                cwd=working,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                env={**os.environ, "SDL_VIDEO_DRIVER": "dummy", "SDL_MAC_BACKGROUND_APP": "1"},
            )

        game = module.Round(start)
        try:
            game.reset()
            yield game
        finally:
            game.close()
