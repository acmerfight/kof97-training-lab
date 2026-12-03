"""Measure the real Level 8 PPO loop on Apple Silicon. Run candidates serially."""

import argparse
import csv
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from statistics import median

import psutil


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefetch-openings", action="store_true")
    parser.add_argument("--workers", required=True, type=int)
    parser.add_argument("--torch-threads", type=int, default=4)
    parser.add_argument("--seed", type=int, default=197)
    parser.add_argument("--warm-batches", type=int, default=16)
    parser.add_argument("--measure-batches", type=int, default=16)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    batch = 768
    if args.workers < 2 or batch % args.workers or batch // args.workers < 2:
        parser.error("Choose a worker count that divides 768 with at least two steps per worker")
    if args.warm_batches < 1 or args.measure_batches < 2:
        parser.error("Warm up for at least one batch and measure at least two")
    steps = batch * (args.warm_batches + args.measure_batches)
    run = args.out.resolve()
    run.mkdir(parents=True)
    practice = round(23 * args.workers / 64)
    command = [
        sys.executable,
        "-m",
        "koflab.train",
        "--device",
        "mps",
        "--bout-outcome-reward",
        "--seed",
        str(args.seed),
        "--workers",
        str(args.workers),
        "--practice-workers",
        str(practice),
        "--rollout",
        str(batch // args.workers),
        "--torch-threads",
        str(args.torch_threads),
        "--steps",
        str(steps),
        "--checkpoint-every",
        str(steps),
        "--out",
        str(run / "train"),
    ]
    if args.prefetch_openings:
        command.append("--prefetch-openings")
    swap0 = psutil.swap_memory().used
    swap_peak = swap0
    min_available = psutil.virtual_memory().available
    warning_samples = 0
    reason = None
    started = time.monotonic()
    with (run / "train.log").open("w") as log:
        proc = subprocess.Popen(
            command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            while proc.poll() is None:
                swap = psutil.swap_memory().used
                available = psutil.virtual_memory().available
                pressure = int(
                    subprocess.check_output(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"])
                )
                min_available = min(min_available, available)
                swap_peak = max(swap_peak, swap)
                warning_samples = warning_samples + 1 if pressure >= 2 else 0
                if (
                    pressure >= 4
                    or warning_samples >= 4
                    or available < 3 * 2**30
                    or swap - swap0 > 2 * 2**30
                ):
                    reason = f"memory pressure={pressure}, warning samples={warning_samples}, available={available}, swap growth={swap - swap0}"
                    break
                time.sleep(2)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
    result = {
        "workers": args.workers,
        "torch_threads": args.torch_threads,
        "practice": practice,
        "seed": args.seed,
        "prefetch_openings": args.prefetch_openings,
        "rollout": batch // args.workers,
        "warm_batches": args.warm_batches,
        "measured_batches": args.measure_batches,
        "min_available_gib": min_available / 2**30,
        "peak_swap_growth_gib": (swap_peak - swap0) / 2**30,
        "elapsed_s": time.monotonic() - started,
        "exit_code": proc.returncode,
        "stopped_for": reason,
    }
    if not proc.returncode and not reason:
        work = run / "train"
        state = json.loads((work / "status.json").read_text())
        with (work / "progress.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        assert state["status"] == "completed" and state["decisions"] == steps
        assert len(rows) == args.warm_batches + args.measure_batches
        assert state["last_validation"]["eligible_attempts"] == 4
        measured = rows[args.warm_batches :]
        before = rows[args.warm_batches - 1]

        def seconds(r):
            return float(r["perf/rollout_seconds"]) + float(r["perf/policy_update_seconds"])

        times = [seconds(r) for r in measured]
        frames = int(float(rows[-1]["arcade/game_frames"]) - float(before["arcade/game_frames"]))
        decisions = batch * len(times)
        result.update(
            wall_s=state["elapsed_s"],
            all_decisions_s=steps / state["elapsed_s"],
            training_decisions_s=steps / sum(map(seconds, rows)),
            measured_decisions=decisions,
            decisions_s=decisions / sum(times),
            frames_s=frames / sum(times),
            sampling_s=sum(float(r["perf/rollout_seconds"]) for r in measured),
            update_s=sum(float(r["perf/policy_update_seconds"]) for r in measured),
            median_batch_s=median(times),
            fastest_batch_decisions_s=batch / min(times),
            max_sampled_rss_gib=max(float(r["system/process_tree_rss_mib"]) for r in rows) / 1024,
            measured_episodes=int(
                float(rows[-1]["arcade/completed_episodes"])
                - float(before["arcade/completed_episodes"])
            ),
            validation=state["last_validation"],
        )
    (run / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)
    if proc.returncode or reason:
        sys.exit(2)


if __name__ == "__main__":
    main()
