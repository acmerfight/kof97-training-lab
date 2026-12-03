"""Continuous, single-credit arcade play from a fixed ordinary-Iori opening."""

import json
from functools import cache
from pathlib import Path

from PIL import Image

IORI = 0x1B
OROCHI = 0x1E
FIGHT_PHASES = {0x00, 0x20}
# The unskipped story before the berserk fighter exceeds 5,200 frames on Level 4.
TRANSITION_LIMIT = 12000
ENDING_LIMIT = 24000
ROUTE_FRAME_LIMIT = 120000

# Verified against the names displayed in combat on this ROM.
OPPONENT_NAMES = {
    3: "Terry Bogard",
    5: "Joe Higashi",
    9: "Leona",
    10: "Ralf",
    11: "Clark",
    15: "Chizuru Kagura",
    16: "Mai Shiranui",
    17: "King",
    OROCHI: "Orochi",
}


@cache
def _credit_template():
    with Image.open(Path(__file__).with_name("data") / "orochi-credits.png") as marker:
        return marker.tobytes()


def shows_end_credits(obs):
    """Match both producer credit lines while they scroll, ignoring the blinking coin prompt."""
    if (obs.width, obs.height) != (320, 224):
        return False
    rgb = Image.frombytes("RGB", (320, 224), obs.pixels, "raw", "BGRX")
    strip = rgb.crop((64, 16, 256, 216)).convert("L").point(lambda v: 255 if v >= 128 else 0, "1")
    rows = strip.tobytes()
    marker = _credit_template()
    index = rows.find(marker)
    while index >= 0:
        if index % (strip.width // 8) == 0:
            return True
        index = rows.find(marker, index + 1)
    return False


def route_bridge(module, start, *, frame_lags=(), practice=False):
    class ArcadeGame(module.Round):
        def read_identity(self):
            fields = self.process.stdout.readline().split()
            if len(fields) != 9 or fields[0] != b"PLAYER":
                raise RuntimeError("Incomplete route bridge frame")
            (
                self.player_id,
                self.p1_mode,
                self.p2_mode,
                self.difficulty,
                self.in_match,
                self.backdrop,
                self.beaten_teams,
                self.round_index,
            ) = map(int, fields[1:])
            size = len(self.obs.pixels)
            self.lagged_pixels = tuple(self.process.stdout.read(size) for _ in frame_lags)
            if any(len(pixels) != size for pixels in self.lagged_pixels):
                raise RuntimeError("Incomplete native framebuffer history")

        def reset(self):
            if practice:
                # The pinned round bridge requires both fighters at full health.
                # Within a team, Iori can start the next fight below full health.
                self.close()
                self.process = self._start_process()
                obs = self.obs = module.read_frame(self.process.stdout)
                if not (obs.p1_raw <= 103 and obs.p2_raw == 103 and obs.timer_raw == 0x60):
                    raise ValueError(
                        "Practice state must start at the opening bell with a live Iori"
                    )
                self.steps = self.frames = 0
                self.done = False
            else:
                obs = super().reset()
            self.read_identity()
            if self.player_id != IORI or obs.phase_raw not in FIGHT_PHASES or not self.in_match:
                raise ValueError("Route opening must start with ordinary Iori in active combat")
            if (self.p1_mode, self.p2_mode) != (1, 0):
                raise ValueError("Route opening must be a single-player arcade game")
            self.route_from_start = (
                not practice
                and self.beaten_teams == 0
                and self.round_index == 0
                and self.backdrop < 6
                and obs.timer_raw == 0x60
                and obs.opponent_id != OROCHI
            )
            return obs

        input_changes = ""

        def step_command(self, inputs, frame_limit):
            # Keep the pinned bridge's frame limit, reward, KO and time-over semantics.
            # The suffix schedules controller changes after the indicated native frame.
            duration = 0
            changes = []
            for mask, count in inputs:
                if duration:
                    changes.append(f" {duration}:{mask}")
                duration += count
            self.input_changes = "".join(changes)
            try:
                return self.step_result(inputs[0][0], frames=duration, frame_limit=frame_limit)
            finally:
                self.input_changes = ""

        def _advance(self, *args, stop_mode, **kwargs):
            obs = super()._advance(*args, stop_mode=stop_mode + self.input_changes, **kwargs)
            self.read_identity()
            return obs

        def next_bout(self, frame_limit):
            # The native sampler stops on the first playable frame even inside a batch.
            self.transition_samples = []
            next_sample = self.frames + 600
            last = self.obs
            boss_win = (
                last.opponent_id == OROCHI
                and self.backdrop == 7
                and self.player_id == IORI
                and (self.p1_mode, self.p2_mode) == (1, 0)
                and self.in_match
                and last.p1_raw < 128
                and (last.p2_raw >= 128 or (last.time_over and last.p1_raw > last.p2_raw))
            )
            deadline = min(
                frame_limit, self.frames + (ENDING_LIMIT if boss_win else TRANSITION_LIMIT)
            )
            while self.frames < deadline:
                obs = self._advance(
                    0, min(24 if boss_win else 120, deadline - self.frames), 0, stop_mode="arrival"
                )
                if boss_win and not self.in_match and self.p2_mode == 0 and shows_end_credits(obs):
                    return "ending_verified"
                if getattr(self, "capture_transition", False) and self.frames >= next_sample:
                    self.transition_samples.append((self.frames, obs))
                    next_sample += 600
                if (
                    self.in_match
                    and obs.phase_raw in FIGHT_PHASES
                    and max(obs.p1_raw, obs.p2_raw) < 128
                    and obs.timer_raw
                ):
                    if boss_win:
                        return "transition_unverified"
                    if (self.p1_mode, self.p2_mode) != (1, 0):
                        return "player_mode_changed"
                    if self.player_id != IORI:
                        return "fighter_changed"
                    if self.frames == frame_limit:
                        return "frame_limit"
                    self.done = False
                    return None
            return "frame_limit" if self.frames == frame_limit else "transition_unverified"

    return ArcadeGame(start)


class RouteProgress:
    def __init__(self, opening_obs):
        self.start_frame = 0
        self.opponent = opening_obs.opponent_id
        self.bouts = []
        self.defeated = 0

    def record(self, game, verdict):
        self.bouts.append(
            {
                "opponent": self.opponent,
                "opponent_name": OPPONENT_NAMES.get(self.opponent),
                "start_frame": self.start_frame,
                "end_frame": game.frames,
                "winner": verdict.winner,
                "reason": verdict.reason,
                "p1_hp": game.obs.p1,
                "p2_hp": game.obs.p2,
            }
        )
        self.defeated += verdict.winner == "p1"

    def info(self):
        return {
            "defeated": self.defeated,
            "opponent_name": OPPONENT_NAMES.get(self.opponent),
            "bouts_json": json.dumps(self.bouts, separators=(",", ":")),
        }
