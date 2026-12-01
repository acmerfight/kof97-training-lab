import json
import sqlite3
import struct
import zlib
from contextlib import closing

import pytest

from koflab.capture import KEY_INTERVAL, read_region, restore_frame, xor_bytes
from koflab.memory import OBJECT_LIST, WORK_SIZE, decode


def test_projectile_slots_motion_and_box_coordinates():
    ram = bytearray(WORK_SIZE)
    slot = 0x3000
    struct.pack_into(">HH", ram, OBJECT_LIST, slot, slot)  # duplicate terminator
    struct.pack_into(">h", ram, slot + 0x18, 100)
    struct.pack_into(">h", ram, slot + 0x26, 170)
    ram[slot + 0x31] = 1
    ram[slot + 0x7C] = 1
    struct.pack_into(">BbbBB", ram, slot + 0x90, 12, -3, 5, 2, 4)
    state, prev = decode(ram, {})
    (obj,) = state["objects"]
    assert obj["dx_per_frame"] is None
    (box,) = obj["boxes"]
    assert box["kind"] == "attack" and box["rect"] == [101, 171, 104, 178]
    struct.pack_into(">h", ram, slot + 0x18, 104)
    state, _ = decode(ram, prev)
    assert state["objects"][0]["dx_per_frame"] == 4
    struct.pack_into(">h", ram, slot + 6, -1)
    assert decode(ram, prev)[0]["objects"] == []


def test_raw_regions_keyframes_and_checksum():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(
            "CREATE TABLE frames(frame INTEGER,keyframe INTEGER,payload BLOB,crc32 INTEGER); CREATE TABLE metadata(json TEXT);"
        )
        db.execute(
            "INSERT INTO metadata VALUES (?)",
            (json.dumps({"region_order": ["a", "b"], "sizes": {"a": 1, "b": 1}}),),
        )
        for frame in (0, 1, KEY_INTERVAL):
            raw = bytes([frame, frame + 1])
            key = frame != 1
            payload = raw if key else xor_bytes(raw, bytes([0, 1]))
            db.execute(
                "INSERT INTO frames VALUES (?,?,?,?)",
                (frame, key, zlib.compress(payload), zlib.crc32(raw)),
            )
        assert read_region(db, 1, "b") == b"\x02"
        assert restore_frame(db, KEY_INTERVAL) == bytes([KEY_INTERVAL, KEY_INTERVAL + 1])
        with pytest.raises(ValueError, match="Missing"):
            restore_frame(db, 2)
        db.execute("UPDATE frames SET crc32=42 WHERE frame=1")
        with pytest.raises(ValueError, match="checksum"):
            restore_frame(db, 1)
