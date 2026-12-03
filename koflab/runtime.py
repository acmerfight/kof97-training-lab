"""Local assets and the pinned MAME bridge, shared by evaluation and training."""

import hashlib
import importlib.util
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import tomllib
import traceback
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from functools import cache
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVISION = "2f4724691ede9d2f52eb45a2ac47459e65d0f28a"
DEFAULT_MANIFEST = ROOT / "configs/openings.toml"
BOUT_MANIFEST = ROOT / "local/bouts-level8.toml"
FORMAL_LEVEL = 8
FORMAL_MANIFEST = ROOT / "local/openings-level8.toml"
LEGACY_FORMAL_MANIFEST = ROOT / "local/openings.toml"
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
    difficulty: int | None = None

    def path(self):
        return Path(os.getenv("KOF97_STATES", STATE_DIR)) / self.file


def manifest_splits(manifest):
    with Path(manifest).open("rb") as stream:
        return {entry["split"] for entry in tomllib.load(stream)["opening"]}


def openings(manifest, split):
    with Path(manifest).open("rb") as stream:
        data = tomllib.load(stream)
    difficulty = data.get("difficulty")
    if Path(manifest).resolve() in {FORMAL_MANIFEST, BOUT_MANIFEST} and difficulty != FORMAL_LEVEL:
        raise ValueError(f"Formal RL requires a Level {FORMAL_LEVEL} manifest: {manifest}")
    entries = [Opening(**item, difficulty=difficulty) for item in data["opening"]]
    if len({o.name for o in entries}) != len(entries):
        raise ValueError("Duplicate opening names")
    seen = {}
    for o in entries:
        if o.split not in {"train", "validation", "test", "regression", "practice"}:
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


def provenance(manifest):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()

    return {
        "manifest_sha256": sha256(Path(manifest)),
        "bridge_revision": REVISION,
        "lock_sha256": sha256(ROOT / "uv.lock"),
        "git": git("rev-parse", "HEAD"),
        "dirty": bool(git("status", "--porcelain")),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "versions": {
            p: version(p)
            for p in (
                "torch",
                "stable-baselines3",
                "gymnasium",
                "numpy",
                "opencv-python-headless",
                "tensorboard",
            )
        },
        "runtime_sha256": {
            "mame_launcher": sha256(Path(emulator())),
            "base_bridge": sha256(ROOT / "local/bridge/kof97.py"),
            "round_bridge": sha256(ROOT / "local/bridge/step.lua"),
            "route_bridge": sha256(ROOT / "koflab/route.lua"),
        },
        "mame": subprocess.check_output([emulator(), "-version"], text=True).strip(),
        "rom_sha256": {name: sha256(rom_dir() / name) for name in ("kof97.zip", "neogeo.zip")},
    }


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


def mame_command(opening, script, *, save_nvram=False):
    return [
        emulator(),
        "kof97",
        "-noreadconfig",
        "-rompath",
        str(rom_dir()),
        *(["-state", str(opening.path().resolve())] if opening else []),
        "-skip_gameinfo",
        "-noautoframeskip",
        "-frameskip",
        "0",
        "-nvram_save" if save_nvram else "-nonvram_save",
        "-autoboot_delay",
        "0",
        "-autoboot_script",
        str(script),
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


@contextmanager
def session(opening, *, stderr_path=None, route=False, visual=False, frame_lags=()):
    module = bridge()
    # Cold-boot single-player starts use the referee that covers both battle phases.
    route = (
        route or opening.difficulty is not None or opening.split in {"train", "validation", "test"}
    )
    with ExitStack() as stack:
        working = stack.enter_context(tempfile.TemporaryDirectory(prefix="koflab-"))
        stderr = None
        if stderr_path is not None:
            stderr = stack.enter_context(stderr_path.open("a", buffering=1))
            print(f"Opening {opening.name} [{opening.sha256}]", file=stderr)

        if visual and not route:
            raise ValueError("The visual interface requires the arcade bridge")

        def start():
            return subprocess.Popen(
                mame_command(
                    opening, ROOT / ("koflab/route.lua" if route else "local/bridge/step.lua")
                ),
                cwd=working,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=stderr,
                env={
                    **os.environ,
                    "SDL_VIDEO_DRIVER": "dummy",
                    "SDL_MAC_BACKGROUND_APP": "1",
                    "KOF97_VISUAL_ONLY": str(int(visual)),
                    "KOF97_FRAME_LAGS": ",".join(map(str, frame_lags)),
                },
            )

        if route:
            from .route import route_bridge

            game = route_bridge(
                module,
                start,
                frame_lags=frame_lags,
                practice=opening.split == "practice" and opening.difficulty == FORMAL_LEVEL,
            )
        else:
            game = module.Round(start)
        try:
            game.reset()
            if opening.difficulty is not None and game.difficulty != opening.difficulty:
                raise ValueError(
                    f"{opening.name}: expected Level {opening.difficulty}, got {game.difficulty}"
                )
            yield game
        except Exception:
            if stderr is not None:
                traceback.print_exc(file=stderr)
            raise
        finally:
            game.close()
