"""Durable local run events, checkpoint publication and host measurements."""

import json
import os
import shutil
import signal
import socket
import traceback
from contextlib import contextmanager
from datetime import UTC, datetime
from time import monotonic
from uuid import uuid4

import psutil


def atomic_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n")
    tmp.replace(path)


class RunLog:
    def __init__(self, directory, kind):
        self.directory = directory
        self.started = monotonic()
        self.state = {
            "schema_version": 1,
            "run_id": uuid4().hex,
            "kind": kind,
            "pid": os.getpid(),
            "host": socket.gethostname(),
            "process_created_at": psutil.Process().create_time(),
            "started_at": datetime.now(UTC).isoformat(),
            "status": "running",
            "decisions": 0,
            "game_frames": 0,
        }
        self.events = (directory / "events.jsonl").open("x", buffering=1)

    def emit(self, event, **data):
        now = datetime.now(UTC).isoformat()
        elapsed = round(monotonic() - self.started, 3)
        self.state.update(updated_at=now, elapsed_s=elapsed, last_event=event)
        entry = {**self.state, "event": event, **data}
        self.events.write(
            json.dumps(entry, ensure_ascii=False, default=str, allow_nan=False) + "\n"
        )
        atomic_json(self.directory / "status.json", self.state)


@contextmanager
def run_log(directory, kind, config):
    directory.mkdir(parents=True, exist_ok=False)
    log = RunLog(directory, kind)
    old_term = signal.getsignal(signal.SIGTERM)

    def terminate(signum, frame):
        raise KeyboardInterrupt("Received SIGTERM")

    signal.signal(signal.SIGTERM, terminate)
    try:
        log.emit("started", config=config)
        yield log
    except BaseException as exc:
        log.state["status"] = "interrupted" if isinstance(exc, KeyboardInterrupt) else "failed"
        (directory / "error.log").write_text(traceback.format_exc())
        log.emit("stopped", exception=type(exc).__name__, message=str(exc))
        raise
    else:
        status = (
            "stopped_after_checkpoint"
            if log.state.get("stop_reason") == "requested_after_update"
            else "completed"
        )
        log.state["status"] = status
        log.emit(status)
    finally:
        signal.signal(signal.SIGTERM, old_term)
        log.events.close()


def host_metrics(directory):
    parent = psutil.Process()
    processes = [parent, *parent.children(recursive=True)]
    rss = 0
    for process in processes:
        try:
            rss += process.memory_info().rss
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    memory = psutil.virtual_memory()
    return {
        "system/available_memory_gib": memory.available / 2**30,
        "system/process_tree_rss_mib": rss / 2**20,
        "system/disk_free_gib": shutil.disk_usage(directory).free / 2**30,
    }


def save_checkpoint(model, directory, filename):
    path = directory / filename
    temp = directory / f".{filename}.tmp"
    try:
        with temp.open("wb") as out:
            model.save(out)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return path
