from collections import deque
from contextlib import ExitStack
from copy import deepcopy
from typing import ClassVar
from uuid import uuid4

import gymnasium as gym
import numpy as np
from gymnasium import spaces
from PIL import Image

from .prefetch import OpeningPrefetch
from .route import OROCHI, ROUTE_FRAME_LIMIT, RouteProgress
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

    visual = False

    def __init__(
        self,
        pool,
        frame_limit=None,
        factory=session,
        render_mode=None,
        task="round",
        review_dir=None,
        prefetch_openings=False,
    ):
        super().__init__()
        if task not in {"round", "route"}:
            raise ValueError(f"Unknown task: {task}")
        self.task = task
        self.review_dir = review_dir
        if frame_limit is None:
            frame_limit = ROUTE_FRAME_LIMIT if task == "route" else 8000
        if not pool or frame_limit < 1:
            raise ValueError("Expected at least one opening and a positive frame limit")
        self.pool = tuple(pool)
        self.practice = all(getattr(o, "split", None) == "practice" for o in pool)
        if any(getattr(o, "split", None) == "practice" for o in pool) and (
            task != "round" or not self.practice
        ):
            raise ValueError("Practice states require a separate single-round environment")
        self.remaining_bouts = []
        self.frame_limit = frame_limit
        self.factory = factory
        self.render_mode = render_mode
        self.action_space = spaces.Discrete(len(MASKS))
        self.observation_space = spaces.Box(-1.0, 1.0, shape=(54 * HISTORY,), dtype=np.float32)
        self.history = deque(maxlen=HISTORY)
        self.prefetch_openings = prefetch_openings
        self.prefetch = None
        self.stack = ExitStack()
        self.game = None

    def _select_opening(self, rng, remaining):
        if self.practice:
            if not remaining:
                remaining.extend(rng.permutation(len(self.pool)).tolist())
            return self.pool[remaining.pop()]
        return self.pool[rng.integers(len(self.pool))]

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self._close_current()
        if seed is not None:
            self.remaining_bouts.clear()
        self.opening = self._select_opening(self.np_random, self.remaining_bouts)
        options = {"route": True} if self.task == "route" else {}
        if self.visual:
            options.update(route=True, visual=True)
        if self.prefetch_openings:
            if self.prefetch is None:
                self.prefetch = OpeningPrefetch()
            self.stack, self.game = self.prefetch.take(
                self.opening, lambda: self.factory(self.opening, **options)
            )
            # Predict a start without consuming a draw from the live episode RNG.
            next_start = self._select_opening(deepcopy(self.np_random), self.remaining_bouts.copy())
            self.prefetch.stage(next_start, self.factory(next_start, **options))
        else:
            self.game = self.stack.enter_context(self.factory(self.opening, **options))
        self.game.capture_transition = self.review_dir is not None
        self.decisions = 0
        self.route = RouteProgress(self.game.obs) if self.task == "route" else None
        self._push(self.game.obs, reset=True)
        return self._observation(), {"opening": self.opening.name}

    def _push(self, obs, *, reset=False):
        frame = self._frame(obs)
        if reset:
            self.history.clear()
            self.history.extend([frame] * HISTORY)
        else:
            self.history.append(frame)

    def _frame(self, obs):
        return features(obs)

    def _observation(self):
        return np.concatenate(self.history)

    def _fight_action(self, action):
        obs, reward, verdict, truncated = self.game.step_result(
            MASKS[action], frames=4, frame_limit=self.frame_limit
        )
        self._push(obs)
        return obs, reward, verdict, truncated

    def step(self, action):
        if self.game is None or self.game.done:
            raise gym.error.ResetNeeded("Reset before starting another episode")
        if not self.action_space.contains(action):
            raise ValueError(f"Invalid action: {action}")
        before = self.game.frames
        obs, reward, verdict, truncated = self._fight_action(action)
        self.decisions += 1
        winner = verdict.winner if verdict else None
        reason = verdict.reason if verdict else ("frame_limit" if truncated else None)
        terminated = verdict is not None
        review = None
        route_clear = None
        ending_frame = None
        boss_victory_frame = None
        if self.route and verdict:
            self.route.record(self.game, verdict)
            if winner == "p1":
                victory = (self.game.frames, obs)
                if obs.opponent_id == OROCHI:
                    boss_victory_frame = self.game.frames
                reason = self.game.next_bout(self.frame_limit)
                obs = self.game.obs
                winner = None
                terminated, truncated = False, reason is not None
                if reason == "ending_verified":
                    ending_frame = self.game.frames
                    winner, terminated, truncated = "p1", True, False
                    if self.game.route_from_start:
                        reason, route_clear = "one_life_clear", True
                    else:
                        reason = "partial_route_ending"
                elif not truncated:
                    self.route.start_frame = self.game.frames
                    self.route.opponent = obs.opponent_id
                if self.review_dir and (
                    reason
                    in {
                        "one_life_clear",
                        "partial_route_ending",
                        "transition_unverified",
                        "fighter_changed",
                        "player_mode_changed",
                    }
                    or (boss_victory_frame is not None and reason == "frame_limit")
                ):
                    directory = self.review_dir / uuid4().hex
                    directory.mkdir(parents=True)
                    samples = [
                        victory,
                        *getattr(self.game, "transition_samples", []),
                        (self.game.frames, obs),
                    ]
                    for frame, sample in dict(samples).items():
                        image = Image.frombytes(
                            "RGB", (sample.width, sample.height), sample.pixels, "raw", "BGRX"
                        )
                        image.save(directory / f"{frame:06d}.png")
                    review = str(directory)
                self._push(obs, reset=True)
            elif (winner == "p2" or reason == "double_ko") and self.game.route_from_start:
                route_clear = False
            elif winner == "draw":
                # A tied clock alone does not establish Iori's elimination.
                winner, reason, terminated, truncated = None, "draw_unverified", False, True
        # End credits no longer contain live HUD values. Keep the last bout HP in the score.
        score_obs = victory[1] if ending_frame is not None else obs
        info = {
            "opening": self.opening.name,
            "practice": self.practice,
            **({"difficulty": self.game.difficulty} if self.practice else {}),
            "opponent": self.route.opponent if self.route else obs.opponent_id,
            "frames": self.game.frames,
            "delta_frames": self.game.frames - before,
            "decisions": self.decisions,
            "p1_hp": score_obs.p1,
            "p2_hp": score_obs.p2,
            "winner": winner,
            "reason": reason,
            **(
                {
                    "difficulty": self.game.difficulty,
                    "route_from_start": self.game.route_from_start,
                    "route_clear": route_clear,
                    "ending_frame": ending_frame,
                    "boss_victory_frame": boss_victory_frame,
                    "review_frames_dir": review,
                    **self.route.info(),
                }
                if self.route
                else {}
            ),
        }
        return (
            self._observation(),
            float(reward),
            terminated,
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
        try:
            self._close_current()
        finally:
            if self.prefetch is not None:
                prefetch, self.prefetch = self.prefetch, None
                prefetch.close()

    def _close_current(self):
        self.stack.close()
        self.history.clear()
        self.game = None
