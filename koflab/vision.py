"""Player-visible battle frames, P1 meter and screen-relative joystick commands."""

from collections import Counter
from dataclasses import dataclass
from functools import partial

import cv2
import numpy as np
from gymnasium import spaces
from PIL import Image

from .env import ACTIONS, KofEnv


@dataclass(frozen=True)
class Command:
    name: str
    inputs: tuple[tuple[int, int], ...]  # (P1 button mask, emulator frames)
    needs_stock: bool = False
    activate_max: bool = False


def motion(notation, right):
    """Compile the pinned Iori move notation using the explicitly chosen direction."""
    forward, back = (8, 4) if right else (4, 8)
    directions = (back | 2, 2, forward | 2, back, 0, forward, back | 1, 1, forward | 1)
    inputs = []
    for token in notation.split():
        keys, _, duration = token.partition(":")
        mask = directions[int(keys[0]) - 1]
        for button in keys[1:]:
            mask |= ACTIONS[button]
        inputs.append((mask, int(duration or (6 if keys[1:] else 3))))
    return tuple(inputs)


def commands():
    # Keep the original control indices usable for fixed-script regression.
    result = [Command(name, ((mask, 4),)) for name, mask in ACTIONS.items()]
    for name, mask in (("down_A", 18), ("down_C", 66), ("down_D", 130), ("CD", 192), ("AB", 48)):
        result.append(Command(name, ((mask, 4),)))
    result.append(Command("activate_max", motion("5ABC", True), True, True))
    # Source: the pinned upstream iori_moves.py; ordinary ADVANCED Iori.
    # Pickup, recovery, hit confirms and facing are never checked in RAM.
    for side, right in (("left", False), ("right", True)):
        for name, notation in (
            ("run", "6 5 6:14"),
            ("backdash", "4 5 4:14"),
            ("roll", "6:6 6AB"),
            ("yumebiki", "6:5 6A:3 6:4 6A:8"),
            ("goufu", "6B"),
            ("yuriori", "9:17 4B"),
            ("throw_C", "6C"),
            ("throw_D", "6D"),
        ):
            result.append(Command(f"{side}_{name}", motion(notation, right)))
        for name, prefix, buttons in (
            ("yamibarai", "2 3 6", "AC"),
            ("oniyaki", "6 2 3", "AC"),
            ("aoihana", "2 1 4", "AC"),
            ("kuzukaze", "4 1 2 3 6", "AC"),
            ("kototsuki", "6 3 2 1 4", "BD"),
            ("yaotome", "2 3 6 3 2 1 4", "AC"),
            ("sakazuki", "2 1 4 1 2 3 6", "AC"),
        ):
            for button in buttons:
                result.append(
                    Command(
                        f"{side}_{name}_{button}",
                        motion(prefix + button, right),
                        needs_stock=name in ("yaotome", "sakazuki"),
                    )
                )
    return tuple(result)


COMMANDS = commands()
DEFAULT_PROFILE = "motion84-v1"
GRAY_PROFILE = "gray160-v1"
LEGACY_PROFILE = "legacy112-v1"
# Native lags exclude the current frame, which is already in the referee packet.
FRAME_LAGS = {DEFAULT_PROFILE: (32, 24, 16, 8), GRAY_PROFILE: (12, 8, 4), LEGACY_PROFILE: ()}
FRAME_SHAPES = {
    DEFAULT_PROFILE: (3, 84, 84),
    GRAY_PROFILE: (4, 112, 160),
    LEGACY_PROFILE: (4, 84, 112),
}


def resolve_profile(interface, requested=None, model=None):
    if interface != "vision":
        if requested is not None:
            raise ValueError("A vision profile requires the vision interface")
        return None
    if model is None:
        return requested or DEFAULT_PROFILE
    stored = getattr(model, "koflab_contract", {}).get("vision_profile")
    if stored is None:
        # The historical public model predates profiles and used segment-end grayscale.
        stored = LEGACY_PROFILE
    if stored not in FRAME_SHAPES or requested not in (None, stored):
        raise ValueError(f"Checkpoint vision profile {stored!r} conflicts with {requested!r}")
    if not isinstance(model.observation_space, spaces.Dict) or (
        model.observation_space["frames"].shape != FRAME_SHAPES[stored]
    ):
        raise ValueError(f"Checkpoint observation space is incompatible with {stored}")
    return stored


_DIM_BACKGROUND = (np.arange(256) * 0.35).astype(np.uint8)


def motion_frame(buffers, width, height, age):
    # RGB at native times t-32, -24, -16, -8 and t. Earlier samples build the masks.
    crop_w, crop_h = min(256, width), min(200, height)
    x, y = (width - crop_w) // 2, (height - crop_h) // 2
    rgb = []
    for pixels in buffers:
        bgrx = np.frombuffer(pixels, np.uint8).reshape(height, width, 4)
        crop = bgrx[y : y + crop_h, x : x + crop_w]
        rgb.append(cv2.cvtColor(crop, cv2.COLOR_BGRA2RGB))
    gray = [cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY) for frame in rgb]
    channels = []
    for channel, lag in enumerate((16, 8, 0)):
        i = channel + 2
        frame = rgb[i]
        if age >= lag + 16:
            change = np.maximum(
                cv2.absdiff(gray[i - 2], gray[i - 1]), cv2.absdiff(gray[i - 1], gray[i])
            )
            blur = cv2.GaussianBlur(change, (5, 5), 0)
            _, mask = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            mask = cv2.dilate(mask, np.ones((3, 3), np.uint8))
            frame = cv2.copyTo(frame, mask, cv2.LUT(frame, _DIM_BACKGROUND))
        channels.append(cv2.resize(frame, (84, 84), interpolation=cv2.INTER_LINEAR)[:, :, channel])
    return np.stack(channels)


def action_spec(interface):
    if interface == "state":
        return [[name, mask] for name, mask in ACTIONS.items()]
    return [
        {
            "name": c.name,
            "inputs": [list(pair) for pair in c.inputs],
            "needs_stock": c.needs_stock,
            "activate_max": c.activate_max,
        }
        for c in COMMANDS
    ]


def available(command, obs):
    return (not command.needs_stock or obs.stocks > 0) and (
        not command.activate_max or not obs.max_active
    )


class VisionEnv(KofEnv):
    visual = True

    def __init__(self, *args, profile=DEFAULT_PROFILE, **kwargs):
        super().__init__(*args, **kwargs)
        self.profile = profile
        self.frame_lags = FRAME_LAGS[profile]
        if self.frame_lags:
            self.factory = partial(self.factory, frame_lags=self.frame_lags)
        if profile == DEFAULT_PROFILE:
            cv2.setNumThreads(1)
        self.action_space = spaces.Discrete(len(COMMANDS))
        self.observation_space = spaces.Dict(
            {
                "frames": spaces.Box(0, 255, FRAME_SHAPES[profile], np.uint8),
                "meter": spaces.Box(0, 1, (3,), np.float32),
            }
        )

    def reset(self, **kwargs):
        self.command_counts = Counter()
        self.meter_blocks = 0
        return super().reset(**kwargs)

    def _push(self, obs, *, reset=False):
        if self.profile == LEGACY_PROFILE:
            super()._push(obs, reset=reset)
        elif reset:
            self.first_frame = obs.frame_number
            self.first_pixels = obs.pixels

    def _frame(self, obs):
        return self._gray(obs, obs.pixels, (112, 84))

    @staticmethod
    def _gray(obs, pixels, size):
        rgb = Image.frombytes("RGB", (obs.width, obs.height), pixels, "raw", "BGRX")
        return np.asarray(rgb.convert("L").resize(size, Image.Resampling.BOX))

    def _observation(self):
        obs = self.game.obs
        meter = np.array(
            [min(obs.stocks, 5) / 5, (obs.power_gauge // 8) / 31, float(obs.max_active)],
            dtype=np.float32,
        )
        if self.profile == LEGACY_PROFILE:
            frames = np.stack(self.history)
        else:
            age = obs.frame_number - self.first_frame
            buffers = [
                pixels if lag <= age else self.first_pixels
                for lag, pixels in zip(self.frame_lags, self.game.lagged_pixels, strict=True)
            ] + [obs.pixels]
            if self.profile == DEFAULT_PROFILE:
                frames = motion_frame(buffers, obs.width, obs.height, age)
            else:
                frames = np.stack([self._gray(obs, pixels, (160, 112)) for pixels in buffers])
        return {"frames": frames, "meter": meter}

    def _fight_action(self, action):
        command = COMMANDS[int(action)]
        if not available(command, self.game.obs):
            self.meter_blocks += 1
            command = COMMANDS[0]
        self.command_counts[command.name] += 1
        if self.frame_lags:
            return self.game.step_command(command.inputs, self.frame_limit)
        total = 0
        for mask, duration in command.inputs:
            # Keep temporal samples close together even during long motions.
            while duration:
                frames = min(duration, 4)
                obs, reward, verdict, truncated = self.game.step_result(
                    mask, frames=frames, frame_limit=self.frame_limit
                )
                total += reward
                self._push(obs)
                if verdict or truncated:
                    return obs, total, verdict, truncated
                duration -= frames
        return obs, total, None, False

    def step(self, action):
        obs, reward, terminated, truncated, info = super().step(action)
        if terminated or truncated:
            info["meter_blocks"] = self.meter_blocks
            info["commands_executed"] = dict(self.command_counts)
        return obs, reward, terminated, truncated, info


class BoutOutcomeVisionEnv(VisionEnv):
    """Training reward with scaled damage and a signed bonus per decided bout."""

    def _fight_action(self, action):
        obs, hp_delta, verdict, truncated = super()._fight_action(action)
        reward = hp_delta / 103.0
        if verdict is not None:
            if verdict.winner == "p1":
                reward += 1.0
            elif verdict.winner == "p2" or verdict.reason == "double_ko":
                reward -= 1.0
        return obs, reward, verdict, truncated
