from contextlib import closing
from types import SimpleNamespace

import numpy as np
import pytest

from koflab.runtime import DEFAULT_MANIFEST, openings, session
from koflab.vision import COMMANDS, VisionEnv, available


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


def test_policy_observation_requires_only_framebuffer_and_meter():
    env = VisionEnv(["fixture"])
    obs = SimpleNamespace(
        width=320,
        height=224,
        pixels=bytes(320 * 224 * 4),
        stocks=1,
        power_gauge=63,
        max_active=True,
    )
    env.game = SimpleNamespace(obs=obs)
    env._push(obs, reset=True)
    initial = env._observation()
    assert set(initial) == {"frames", "meter"} and env.observation_space.contains(initial)
    obs.pixels = bytes([255]) * len(obs.pixels)
    env._push(obs)
    updated = env._observation()
    np.testing.assert_array_equal(updated["frames"][:3], initial["frames"][1:])
    assert updated["frames"][3].min() == 255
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
