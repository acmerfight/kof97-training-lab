from collections import deque
from contextlib import ExitStack
from typing import ClassVar

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from .runtime import session

# Screen-relative directions. Index order is part of the checkpoint interface.
ACTIONS = {
    "idle": 0,
    "left": 4,
    "right": 8,
    "up": 1,
    "down": 2,
    "down_left": 6,
    "down_right": 10,
    "jump_left": 5,
    "jump_right": 9,
    "A": 16,
    "B": 32,
    "C": 64,
    "D": 128,
    "right_A": 24,
    "left_A": 20,
    "down_B": 34,
}
MASKS = tuple(ACTIONS.values())
SCRIPT = tuple(MASKS.index(mask) for mask in (8, 8, 8, 24, 0, 34, 0, 64, 8, 2, 10, 24, 0, 128))
HISTORY = 4


def features(o):
    clock = (o.timer_raw >> 4) * 10 + (o.timer_raw & 15)
    numbers = [
        o.p1 / 103,
        o.p2 / 103,
        o.x / 320,
        o.opponent_x / 320,
        (o.opponent_x - o.x) / 320,
        o.y / 224,
        o.opponent_y / 224,
        o.facing_right,
        clock / 99,
        o.stocks / 5,
        o.power_gauge / 255,
        o.max_active,
        o.max_frames_remaining / 1024,
        o.opponent_animation_frames / 120,
    ]
    # Binary codes preserve identity without treating adjacent animation IDs as similar magnitudes.
    for value, width in ((o.opponent_id, 8), (o.animations[-1], 16), (o.opponent_animation, 16)):
        numbers.extend((value >> bit) & 1 for bit in range(width))
    return np.clip(np.asarray(numbers, dtype=np.float32), -1, 1)


class KofEnv(gym.Env):
    metadata: ClassVar[dict] = {"render_modes": ["rgb_array"], "render_fps": 15}

    def __init__(self, pool, frame_limit=8000, factory=session, render_mode=None):
        super().__init__()
        if not pool or frame_limit < 1:
            raise ValueError("Expected at least one opening and a positive frame limit")
        self.pool = tuple(pool)
        self.frame_limit = frame_limit
        self.factory = factory
        self.render_mode = render_mode
        self.action_space = spaces.Discrete(len(MASKS))
        self.observation_space = spaces.Box(-1.0, 1.0, shape=(54 * HISTORY,), dtype=np.float32)
        self.history = deque(maxlen=HISTORY)
        self.stack = ExitStack()
        self.game = None

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.close()
        self.opening = self.pool[self.np_random.integers(len(self.pool))]
        self.game = self.stack.enter_context(self.factory(self.opening))
        first = features(self.game.obs)
        self.history.extend([first] * HISTORY)
        return np.concatenate(self.history), {"opening": self.opening.name}

    def step(self, action):
        if self.game is None or self.game.done:
            raise gym.error.ResetNeeded("Reset before starting another episode")
        if not self.action_space.contains(action):
            raise ValueError(f"Invalid action: {action}")
        before = self.game.frames
        obs, reward, verdict, truncated = self.game.step_result(
            MASKS[action], frames=4, frame_limit=self.frame_limit
        )
        self.history.append(features(obs))
        info = {
            "opening": self.opening.name,
            "opponent": obs.opponent_id,
            "frames": self.game.frames,
            "delta_frames": self.game.frames - before,
            "decisions": self.game.steps,
            "p1_hp": obs.p1,
            "p2_hp": obs.p2,
            "winner": verdict.winner if verdict else None,
            "reason": verdict.reason if verdict else ("frame_limit" if truncated else None),
        }
        return (
            np.concatenate(self.history),
            float(reward),
            verdict is not None,
            bool(truncated),
            info,
        )

    def render(self):
        if self.game is None:
            raise gym.error.ResetNeeded("Reset before rendering")
        obs = self.game.obs
        bgrx = np.frombuffer(obs.pixels, np.uint8).reshape(obs.height, obs.width, 4)
        return bgrx[:, :, 2::-1].copy()

    def close(self):
        self.stack.close()
        self.history.clear()
        self.game = None
