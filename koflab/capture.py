"""Read-only per-frame game-state archive for the pinned Neo Geo game and emulator."""

import argparse
import json
import os
import sqlite3
import subprocess
import tempfile
import zlib
from contextlib import closing, contextmanager
from pathlib import Path

import numpy as np

from .env import MASKS, SCRIPT
from .memory import WORK_SIZE, decode
from .runtime import DEFAULT_MANIFEST, ROOT, Opening, mame_command, openings, provenance, sha256
from .telemetry import atomic_json, run_log

KEY_INTERVAL = 120
REGIONS = {"work_ram": WORK_SIZE, "backup_ram": 65536, "palette_window": 8192, "audio_ram": 2048}
PRACTICE = Opening(
    "iori-practice",
    "upstream-practice",
    "practice",
    "iori-practice.sta",
    "03c5c77174c969d15e7cc069c56779d100d6cc67d890460d36e34cb402d559f9",
)


def xor_bytes(a, b):
    return np.bitwise_xor(np.frombuffer(a, np.uint8), np.frombuffer(b, np.uint8)).tobytes()


def restore_frame(db, frame):
    """Restore one lossless concatenated RAM/state packet and verify each delta's CRC."""
    start = frame - frame % KEY_INTERVAL
    if frame < 0:
        raise ValueError("Negative frame index")
    records = db.execute(
        "SELECT frame,keyframe,payload,crc32 FROM frames WHERE frame BETWEEN ? AND ? ORDER BY frame",
        (start, frame),
    )
    packet = None
    for seq in range(start, frame + 1):
        row = records.fetchone()
        if row is None or row[0] != seq or bool(row[1]) != (seq == start):
            raise ValueError(f"Missing or invalid frame {seq}")
        data = zlib.decompress(row[2])
        packet = data if seq == start else xor_bytes(data, packet)
        if zlib.crc32(packet) != row[3]:
            raise ValueError(f"Snapshot checksum mismatch at frame {seq}")
    return packet


def read_region(db, frame, name):
    """Return one named region in address order, or MAME's serialized machine state."""
    layout = json.loads(db.execute("SELECT json FROM metadata").fetchone()[0])
    offset = 0
    for region in layout["region_order"]:
        size = layout["sizes"][region]
        if region == name:
            return restore_frame(db, frame)[offset : offset + size]
        offset += size
    raise KeyError(name)


@contextmanager
def sampler(opening, errfile):
    with tempfile.TemporaryDirectory(prefix="kof-memory-") as cwd, errfile.open("xb") as errors:
        proc = subprocess.Popen(
            mame_command(opening, ROOT / "koflab/capture.lua"),
            cwd=cwd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=errors,
            env={**os.environ, "SDL_VIDEO_DRIVER": "dummy", "SDL_MAC_BACKGROUND_APP": "1"},
        )
        try:
            yield proc
        except BaseException:
            proc.kill()
            raise
        finally:
            # Drain shutdown output before closing stdout to avoid a spurious SIGPIPE.
            proc.stdin.close()
            proc.stdin = None
            try:
                proc.communicate(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
    if proc.returncode:
        raise RuntimeError(f"MAME exited with {proc.returncode}, see {errfile}")


def inputs(frame, scenario, state, battle_start):
    if scenario == "arcade":
        if battle_start is None:
            return 0, 0
        return MASKS[SCRIPT[(frame - battle_start) // 4 % len(SCRIPT)]], 0
    # Isolate one ground projectile, then try P2 activation and P2 attack.
    if frame < 12:
        forward = 8 if state["p1"]["facing_bit"] else 4
        if frame < 3:
            return 2, 0
        if frame < 6:
            return forward | 2, 0
        return forward | 16, 0
    if 120 <= frame < 126:
        return 0, 16 | 32 | 64
    if 200 <= frame < 206:
        return 0, 64
    if frame >= 240:
        p1, p2 = state["p1"], state["p2"]
        guard = 2 | (4 if p1["facing_bit"] else 8)
        if p2["stocks"] or frame >= 1120:
            # Pulse after recovery so activation has a new button edge.
            return guard, 112 if p2["stocks"] and frame % 24 < 4 else 0
        if abs(p2["x"] - p1["x"]) > 35:
            return guard, 8 if p2["facing_bit"] else 4
        return guard, 64 if frame % 24 < 6 else 0
    return 0, 0


def record(directory, scenario, last, journal):
    opening = openings(DEFAULT_MANIFEST, "regression")[0] if scenario == "arcade" else PRACTICE
    if sha256(opening.path()) != opening.sha256:
        raise ValueError(f"Invalid save for {opening.name}")
    game_meta = provenance(DEFAULT_MANIFEST)
    if not game_meta["mame"].startswith("0.289 "):
        raise ValueError("This capture layout is validated for MAME 0.289")
    summary = {
        "frames": 0,
        "object_frames": 0,
        "p1_attack_frames": 0,
        "p2_attack_frames": 0,
        "first_p2_damage_frame": None,
        "first_ko_frame": None,
    }
    with (
        closing(sqlite3.connect(directory / "frames.sqlite3")) as db,
        sampler(opening, directory / "mame.log") as proc,
    ):
        header = proc.stdout.readline(8192).decode().split()
        if not header or header[0] != "KOFMEM1":
            raise RuntimeError("Missing capture header; inspect mame.log")
        state_size, *keys = header[1:]
        regions = {**REGIONS, "mame_state": int(state_size)}
        total = sum(regions.values())
        meta = {
            **game_meta,
            "schema": 1,
            "region_order": list(regions),
            "sizes": regions,
            "key_interval": KEY_INTERVAL,
            "machine_fields": keys,
            "opening": opening.name,
            "opening_sha256": opening.sha256,
            "scenario": scenario,
        }
        db.executescript("""
        CREATE TABLE metadata (json TEXT NOT NULL);
        CREATE TABLE frames (
            frame INTEGER PRIMARY KEY, keyframe INTEGER NOT NULL, crc32 INTEGER NOT NULL, payload BLOB NOT NULL,
            p1_applied INTEGER, p2_applied INTEGER, machine TEXT NOT NULL, game TEXT NOT NULL);
        """)
        db.execute("INSERT INTO metadata VALUES (?)", (json.dumps(meta),))
        atomic_json(directory / "layout.json", meta)
        prev = None
        positions = {}
        a = b = None
        battle_start = 0
        initial_phase = initial_id = None
        for frame in range(last + 1):
            words = proc.stdout.readline(8192).split()
            if len(words) != len(keys) + 1 or int(words[0]) != frame:
                raise RuntimeError(f"Incomplete frame header at {frame}; inspect mame.log")
            raw = proc.stdout.read(total)
            if len(raw) != total:
                raise RuntimeError(f"Incomplete snapshot at frame {frame}")
            state, positions = decode(raw[:WORK_SIZE], positions)
            machine = dict(zip(keys, map(int, words[1:]), strict=True))
            if frame == 0:
                initial_phase, initial_id = state["phase"], state["p2"]["character"]
                if (state["p1"]["hp_raw"], state["p2"]["hp_raw"]) != (103, 103):
                    raise RuntimeError("Opening did not load or memory byte order is incorrect")
            key = frame % KEY_INTERVAL == 0
            blob = zlib.compress(raw if key else xor_bytes(raw, prev), level=1)
            db.execute(
                "INSERT INTO frames VALUES (?,?,?,?,?,?,?,?)",
                (frame, key, zlib.crc32(raw), blob, a, b, json.dumps(machine), json.dumps(state)),
            )
            prev = raw
            summary["frames"] += 1
            summary["object_frames"] += bool(positions)
            for side in ("p1", "p2"):
                summary[side + "_attack_frames"] += any(
                    box["kind"] == "attack" and not box["possible_ghost"]
                    for box in state[side]["boxes"]
                )
            if summary["first_p2_damage_frame"] is None and state["p2"]["hp_raw"] < 103:
                summary["first_p2_damage_frame"] = frame
            if (
                summary["first_ko_frame"] is None
                and min(state[s]["hp_signed"] for s in ("p1", "p2")) < 0
            ):
                summary["first_ko_frame"] = frame
                battle_start = None
            if (
                battle_start is None
                and state["phase"] == initial_phase
                and state["p2"]["character"] != initial_id
            ):
                battle_start = frame
            if key or frame == last:
                db.commit()
                journal.state["game_frames"] = frame
                journal.emit("frames_saved", samples=frame + 1)
            if frame < last:
                a, b = inputs(frame, scenario, state, battle_start)
                proc.stdin.write(f"{a} {b}\n".encode())
                proc.stdin.flush()
        if restore_frame(db, last) != raw:
            raise RuntimeError("Final packet did not round-trip through SQLite")
    atomic_json(directory / "summary.json", summary)
    print(json.dumps(summary))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=["arcade", "practice"], default="arcade")
    parser.add_argument("--frames", type=int, help="Last inclusive frame; opening is frame zero")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    last = args.frames if args.frames is not None else (2802 if args.scenario == "arcade" else 2160)
    if last < 0:
        parser.error("Expected a nonnegative frame")
    with run_log(args.out, "memory_capture", vars(args)) as journal:
        record(args.out, args.scenario, last, journal)


if __name__ == "__main__":
    main()
