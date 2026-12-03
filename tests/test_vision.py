from contextlib import closing
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from koflab.runtime import DEFAULT_MANIFEST, ROOT, openings, session
from koflab.vision import (
    COMMANDS,
    DEFAULT_PROFILE,
    GRAY_PROFILE,
    LEGACY_PROFILE,
    BoutOutcomeVisionEnv,
    VisionEnv,
    available,
    resolve_profile,
)


def lookup(name):
    return next(i for i, command in enumerate(COMMANDS) if command.name == name)


def test_advanced_meter_rules_and_screen_directions():
    normal = COMMANDS[lookup("right_yamibarai_A")]
    assert normal.inputs == ((2, 3), (10, 3), (24, 6))
    assert COMMANDS[lookup("left_yamibarai_A")].inputs == ((2, 3), (6, 3), (20, 6))
    super_move = COMMANDS[lookup("right_yaotome_C")]
    activate = COMMANDS[lookup("activate_max")]
    for stocks, active, can_super, can_activate in [
        (0, False, False, False),
        (1, False, True, True),
        (0, True, False, False),
        (1, True, True, False),
    ]:
        obs = SimpleNamespace(stocks=stocks, max_active=active, power_gauge=127)
        assert available(normal, obs)
        assert available(super_move, obs) == can_super
        assert available(activate, obs) == can_activate


@pytest.mark.parametrize("profile", [DEFAULT_PROFILE, GRAY_PROFILE, LEGACY_PROFILE])
def test_policy_observation_requires_only_framebuffer_and_meter(profile):
    env = VisionEnv(["fixture"], profile=profile)
    obs = SimpleNamespace(
        frame_number=100,
        width=320,
        height=224,
        pixels=bytes(320 * 224 * 4),
        stocks=1,
        power_gauge=63,
        max_active=True,
    )
    env.game = SimpleNamespace(obs=obs, lagged_pixels=[obs.pixels] * len(env.frame_lags))
    env._push(obs, reset=True)
    initial = env._observation()
    assert set(initial) == {"frames", "meter"} and env.observation_space.contains(initial)
    obs.frame_number += 1
    obs.pixels = bytes([255]) * len(obs.pixels)
    env._push(obs)
    updated = env._observation()
    assert not updated["frames"][:-1].any()
    assert updated["frames"][-1].min() == 255
    # Start a new bout while the native ring still contains the preceding one.
    env._push(obs, reset=True)
    assert env._observation()["frames"].min() == 255
    np.testing.assert_allclose(updated["meter"], [0.2, 7 / 31, 1])


@pytest.mark.arcade
def test_visual_arcade_projectile_and_budget():
    pool = openings(DEFAULT_MANIFEST, "regression")
    with (
        closing(VisionEnv(pool, task="route", frame_limit=15)) as env,
        session(pool[0], route=True) as audit,
    ):
        obs, _ = env.reset()
        assert env.observation_space.contains(obs)
        idx = lookup("right_yamibarai_A")
        obs, _, done, cap, info = env.step(idx)
        assert not (done or cap) and info["frames"] == 12
        animations = []
        for mask, duration in COMMANDS[idx].inputs:
            event, _, _, _ = audit.step_result(mask, frames=duration)
            animations.extend(event.animations)
        assert 0x99 in animations and env.game.obs.pixels == event.pixels
        assert (env.game.obs.x, env.game.obs.opponent_x, env.game.obs.animations) == (0, 0, (0,))
        _, _, done, cap, info = env.step(lookup("right_yaotome_C"))
        assert not done and cap and info["frames"] == 15 and info["meter_blocks"] == 1
        assert info["commands_executed"] == {"right_yamibarai_A": 1, "idle": 1}


def test_pre_profile_checkpoint_inherits_legacy_observation():
    env = VisionEnv(["fixture"], profile=LEGACY_PROFILE)
    model = SimpleNamespace(observation_space=env.observation_space, koflab_contract={})
    assert resolve_profile("vision", model=model) == LEGACY_PROFILE
    with pytest.raises(ValueError, match="conflicts"):
        resolve_profile("vision", DEFAULT_PROFILE, model)


@pytest.mark.arcade
def test_production_input_matches_independent_dark_flame_capture(tmp_path, monkeypatch):
    from koflab.prepare_openings import capture

    monkeypatch.setenv("KOF97_STATES", str(tmp_path))
    opening, _, _ = capture(("validation", 3), level=4)
    with closing(VisionEnv([opening], frame_limit=40)) as env:
        env.reset()
        env.step(lookup("right_yamibarai_A"))
        for _ in range(7):
            obs, _, _, _, info = env.step(lookup("idle"))
        assert info["frames"] == 40
        with Image.open(ROOT / "benchmarks/vision-input-2026-12-02/policy-input.png") as reference:
            np.testing.assert_array_equal(obs["frames"], np.asarray(reference).transpose(2, 0, 1))


@pytest.mark.arcade
@pytest.mark.parametrize("profile", [DEFAULT_PROFILE, GRAY_PROFILE])
def test_history_uses_native_frames_at_irregular_command_boundaries(profile):
    pool = openings(DEFAULT_MANIFEST, "regression")
    with closing(VisionEnv(pool, profile=profile)) as env, session(pool[0], route=True) as raw:
        env.reset()
        frames = [raw.obs.pixels]
        for name in ("right_yamibarai_A", "right_yuriori", "idle"):
            action = lookup(name)
            observed, _, done, cap, _ = env.step(action)
            assert not done and not cap
            for mask, duration in COMMANDS[action].inputs:
                for _ in range(duration):
                    sample, *_ = raw.step_result(mask, frames=1)
                    frames.append(sample.pixels)
            assert env.game.obs.pixels == frames[-1]
            age = len(frames) - 1
            for lag, pixels in zip(env.frame_lags, env.game.lagged_pixels, strict=True):
                if lag <= age:
                    assert pixels == frames[age - lag]
            if profile == GRAY_PROFILE:
                for channel, lag in enumerate((*env.frame_lags, 0)):
                    image = Image.frombytes(
                        "RGB", (320, 224), frames[max(0, age - lag)], "raw", "BGRX"
                    )
                    reference = image.convert("L").resize((160, 112), Image.Resampling.BOX)
                    np.testing.assert_array_equal(
                        observed["frames"][channel], np.asarray(reference)
                    )


@pytest.mark.arcade
def test_queued_joystick_stops_inside_motion_on_native_frame_budget():
    pool = openings(DEFAULT_MANIFEST, "regression")
    with closing(VisionEnv(pool, frame_limit=7)) as env, session(pool[0], route=True) as audit:
        env.reset()
        _, reward, done, cap, info = env.step(lookup("right_yamibarai_A"))
        total = 0
        for mask, duration in ((2, 3), (10, 3), (24, 1)):
            obs, r, *_ = audit.step_result(mask, frames=duration)
            total += r
        assert (done, cap, info["frames"], reward) == (False, True, 7, total)
        assert env.game.steps == 1 and env.game.obs.pixels == obs.pixels


@pytest.mark.parametrize(
    ("verdict", "bonus"),
    [
        (None, 0),
        (SimpleNamespace(winner="p1", reason="ko"), 1),
        (SimpleNamespace(winner="p2", reason="time_over"), -1),
        (SimpleNamespace(winner=None, reason="double_ko"), -1),
        (SimpleNamespace(winner=None, reason="time_draw"), 0),
    ],
)
def test_bout_reward_scales_damage_and_scores_verdict(monkeypatch, verdict, bonus):
    env = BoutOutcomeVisionEnv(["fixture"])
    monkeypatch.setattr(
        VisionEnv, "_fight_action", lambda self, action: ("obs", -12, verdict, False)
    )
    assert env._fight_action(0) == ("obs", -12 / 103 + bonus, verdict, False)
