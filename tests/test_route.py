from koflab.evaluate import summarize


def test_route_summary_distinguishes_elimination_and_unknown_transitions():
    rows = [
        {"opponent": 17, "winner": "p2", "reason": "time_over", "defeated": 1},
        {"opponent": 10, "winner": None, "reason": "double_ko", "defeated": 3},
        {"opponent": 15, "winner": None, "reason": "transition_unverified", "defeated": 3},
    ]
    summary = summarize(rows)
    assert summary["losses_by_opponent"] == {"17": 1, "10": 1}
    assert summary["max_defeated"] == 3
    assert "win_rate" not in summary


def test_count_bouts_and_requested_action_concentration():
    import json

    summary = summarize(
        [
            {
                "opponent": 17,
                "winner": "p2",
                "reason": "ko",
                "defeated": 1,
                "dominant_action_fraction": 1.0,
                "bouts_json": json.dumps(
                    [{"opponent": 16, "winner": "p1"}, {"opponent": 17, "winner": "p2"}]
                ),
            }
        ]
    )
    assert summary["by_bout_opponent"] == {
        "16": {"bouts": 1, "wins": 1},
        "17": {"bouts": 1, "wins": 0},
    }
    assert summary["mean_dominant_action_fraction"] == 1.0
    assert summary["clear_rate"] is None


def test_only_adjudicated_full_runs_get_a_clear_rate():
    def row(from_start, cleared, reason):
        return {
            "opponent": 30,
            "winner": "p2" if cleared is False else None,
            "defeated": 0,
            "reason": reason,
            "route_from_start": from_start,
            "route_clear": cleared,
        }

    success = row(True, True, "one_life_clear")
    loss = row(True, False, "ko")
    partial = row(False, None, "partial_route_ending")
    cap = row(True, None, "frame_limit")
    settled = summarize([success, loss, partial])
    assert (settled["attempts"], settled["eligible_attempts"], settled["confirmed_clears"]) == (
        3,
        2,
        1,
    )
    assert settled["clear_rate"] == 0.5
    unknown = summarize([success, cap])
    assert unknown["clear_rate"] is None and unknown["unresolved_attempts"] == 1
    assert summarize([partial])["clear_rate"] is None


def test_staff_recognition_uses_both_scrolling_credit_lines():
    from pathlib import Path
    from types import SimpleNamespace

    from PIL import Image

    from koflab.route import shows_end_credits

    directory = Path(__file__).resolve().parents[1] / "benchmarks/ending-level4"

    def recognized(image):
        obs = SimpleNamespace(
            width=image.width, height=image.height, pixels=image.tobytes("raw", "BGRX")
        )
        return shows_end_credits(obs)

    with Image.open(directory / "credits.png") as frame:
        assert recognized(frame)
        shifted = Image.new("RGB", frame.size)
        shifted.paste(frame, (0, -64))
        assert recognized(shifted)
        # A single matching role without the following producer name is insufficient.
        title_only = Image.new("RGB", frame.size)
        with Image.open(directory.parents[1] / "koflab/data/orochi-credits.png") as marker:
            title_only.paste(marker.crop((0, 0, marker.width, 15)), (64, 80))
        assert not recognized(title_only)
    for name in ("orochi-ko.png", "epilogue.png"):
        with Image.open(directory / name) as frame:
            assert not recognized(frame)


def test_best_route_checkpoint_matches_the_one_life_objective():
    from koflab.train import validation_rank

    summary = {"attempts": 4, "eligible_attempts": 4, "clear_rate": 0, "mean_defeated": 10}
    assert validation_rank(dict(summary, clear_rate=0.25, mean_defeated=6)) > validation_rank(
        summary
    )
    assert validation_rank(dict(summary, mean_defeated=11)) > validation_rank(summary)
    assert validation_rank(dict(summary, clear_rate=None)) is None
    assert validation_rank(dict(summary, eligible_attempts=3)) is None


def test_maximum_difficulty_replay_rejects_lower_difficulty():
    from types import SimpleNamespace

    import pytest

    from koflab.evaluate import MAX_REPLAY, ending_replay

    opening = SimpleNamespace(source="level8-v1-000")
    game = SimpleNamespace(difficulty=4, route_from_start=True)
    with pytest.raises(ValueError, match="Level 8"):
        next(ending_replay(opening, "vision", "route", MAX_REPLAY, game))
