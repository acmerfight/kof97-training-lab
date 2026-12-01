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
