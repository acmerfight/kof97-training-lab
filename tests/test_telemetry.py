import json

import pytest

from koflab.status import inspect_run
from koflab.telemetry import run_log, save_checkpoint


@pytest.mark.parametrize(
    "error,status", [(ValueError("bad state"), "failed"), (KeyboardInterrupt(), "interrupted")]
)
def test_abnormal_exit_preserves_progress(tmp_path, error, status):
    directory = tmp_path / "run"
    with pytest.raises(type(error)), run_log(directory, "training", {"seed": 5}) as log:
        log.state.update(game_frames=16, decisions=4)
        log.emit("heartbeat")
        raise error
    state = inspect_run(directory)
    assert (state["status"], state["game_frames"], state["decisions"]) == (status, 16, 4)
    assert (directory / "error.log").read_text().startswith("Traceback")
    entries = [json.loads(line) for line in (directory / "events.jsonl").read_text().splitlines()]
    assert [e["event"] for e in entries] == ["started", "heartbeat", "stopped"]
    assert {e["run_id"] for e in entries} == {state["run_id"]}


def test_unpublished_partial_checkpoint(tmp_path):
    class Broken:
        def save(self, f):
            f.write(b"partial")
            raise OSError("out of space")

    target = tmp_path / "best.zip"
    target.write_bytes(b"previous")
    with pytest.raises(OSError, match="space"):
        save_checkpoint(Broken(), tmp_path, target.name)
    assert target.read_bytes() == b"previous"
    assert list(tmp_path.iterdir()) == [target]


def test_unclean_process_exit_is_read_only(tmp_path):
    directory = tmp_path / "run"
    with run_log(directory, "training", {}) as log:
        log.state["process_created_at"] = 0  # simulate PID reuse
        log.emit("heartbeat")
        assert inspect_run(directory)["status"] == "exited_without_final_event"
        assert json.loads((directory / "status.json").read_text())["status"] == "running"


def test_status_distinguishes_stale_process_and_validation_warnings(tmp_path):
    from datetime import UTC, datetime, timedelta

    directory = tmp_path / "run"
    with run_log(directory, "training", {}) as log:
        log.state.update(
            decisions=140,
            parent_decisions=100,
            target_decisions=200,
            last_validation={"mean_dominant_action_fraction": 1, "unresolved_attempts": 1},
        )
        log.emit("heartbeat")
        path = directory / "status.json"
        data = json.loads(path.read_text())
        data["updated_at"] = (datetime.now(UTC) - timedelta(seconds=95)).isoformat()
        path.write_text(json.dumps(data))
        status = inspect_run(directory)
        assert status["status"] == "running"
        assert status["segment_progress_pct"] == 40
        assert set(status["warnings"]) == {
            "no_recent_progress",
            "validation_action_concentration",
            "unresolved_validation_routes",
        }


def test_native_frame_budget_reports_progress_and_normal_completion(tmp_path):
    directory = tmp_path / "frames"
    with run_log(directory, "training", {}) as log:
        log.state.update(
            decisions=64, target_decisions=1024, game_frames=512, target_game_frames=640
        )
        log.emit("heartbeat")
        assert inspect_run(directory)["segment_progress_pct"] == 80
        log.state.update(decisions=128, game_frames=752, stop_reason="game_frame_budget")
    status = inspect_run(directory)
    assert (status["status"], status["segment_progress_pct"]) == ("completed", 100)
