import pytest

from koflab.doctor import main


@pytest.mark.arcade
def test_real_mame_round_and_transition():
    main()


@pytest.mark.arcade
def test_real_projectile_recording(tmp_path):
    import json
    import sqlite3
    from contextlib import closing

    from koflab.capture import read_region, record
    from koflab.telemetry import run_log

    out = tmp_path / "capture"
    with run_log(out, "test", {}) as journal:
        record(out, "practice", 45, journal)
    with closing(sqlite3.connect(out / "frames.sqlite3")) as db:

        def game(frame):
            return json.loads(
                db.execute("SELECT game FROM frames WHERE frame=?", (frame,)).fetchone()[0]
            )

        assert len(read_region(db, 21, "work_ram")) == 65536
        assert read_region(db, 21, "mame_state").startswith(b"MAMESAVE")
        assert any(
            obj["dx_per_frame"] == 4 and any(b["kind"] == "attack" for b in obj["boxes"])
            for obj in game(21)["objects"]
        )
        assert game(38)["p2"]["hp_raw"] == 103
        assert game(39)["p2"]["hp_raw"] == 90
