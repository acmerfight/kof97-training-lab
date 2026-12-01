"""Inspect the last durable progress and detect an unclean local process exit."""

import argparse
import json
import socket
from datetime import UTC, datetime
from pathlib import Path

import psutil


def inspect_run(directory):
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
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if not (args.directory / "status.json").exists():
        parser.error(
            "No status.json in this directory. Older runs retain progress.csv and TensorBoard logs."
        )
    print(json.dumps(inspect_run(args.directory), indent=2))


if __name__ == "__main__":
    main()
