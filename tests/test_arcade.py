import pytest

from koflab.doctor import verify_regression


@pytest.mark.arcade
def test_real_mame_round_and_transition():
    verify_regression()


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


@pytest.mark.arcade
def test_real_route_ko_transition_and_first_hit():
    import json
    from contextlib import closing

    from koflab.env import SCRIPT, KofEnv
    from koflab.runtime import DEFAULT_MANIFEST, openings

    with closing(
        KofEnv(openings(DEFAULT_MANIFEST, "regression"), task="route", frame_limit=2802)
    ) as env:
        env.reset()
        process = env.game.process
        while True:
            previous = env.game.frames
            first = env.route.start_frame
            _, reward, terminated, truncated, info = env.step(
                SCRIPT[(previous - first) // 4 % len(SCRIPT)]
            )
            if previous < 1734 <= info["frames"]:
                assert not (terminated or truncated)
                assert env.game.process is process
                assert (info["frames"], info["opponent"], env.game.obs.p1, env.game.obs.p2) == (
                    2777,
                    17,
                    76,
                    103,
                )
                assert reward == 0  # Mai's display HP was already zero; no reward for HP refill
                assert json.loads(info["bouts_json"])[0]["end_frame"] == 1734
            if previous == 2801:
                assert env.game.obs.p2 == 97 and reward == 6
            if terminated or truncated:
                assert truncated and not terminated
                assert (info["frames"], info["p2_hp"], info["defeated"]) == (2802, 97, 1)
                assert (info["reason"], info["winner"]) == ("frame_limit", None)
                break


@pytest.mark.arcade
@pytest.mark.parametrize(
    ("mask_name", "reason", "expected_frame"),
    [("idle", "ko", 1570), ("down_left", "time_over", 3155)],
)
def test_real_route_elimination(mask_name, reason, expected_frame):
    from contextlib import closing

    from koflab.env import ACTIONS, KofEnv
    from koflab.runtime import DEFAULT_MANIFEST, openings

    with closing(KofEnv(openings(DEFAULT_MANIFEST, "regression"), task="route")) as env:
        env.reset()
        while True:
            _, _, term, trunc, info = env.step(tuple(ACTIONS).index(mask_name))
            if term or trunc:
                assert term and not trunc
                assert (info["frames"], info["reason"], info["winner"]) == (
                    expected_frame,
                    reason,
                    "p2",
                )
                assert (info["opponent"], info["defeated"]) == (16, 0)
                break


@pytest.mark.arcade
def test_route_rejects_two_player_save():
    from koflab.capture import PRACTICE
    from koflab.runtime import session

    with pytest.raises(ValueError, match="single-player"), session(PRACTICE, route=True):
        pass


@pytest.mark.arcade
def test_iori_survives_entire_team_and_stops_at_double_ko():
    from koflab.runtime import DEFAULT_MANIFEST, openings, session

    (opening,) = openings(DEFAULT_MANIFEST, "regression")
    with session(opening, route=True) as game:
        assert game.difficulty == 4
        process = game.process
        for opponent, arrival, finish in [
            (16, 0, 1752),
            (17, 2795, 4139),
            (15, 5197, 6517),
            (10, 9740, 11820),
        ]:
            assert (game.obs.opponent_id, game.frames) == (opponent, arrival)
            step = 0
            while not game.done:
                obs = game.obs
                toward = 8 if obs.facing_right else 4
                mask = (2 if step % 2 == 0 else 130) if abs(obs.x - obs.opponent_x) < 88 else toward
                _, _, verdict, truncated = game.step_result(mask, frames=4, frame_limit=16000)
                step += 1
            assert not truncated and game.frames == finish
            if opponent == 10:
                assert verdict.reason == "double_ko" and game.obs.p1_raw >= 128
            else:
                assert verdict.winner == "p1"
                assert game.next_bout(16000) is None and game.process is process


@pytest.mark.arcade
def test_recorded_seven_win_route():
    import csv
    import json
    from pathlib import Path

    from koflab.route import ROUTE_FRAME_LIMIT, RouteProgress
    from koflab.runtime import DEFAULT_MANIFEST, openings, session, sha256

    directory = Path(__file__).resolve().parents[1] / "benchmarks/arcade-level4-2026-12-02"
    record = json.loads((directory / "results.json").read_text())
    replay = record["tuned_input_replay"]
    inputs = directory / replay["input_file"]
    assert sha256(inputs) == replay["input_sha256"]
    opening = next(
        o for o in openings(DEFAULT_MANIFEST, record["split"]) if o.name == record["opening"]
    )
    assert opening.sha256 == record["opening_sha256"]

    with session(opening, route=True) as game, inputs.open(newline="") as stream:
        progress = RouteProgress(game.obs)
        assert game.difficulty == record["difficulty"]
        for row in csv.DictReader(stream):
            frame = int(row["frame"])
            mask = int(row["next_p1_mask"])
            duration = int(row["max_frames"])
            assert game.frames == frame
            if game.done:
                assert progress.bouts[-1]["winner"] == "p1" and mask == 0
                assert game.next_bout(ROUTE_FRAME_LIMIT) is None
                assert game.frames == frame + duration
                progress.start_frame, progress.opponent = game.frames, game.obs.opponent_id
            else:
                _, _, verdict, truncated = game.step_result(
                    mask, frames=duration, frame_limit=ROUTE_FRAME_LIMIT
                )
                assert not truncated
                if verdict:
                    progress.record(game, verdict)
                    assert progress.bouts[-1] == replay["bouts"][len(progress.bouts) - 1]
        assert game.done and progress.bouts[-1]["winner"] == "p2"
        assert progress.bouts == replay["bouts"]
        assert (progress.defeated, game.frames) == (replay["defeated"], replay["frames"])


@pytest.mark.arcade
def test_cold_boot_reproduces_visual_trace_and_settled_clock(tmp_path, monkeypatch):
    from koflab.prepare_openings import capture, recipe
    from koflab.runtime import session

    monkeypatch.setenv("KOF97_STATES", str(tmp_path))
    reference = next(row for row in recipe(4) if row["delay"] == 6)
    opening, opponent, trace = capture((reference["split"], reference["delay"]), level=4)
    assert (opponent, trace) == (reference["opponent"], reference["trace_sha256"])
    with session(opening, route=True, visual=True) as game:
        assert game.obs.phase_raw == 0
        while not game.done:
            obs, _, verdict, truncated = game.step_result(6, frames=120, frame_limit=5000)
        assert not truncated and (verdict.reason, verdict.winner) == ("time_over", "p2")
        assert (game.frames, obs.phase_raw, obs.p1, obs.p2) == (3161, 3, 1, 103)


@pytest.mark.arcade
def test_level8_rl_opening_and_difficulty_guard(tmp_path, monkeypatch):
    from dataclasses import replace

    from koflab.prepare_openings import capture, probe, recipe
    from koflab.runtime import DEFAULT_MANIFEST, openings, session

    legacy = openings(DEFAULT_MANIFEST, "regression")[0]
    with (
        pytest.raises(ValueError, match="expected Level 8, got 4"),
        session(replace(legacy, difficulty=8), route=True),
    ):
        pass
    monkeypatch.setenv("KOF97_STATES", str(tmp_path))
    row = recipe(8)[0]
    opening, opponent, trace = capture((row["split"], row["delay"]), level=8)
    assert (opponent, trace) == (row["opponent"], row["trace_sha256"])
    assert probe(replace(opening, difficulty=8), level=8) == (opponent, trace)


@pytest.mark.arcade
@pytest.mark.parametrize("policy", ["ending-replay", "ending-clock-replay", "ending-level8-replay"])
def test_continuous_iori_clear_replays(policy, tmp_path, monkeypatch):
    import json
    from contextlib import contextmanager

    from PIL import Image

    import koflab.evaluate as evaluation
    from koflab.runtime import DEFAULT_MANIFEST, ROOT, openings, session, sha256

    if policy == evaluation.MAX_REPLAY:
        import koflab.prepare_level8 as level8

        monkeypatch.setenv("KOF97_STATES", str(tmp_path))
        pool = [level8.prepare(tmp_path / "level8.toml")]
        directory = ROOT / "benchmarks/ending-level8"
    else:
        pool = openings(DEFAULT_MANIFEST, "regression")
        directory = ROOT / "benchmarks/ending-level4"
    record = json.loads((directory / "results.json").read_text())
    expected = record["replays"][policy]
    starts = []

    @contextmanager
    def counted(*args, **kwargs):
        with session(*args, **kwargs) as game:
            starts.append(game.process.pid)
            yield game

    monkeypatch.setattr(evaluation, "session", counted)
    assert sha256(directory / "inputs.json") == record["inputs_sha256"]
    rows = evaluation.evaluate(
        pool,
        policy,
        task="route",
        interface="vision",
        stderr_path=tmp_path / "mame.log",
    )
    (row,) = rows
    assert len(starts) == 1 and row["difficulty"] == record["difficulty"]
    assert row["terminated"] and not row["truncated"] and row["route_clear"]
    assert (row["winner"], row["reason"]) == ("p1", "one_life_clear")
    assert json.loads(row["bouts_json"]) == expected["bouts"]
    for key in ("frames", "boss_victory_frame", "ending_frame", "decisions", "defeated"):
        assert row[key] == expected[key]
    assert evaluation.summarize(rows)["clear_rate"] == 1
    if policy != "ending-clock-replay":
        from pathlib import Path

        for name, saved in record["screens"].items():
            with (
                Image.open(Path(row["review_frames_dir"]) / f"{saved['frame']:06d}.png") as image,
                Image.open(directory / name) as reference,
            ):
                assert image.tobytes() == reference.tobytes()


@pytest.mark.arcade
def test_level8_practice_from_cold_boot(tmp_path, monkeypatch):
    import json
    from contextlib import closing

    from koflab.prepare_bouts import REFERENCE, prepare
    from koflab.runtime import openings
    from koflab.vision import VisionEnv

    monkeypatch.setenv("KOF97_STATES", str(tmp_path))
    manifest = tmp_path / "practice.toml"
    prepare(manifest)
    pool = openings(manifest, "practice")
    reference = json.loads(REFERENCE.read_text())["bouts"]
    assert len(pool) == len(reference) == 23
    # Six normal teams, a berserk solo fight, the awakened team, then Orochi.
    sizes = (3, 3, 3, 3, 3, 3, 1, 3, 1)
    assert [(r["match"], r["member"]) for r in reference] == [
        (match, member) for match, size in enumerate(sizes, 1) for member in range(1, size + 1)
    ]
    for r in reference:
        if r["member"] == 1:
            assert (r["p1_hp"], r["stocks"], r["power_gauge"], r["max_active"]) == (
                103,
                0,
                0,
                False,
            )
    assert (reference[5]["p1_hp"], reference[5]["power_gauge"]) == (69, 9)
    assert (reference[21]["power_gauge"], reference[22]["power_gauge"]) == (88, 0)
    for i in (5, 22):
        with closing(VisionEnv([pool[i]], task="round")) as env:
            _, start = env.reset(seed=97)
            assert start["opening"] == pool[i].name
            assert env.game.difficulty == 8 and not env.game.route_from_start
            assert env.game.obs.p1 == reference[i]["p1_hp"]
            assert env.game.obs.opponent_id == reference[i]["opponent"]
            while True:
                _, _, ended, cut, row = env.step(0)
                if ended or cut:
                    break
            assert ended and not cut and row["winner"] == "p2"
            assert row["practice"] and "route_clear" not in row
