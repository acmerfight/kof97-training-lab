"""Inspect the last durable progress and detect an unclean local process exit."""

import argparse
import json
import socket
from datetime import UTC, datetime
from pathlib import Path
from time import sleep

import psutil


def inspect_run(directory, *, stale_after=90):
    status = json.loads((directory / "status.json").read_text())
    status["seconds_since_event"] = round(
        (datetime.now(UTC) - datetime.fromisoformat(status["updated_at"])).total_seconds(), 1
    )
    if status["status"] == "running" and status.get("host") == socket.gethostname():
        try:
            process = psutil.Process(status["pid"])
            same = process.create_time() == status["process_created_at"]
            if not same or process.status() == psutil.STATUS_ZOMBIE:
                status["status"] = "exited_without_final_event"
        except psutil.NoSuchProcess:
            status["status"] = "exited_without_final_event"
        except psutil.AccessDenied:
            status["process_check"] = "access_denied"
    warnings = []
    if status["status"] == "running" and status["seconds_since_event"] > stale_after:
        warnings.append("no_recent_progress")
    validation = status.get("last_validation") or status.get("evaluation_summary", {})
    if validation.get("mean_dominant_action_fraction", 0) >= 0.95:
        warnings.append("validation_action_concentration")
    best = status.get("best_validation", {})
    if (
        validation.get("eligible_attempts") == validation.get("attempts")
        and validation.get("clear_rate") is not None
        and best.get("clear_rate") is not None
        and (validation["clear_rate"], validation["mean_defeated"])
        < (best["clear_rate"], best["mean_defeated"])
    ):
        warnings.append("validation_below_best")
    if validation.get("eligible_attempts") != validation.get("attempts"):
        warnings.append("ineligible_validation_routes")
    if validation.get("unresolved_attempts", 0):
        warnings.append("unresolved_validation_routes")
    status["warnings"] = warnings
    target = status.get("target_decisions")
    if target:
        parent = status.get("parent_decisions", 0)
        completed = status["decisions"] - parent
        status["segment_progress_pct"] = round(
            100 * min(1, max(0, completed / (target - parent))), 1
        )
        if completed > 0 and status["elapsed_s"] > 0:
            rate = completed / status["elapsed_s"]
            status["segment_decisions_per_second"] = round(rate, 2)
            if status["status"] == "running":
                status["eta_seconds"] = round(max(0, target - status["decisions"]) / rate)
    frame_target = status.get("target_game_frames")
    if frame_target and status.get("game_frames"):
        frames = status["game_frames"]
        status["segment_progress_pct"] = max(
            status.get("segment_progress_pct", 0), round(100 * min(1, frames / frame_target), 1)
        )
        if status["status"] == "running" and status["elapsed_s"] > 0:
            frame_eta = round(max(0, frame_target - frames) * status["elapsed_s"] / frames)
            status["eta_seconds"] = min(frame_eta, status.get("eta_seconds", frame_eta))
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument("--watch", action="store_true", help="Refresh until the run exits")
    controls.add_argument(
        "--request-stop", action="store_true", help="Save and stop at a PPO update boundary"
    )
    parser.add_argument("--interval", type=int, default=5, help="Watch refresh interval in seconds")
    parser.add_argument(
        "--stale-after", type=int, default=90, help="Warn after this many seconds without an event"
    )
    args = parser.parse_args()
    if min(args.interval, args.stale_after) < 1:
        parser.error("Intervals must be positive")
    if not (args.directory / "status.json").exists():
        parser.error(
            "No status.json in this directory. Older runs retain progress.csv and TensorBoard logs."
        )
    while True:
        status = inspect_run(args.directory, stale_after=args.stale_after)
        if args.request_stop:
            if status["kind"] != "training" or status["status"] != "running":
                parser.error("The specified run is not actively training")
            (args.directory / "STOP").touch(exist_ok=True)
            print("Requested stop at the next completed PPO update.")
            return
        print(json.dumps(status, indent=None if args.watch else 2), flush=True)
        if not args.watch or status["status"] != "running":
            return
        sleep(args.interval)


if __name__ == "__main__":
    main()
