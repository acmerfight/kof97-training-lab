"""Continuous, single-credit arcade play from a fixed ordinary-Iori opening."""

import json

IORI = 0x1B
FIGHT_PHASES = {0x00, 0x20}
TRANSITION_LIMIT = 4800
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
}


def route_bridge(module, start):
    class ArcadeGame(module.Round):
        def read_identity(self):
            fields = self.process.stdout.readline().split()
            if len(fields) != 6 or fields[0] != b"PLAYER":
                raise RuntimeError("Incomplete route bridge frame")
            self.player_id, self.p1_mode, self.p2_mode, self.difficulty, self.in_match = map(
                int, fields[1:]
            )

        def reset(self):
            obs = super().reset()
            self.read_identity()
            if self.player_id != IORI or obs.phase_raw not in FIGHT_PHASES or not self.in_match:
                raise ValueError("Route opening must start with ordinary Iori in active combat")
            if (self.p1_mode, self.p2_mode) != (1, 0):
                raise ValueError("Route opening must be a single-player arcade game")
            return obs

        def _advance(self, *args, **kwargs):
            obs = super()._advance(*args, **kwargs)
            self.read_identity()
            return obs

        def next_bout(self, frame_limit):
            # The native sampler stops on the first playable frame even inside a batch.
            self.transition_samples = []
            next_sample = self.frames + 600
            deadline = min(frame_limit, self.frames + TRANSITION_LIMIT)
            while self.frames < deadline:
                obs = self._advance(0, min(120, deadline - self.frames), 0, stop_mode="arrival")
                if getattr(self, "capture_transition", False) and self.frames >= next_sample:
                    self.transition_samples.append((self.frames, obs))
                    next_sample += 600
                if (
                    self.in_match
                    and obs.phase_raw in FIGHT_PHASES
                    and max(obs.p1_raw, obs.p2_raw) < 128
                    and obs.timer_raw
                ):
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
