from contextlib import contextmanager
from types import SimpleNamespace as NS

import numpy as np
import pytest
from stable_baselines3.common.env_checker import check_env

from koflab.env import ACTIONS, SCRIPT, KofEnv
from koflab.evaluate import evaluate
from koflab.runtime import Opening, openings

OPENING = Opening("fixture", "unit", "regression", "fixture.sta", "0" * 64)


class TinyRound:
    def __init__(self):
        self.frames = self.steps = 0
        self.done = False
        self.obs = NS(
            p1=103,
            p2=103,
            x=50,
            opponent_x=250,
            y=0,
            opponent_y=0,
            facing_right=True,
            timer_raw=0x60,
            stocks=0,
            power_gauge=0,
            max_active=False,
            max_frames_remaining=0,
            opponent_animation_frames=1,
            opponent_id=4,
            animations=[1],
            opponent_animation=2,
            width=1,
            height=1,
            pixels=bytes([10, 20, 30, 0]),
        )

    def step_result(self, mask, frames, frame_limit):
        self.steps += 1
        self.frames = min(self.frames + frames, frame_limit)
        if mask == ACTIONS["C"]:
            result = NS(winner="p1", reason="ko")
            self.obs.p2 = 0
        else:
            result = None
        truncated = not result and self.frames >= frame_limit
        self.done = bool(result or truncated)
        return self.obs, 103 if result else 0, result, truncated


@contextmanager
def tiny_session(_):
    yield TinyRound()


def test_sb3_contract_and_seed():
    env = KofEnv([OPENING], factory=tiny_session)
    check_env(env)
    a, _ = env.reset(seed=42)
    b, _ = env.reset(seed=42)
    np.testing.assert_array_equal(a, b)
    np.testing.assert_array_equal(env.render(), [[[30, 20, 10]]])
    env.close()


@pytest.mark.parametrize(
    "limit,action,expected", [(3, "idle", (False, True)), (4, "C", (True, False))]
)
def test_episode_end(limit, action, expected):
    env = KofEnv([OPENING], limit, tiny_session)
    env.reset()
    _, reward, terminal, truncated, info = env.step(tuple(ACTIONS).index(action))
    assert (terminal, truncated) == expected
    assert info["delta_frames"] == limit
    assert reward == (103 if terminal else 0)
    with pytest.raises(Exception, match="Reset"):
        env.step(0)
    env.close()


@pytest.mark.parametrize("same", ["source", "sha256"])
def test_split_leakage(tmp_path, same):
    manifest = tmp_path / "data.toml"
    entries = []
    for i, split in enumerate(("train", "validation")):
        source = "a" if same == "source" else str(i)
        digest = "1" * 64 if same == "sha256" else str(i) * 64
        entries.append(
            f'[[opening]]\nname="{i}"\nsource="{source}"\nsplit="{split}"\n'
            f'file="{i}.sta"\nsha256="{digest}"'
        )
    manifest.write_text("\n".join(entries))
    with pytest.raises(ValueError, match="leaks"):
        openings(manifest, "train")


def test_formal_manifest_rejects_unlabelled_legacy_openings(tmp_path, monkeypatch):
    from koflab import runtime

    manifest = tmp_path / "openings-level8.toml"
    manifest.write_text("opening = []")
    monkeypatch.setattr(runtime, "FORMAL_MANIFEST", manifest)
    with pytest.raises(ValueError, match="Formal RL requires a Level 8 manifest"):
        openings(manifest, "train")


def test_script_through_evaluator(monkeypatch):
    import koflab.evaluate as evaluation

    monkeypatch.setattr(
        evaluation, "KofEnv", lambda pool, **kw: KofEnv(pool, factory=tiny_session, **kw)
    )
    (row,) = evaluate([OPENING])
    assert row["reason"] == "ko" and row["episode_return"] == 103
    assert row["decisions"] == SCRIPT.index(tuple(ACTIONS).index("C")) + 1


def test_ppo_logs_and_checkpoints_match_each_update(tmp_path, monkeypatch):
    import csv
    import json

    import torch
    from stable_baselines3 import PPO
    from stable_baselines3.common.logger import configure
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

    import koflab.evaluate as evaluation
    from koflab.runtime import sha256
    from koflab.telemetry import run_log
    from koflab.train import EPISODE_FIELDS, TimedMonitor, TrainingMonitor

    monkeypatch.setattr(
        evaluation, "KofEnv", lambda pool, **kw: KofEnv(pool, frame_limit=8, factory=tiny_session)
    )
    directory = tmp_path / "run"
    torch.set_num_threads(1)
    with run_log(directory, "training", {}) as log:
        env = TimedMonitor(
            KofEnv([OPENING], frame_limit=8, factory=tiny_session),
            str(directory / "worker-0"),
            info_keywords=EPISODE_FIELDS,
        )
        model = PPO("MlpPolicy", env, n_steps=8, batch_size=8, n_epochs=1, seed=8, device="cpu")
        logger = configure(str(directory), ["csv", "tensorboard"])
        model.set_logger(logger)
        try:
            model.learn(16, log_interval=None, callback=TrainingMonitor(log, [OPENING], 8, 8))
        finally:
            logger.close()
            env.close()
    with (directory / "progress.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert [int(r["time/total_timesteps"]) for r in rows] == [8, 16]
    assert all(r["train/loss"] and r["eval/win_rate"] for r in rows)
    assert all(sum(float(r["actions/" + k]) for k in ACTIONS) == pytest.approx(1) for r in rows)
    events = [json.loads(line) for line in (directory / "events.jsonl").read_text().splitlines()]
    best = [e for e in events if e["event"] == "best_selected"][-1]
    assert sha256(directory / "best.zip") == best["checkpoint_sha256"]
    acc = EventAccumulator(str(directory)).Reload()
    assert [s.step for s in acc.Scalars("eval/win_rate")] == [8, 16]
    assert len(acc.Scalars("system/process_tree_rss_mib")) == 2


@pytest.mark.parametrize("transition_result", [None, "transition_unverified"])
def test_continuous_episode_contract(transition_result, tmp_path):
    import json

    class Turnaround(TinyRound):
        route_from_start = True
        difficulty = 4

        def next_bout(self, frame_limit):
            assert self.done and self.frames < frame_limit
            self.frames += 14
            self.obs.p1 = 80
            self.obs.p2 = 103
            if transition_result is None:
                self.done = False
                self.obs.opponent_id = 5
            return transition_result

        def step_result(self, mask, frames, frame_limit):
            if self.obs.opponent_id == 4:
                return super().step_result(mask, frames, frame_limit)
            self.frames += 1
            self.obs.p1 = 0
            self.done = True
            return self.obs, -80, NS(winner="p2", reason="ko"), False

    @contextmanager
    def game(_, route):
        assert route
        yield Turnaround()

    env = KofEnv([OPENING], factory=game, task="route", review_dir=tmp_path)
    try:
        env.reset()
        _, reward, term, trunc, info = env.step(tuple(ACTIONS).index("C"))
        assert not term and trunc == bool(transition_result)
        assert reward == 103 and info["winner"] is None
        assert (info["frames"], info["decisions"], info["defeated"]) == (18, 1, 1)
        assert info["reason"] == transition_result
        if trunc:
            from pathlib import Path

            assert sorted(p.name for p in Path(info["review_frames_dir"]).glob("*.png")) == [
                "000004.png",
                "000018.png",
            ]
        if not trunc:
            _, _, term, trunc, info = env.step(0)
            assert term and not trunc
            assert (info["opponent"], info["winner"], info["decisions"]) == (5, "p2", 2)
            assert [bout["opponent"] for bout in json.loads(info["bouts_json"])] == [4, 5]
        with pytest.raises(Exception, match="Reset"):
            env.step(0)
    finally:
        env.close()


def test_constant_command_control(monkeypatch):
    import koflab.evaluate as evaluation

    monkeypatch.setattr(evaluation, "KofEnv", lambda pool, **kw: KofEnv(pool, factory=tiny_session))
    (row,) = evaluate([OPENING], "constant:C")
    assert row["dominant_action"] == "C" and row["distinct_actions"] == 1
    assert row["dominant_action_fraction"] == 1 and row["winner"] == "p1"


@pytest.mark.parametrize(
    ("from_start", "transition", "reason", "clear"),
    [
        (True, "ending_verified", "one_life_clear", True),
        (False, "ending_verified", "partial_route_ending", None),
        (True, "frame_limit", "frame_limit", None),
    ],
)
def test_boss_result_needs_a_verified_ending_and_full_origin(
    from_start, transition, reason, clear, tmp_path
):
    class Boss(TinyRound):
        difficulty = 4
        route_from_start = from_start

        def next_bout(self, frame_limit):
            self.frames += 8
            # Credits no longer carry the live fight's HUD.
            self.obs = NS(**(vars(self.obs) | {"p1": 0, "p2": 0}))
            return transition

    @contextmanager
    def factory(_, route):
        assert route
        game = Boss()
        game.obs.opponent_id = 30
        yield game

    env = KofEnv([OPENING], factory=factory, task="route", review_dir=tmp_path)
    try:
        env.reset()
        _, _, term, cap, row = env.step(tuple(ACTIONS).index("C"))
        assert (term, cap) == (transition == "ending_verified", transition != "ending_verified")
        assert row["reason"] == reason and row["route_clear"] is clear
        assert row["boss_victory_frame"] == 4
        assert row["ending_frame"] == (12 if term else None)
        if term:
            assert row["p1_hp"] == 103 and row["winner"] == "p1"
        assert row["review_frames_dir"]
    finally:
        env.close()


def test_stop_during_validation_preserves_update_and_completed_rows(tmp_path, monkeypatch):
    import json

    import torch
    from stable_baselines3 import PPO
    from stable_baselines3.common.logger import configure

    import koflab.evaluate as evaluation
    from koflab.runtime import sha256
    from koflab.telemetry import run_log
    from koflab.train import StopAfterCheckpoint, TrainingMonitor

    directory = tmp_path / "stop"
    resets = 0

    def create(pool, **kwargs):
        nonlocal resets
        resets += 1
        if resets == 2:
            (directory / "STOP").touch()
        return KofEnv(pool, frame_limit=8, factory=tiny_session)

    monkeypatch.setattr(evaluation, "KofEnv", create)
    torch.set_num_threads(1)
    with run_log(directory, "training", {}) as log:
        env = KofEnv([OPENING], frame_limit=8, factory=tiny_session)
        model = PPO("MlpPolicy", env, n_steps=8, batch_size=8, n_epochs=1, seed=8, device="cpu")
        logger = configure(str(directory), ["csv"])
        model.set_logger(logger)
        try:
            callback = TrainingMonitor(log, [OPENING, OPENING], 8, 8)
            with pytest.raises(StopAfterCheckpoint):
                model.learn(17, log_interval=None, callback=callback)
            assert log.state["target_decisions"] == 24
        finally:
            logger.close()
            env.close()
    restored = PPO.load(directory / "ppo-8.zip", device="cpu")
    assert (restored.num_timesteps, restored._n_updates) == (8, 1)
    assert (
        sha256(directory / "ppo-8.zip")
        == json.loads((directory / "status.json").read_text())["checkpoint_sha256"]
    )
    assert len((directory / "validation-8.csv").read_text().splitlines()) == 2
    assert not (directory / "best.zip").exists()


def test_practice_cycles_starts_and_excludes_route_credit():
    from dataclasses import replace

    pool = [replace(OPENING, split="practice", name=f"bout-{i:02d}") for i in range(1, 5)]

    @contextmanager
    def factory(_):
        game = TinyRound()
        game.difficulty = 8
        yield game

    with pytest.raises(ValueError, match="single-round"):
        KofEnv(pool, task="route")
    with pytest.raises(ValueError, match="single-round"):
        KofEnv([OPENING, pool[0]])
    env = KofEnv(pool, factory=factory)
    try:
        seen = []
        for i in range(8):
            _, start = env.reset(seed=17 if i == 0 else None)
            seen.append(start["opening"])
            _, _, ended, cut, info = env.step(tuple(ACTIONS).index("C"))
            assert ended and not cut and info["practice"] and info["difficulty"] == 8
            assert "route_clear" not in info and info["winner"] == "p1"
        assert set(seen[:4]) == set(seen[4:]) == {o.name for o in pool}
    finally:
        env.close()


@pytest.mark.parametrize("split", ["train", "practice"])
def test_prefetch_preserves_seed_order_rewards_and_closes_games(split):
    from dataclasses import replace

    pool = [replace(OPENING, name=f"start-{i}", split=split) for i in range(4)]
    live = set()

    @contextmanager
    def tracked(opening):
        game = TinyRound()
        game.difficulty = 8
        live.add(game)
        try:
            yield game
        finally:
            live.remove(game)

    def play(prefetch):
        env = KofEnv(pool, factory=tracked, prefetch_openings=prefetch)
        trace = []
        try:
            for seed in (197, None, None, 23, None, None, None, None):
                obs, start = env.reset(seed=seed)
                trace.append((start["opening"], obs.tobytes()))
                obs, reward, terminated, truncated, info = env.step(tuple(ACTIONS).index("C"))
                trace.append((obs.tobytes(), reward, terminated, truncated, info["winner"]))
        finally:
            env.close()
        assert not live
        return trace

    assert play(True) == play(False)


def test_prefetch_failure_closes_sessions_and_can_reset_again():
    from threading import Event

    failed = Event()
    active = set()

    @contextmanager
    def factory(opening):
        game = TinyRound()
        active.add(game)
        try:
            if len(active) == 2 and not failed.is_set():
                failed.set()
                raise RuntimeError("emulator did not load")
            yield game
        finally:
            active.remove(game)

    env = KofEnv([OPENING], factory=factory, prefetch_openings=True)
    try:
        env.reset(seed=2)
        assert failed.wait(timeout=5)
        with pytest.raises(RuntimeError, match="emulator did not load"):
            env.reset()
        env.reset(seed=2)
    finally:
        env.close()
    assert not active
