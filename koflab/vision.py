"""Player-visible battle frames, P1 meter and screen-relative joystick commands."""

from collections import Counter
from dataclasses import dataclass

import numpy as np
from gymnasium import spaces
from PIL import Image

from .env import ACTIONS, HISTORY, KofEnv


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
IMAGE_SIZE = (112, 84)  # width, height; retain the complete arcade HUD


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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.action_space = spaces.Discrete(len(COMMANDS))
        self.observation_space = spaces.Dict(
            {
                "frames": spaces.Box(0, 255, (HISTORY, IMAGE_SIZE[1], IMAGE_SIZE[0]), np.uint8),
                "meter": spaces.Box(0, 1, (3,), np.float32),
            }
        )

    def reset(self, **kwargs):
        self.command_counts = Counter()
        self.meter_blocks = 0
        return super().reset(**kwargs)

    def _frame(self, obs):
        image = Image.frombytes("RGB", (obs.width, obs.height), obs.pixels, "raw", "BGRX")
        return np.asarray(image.convert("L").resize(IMAGE_SIZE, Image.Resampling.BOX))

    def _observation(self):
        obs = self.game.obs
        meter = np.array(
            [min(obs.stocks, 5) / 5, (obs.power_gauge // 8) / 31, float(obs.max_active)],
            dtype=np.float32,
        )
        return {"frames": np.stack(self.history), "meter": meter}

    def _fight_action(self, action):
        command = COMMANDS[int(action)]
        if not available(command, self.game.obs):
            self.meter_blocks += 1
            command = COMMANDS[0]
        self.command_counts[command.name] += 1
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
