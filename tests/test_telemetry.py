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
