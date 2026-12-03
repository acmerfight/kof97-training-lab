"""Evaluate each selected opening exactly once per policy seed."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from contextlib import ExitStack, contextmanager
from functools import partial
from pathlib import Path
from statistics import mean
from time import monotonic

from .env import ACTIONS, SCRIPT, KofEnv
from .runtime import (
    BOUT_MANIFEST,
    DEFAULT_MANIFEST,
    FORMAL_MANIFEST,
    ROOT,
    manifest_splits,
    openings,
    provenance,
    session,
    sha256,
)
from .telemetry import atomic_json, run_log
from .vision import COMMANDS, FRAME_SHAPES, VisionEnv, action_spec, resolve_profile

MAX_REPLAY = "ending-level8-replay"
ENDING_REPLAYS = ("ending-replay", "ending-clock-replay", MAX_REPLAY)


def ending_replay(opening, interface, task, policy, game):
    level = 8 if policy == MAX_REPLAY else 4
    fixture = json.loads((ROOT / f"benchmarks/ending-level{level}/inputs.json").read_text())
    if (
        (interface, task) != ("vision", "route")
        or game.difficulty != level
        or not game.route_from_start
    ):
        raise ValueError(
            f"The ending replay requires its Level {level} visual arcade route opening"
        )
    if policy == MAX_REPLAY:
        match = (
            opening.source == fixture["opening_source"]
            and hashlib.sha256(game.obs.pixels).hexdigest() == fixture["opening_pixels_sha256"]
        )
    else:
        match = opening.sha256 == fixture["opening_sha256"]
    if not match:
        raise ValueError("Opening differs from the reference ending replay")
    actions = {command.name: i for i, command in enumerate(COMMANDS)}
    for bout in fixture["bouts"]:
        inputs = (
            bout.get("time_over_inputs", bout["inputs"])
            if policy == "ending-clock-replay"
            else bout["inputs"]
        )
        for repeats, cycle in inputs:
            for _ in range(repeats):
                for name in cycle:
                    yield bout["opponent"], actions[name]


def evaluate(
    pool,
    policy="script",
    model=None,
    seed=97,
    video_dir=None,
    *,
    stderr_path=None,
    on_episode=None,
    on_progress=None,
    task="round",
    interface="state",
    vision_profile=None,
):
    vision_profile = resolve_profile(interface, vision_profile, model)
    names = tuple(c.name for c in COMMANDS) if interface == "vision" else tuple(ACTIONS)
    constant = None
    if policy.startswith("constant:"):
        name = policy.removeprefix("constant:")
        if name not in names:
            raise ValueError(f"Unknown {interface} command: {name}")
        constant = names.index(name)
    if hasattr(model, "koflab_contract") and model.koflab_contract["actions"] != action_spec(
        interface
    ):
        raise ValueError("Checkpoint action definition differs from current interface")
    rows = []
    for opening in pool:
        options = {"factory": partial(session, stderr_path=stderr_path)} if stderr_path else {}
        if stderr_path is not None:
            options["review_dir"] = stderr_path.parent / "reviews" / "evaluation"
        env_class = partial(VisionEnv, profile=vision_profile) if interface == "vision" else KofEnv
        env = env_class([opening], render_mode="rgb_array", task=task, **options)
        if model is not None and (
            model.observation_space != env.observation_space
            or model.action_space != env.action_space
        ):
            raise ValueError(
                "Checkpoint observation/action spaces do not match the selected interface"
            )
        with ExitStack() as stack:
            stack.callback(env.close)
            obs, _ = env.reset(seed=seed)
            video = None
            if video_dir:
                import imageio_ffmpeg

                video_dir.mkdir(parents=True, exist_ok=True)
                first = env.render()
                video = imageio_ffmpeg.write_frames(
                    str(video_dir / f"{opening.sha256}.mp4"),
                    (first.shape[1], first.shape[0]),
                    fps=15,
                    codec="libx264",
                )
                next(video)
                stack.callback(video.close)
                video.send(first)
            env.action_space.seed(seed)
            total = 0
            step = 0
            requested = Counter()
            replay = (
                ending_replay(opening, interface, task, policy, env.game)
                if policy in ENDING_REPLAYS
                else None
            )
            next_report = 0.0
            while True:
                if on_progress is not None and monotonic() >= next_report:
                    on_progress(opening.name, len(rows), step, env.game.frames)
                    next_report = monotonic() + 10
                if model is not None:
                    action, _ = model.predict(obs, deterministic=True)
                    action = int(action)
                elif replay is not None:
                    opponent, action = next(replay, (None, None))
                    if opponent != env.route.opponent:
                        raise RuntimeError(
                            f"Ending replay expected opponent {opponent}, observed {env.route.opponent} "
                            f"at decision {step}, frame {env.game.frames}"
                        )
                elif constant is not None:
                    action = constant
                elif policy == "idle":
                    action = 0
                elif policy == "script":
                    step_in_bout = (
                        (env.game.frames - env.route.start_frame) // 4 if env.route else step
                    )
                    action = SCRIPT[step_in_bout % len(SCRIPT)]
                else:
                    action = env.action_space.sample()
                requested[int(action)] += 1
                obs, reward, terminated, truncated, info = env.step(action)
                if policy == MAX_REPLAY and info["difficulty"] != 8:
                    raise RuntimeError("Cabinet difficulty changed during Level 8 replay")
                if video is not None:
                    video.send(env.render())
                total += reward
                step += 1
                if terminated or truncated:
                    if replay is not None and (
                        next(replay, None) is not None or info["route_clear"] is not True
                    ):
                        raise RuntimeError(
                            f"Ending replay ended unexpectedly at {info['frames']}: {info['reason']}"
                        )
                    break
            rows.append(
                dict(
                    **info,
                    episode_return=total,
                    terminated=terminated,
                    truncated=truncated,
                    dominant_action=names[requested.most_common(1)[0][0]],
                    dominant_action_index=requested.most_common(1)[0][0],
                    dominant_action_fraction=max(requested.values()) / step,
                    distinct_actions=len(requested),
                    split=opening.split,
                    source=opening.source,
                    seed=seed,
                    state_sha256=opening.sha256,
                    policy=policy,
                )
            )
            if on_episode:
                on_episode(rows[-1])
    return rows


@contextmanager
def episode_csv(path):
    """Publish each completed opening even if later validation is interrupted."""
    with path.open("x", newline="") as stream:
        writer = None

        def append(row):
            nonlocal writer
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=row)
                writer.writeheader()
            writer.writerow(row)
            stream.flush()

        yield append


def summarize(rows):
    if "defeated" in rows[0]:
        fought = {}
        for row in rows:
            for bout in json.loads(row.get("bouts_json", "[]")):
                totals = fought.setdefault(str(bout["opponent"]), Counter())
                totals["bouts"] += 1
                totals["wins"] += int(bout["winner"] == "p1")
        diagnostics = {}
        if all("dominant_action_fraction" in row for row in rows):
            diagnostics["mean_dominant_action_fraction"] = mean(
                row["dominant_action_fraction"] for row in rows
            )
        eligible = [row for row in rows if row.get("route_from_start") is True]
        clears = sum(row.get("route_clear") is True for row in eligible)
        unresolved = sum(row.get("route_clear") is None for row in eligible)
        return {
            "attempts": len(rows),
            "eligible_attempts": len(eligible),
            "confirmed_clears": clears,
            "unresolved_attempts": unresolved,
            "clear_rate": clears / len(eligible) if eligible and not unresolved else None,
            "by_bout_opponent": fought,
            **diagnostics,
            "mean_defeated": mean(row["defeated"] for row in rows),
            "max_defeated": max(row["defeated"] for row in rows),
            "losses_by_opponent": dict(
                Counter(
                    str(row["opponent"])
                    for row in rows
                    if row["winner"] == "p2" or row["reason"] == "double_ko"
                )
            ),
            "end_reasons": dict(Counter(row["reason"] for row in rows)),
        }

    def aggregate(group):
        outcomes = Counter(row["winner"] or row["reason"] for row in group)
        return {
            "openings": len(group),
            "outcomes": dict(outcomes),
            "win_rate": outcomes["p1"] / len(group),
            "mean_return": mean(row["episode_return"] for row in group),
            "end_reasons": dict(Counter(row["reason"] for row in group)),
        }

    opponents = {}
    for row in rows:
        opponents.setdefault(str(row["opponent"]), []).append(row)
    return {
        **aggregate(rows),
        "by_opponent": {key: aggregate(group) for key, group in opponents.items()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument(
        "--split",
        choices=("regression", "validation", "test", "train", "practice"),
        help="Defaults to validation, or regression for ending replays or regression-only manifests",
    )
    parser.add_argument(
        "--interface",
        choices=("vision", "state"),
        help="Defaults to checkpoint interface, or vision",
    )
    parser.add_argument("--vision-profile", choices=tuple(FRAME_SHAPES))
    parser.add_argument("--task", choices=("round", "route"))
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--policy", choices=("script", "random", "idle", *ENDING_REPLAYS), default="script"
    )
    group.add_argument("--model", type=Path)
    group.add_argument("--constant-command", choices=[c.name for c in COMMANDS])
    parser.add_argument("--seed", type=int, default=97)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--video", action="store_true")
    args = parser.parse_args()
    if args.split is None:
        args.split = (
            "regression"
            if args.policy in ENDING_REPLAYS
            or (args.manifest and "validation" not in manifest_splits(args.manifest))
            else "validation"
        )
    if args.split == "practice":
        args.manifest = args.manifest or BOUT_MANIFEST
        if args.task == "route" or args.policy in ENDING_REPLAYS:
            parser.error("Practice evaluates single bouts only")
        args.task = "round"
    args.task = args.task or "route"
    if args.policy == MAX_REPLAY:
        from .prepare_level8 import MANIFEST

        if args.manifest is None:
            args.manifest = MANIFEST
            if not MANIFEST.is_file():
                parser.error("Prepare the Level 8 opening with python -m koflab.prepare_level8")
    args.manifest = args.manifest or (
        DEFAULT_MANIFEST if args.split == "regression" else FORMAL_MANIFEST
    )
    with run_log(args.out, "evaluation", vars(args)) as journal:
        run_evaluation(args, journal)


def run_evaluation(args, journal):
    model = None
    if args.model:
        import torch
        from stable_baselines3 import PPO

        torch.set_num_threads(1)
        model = PPO.load(args.model, device="cpu")
        journal.state["model_sha256"] = sha256(
            args.model if args.model.exists() else Path(str(args.model) + ".zip")
        )
    if args.interface is None:
        from gymnasium.spaces import Dict

        args.interface = (
            "vision" if model is None or isinstance(model.observation_space, Dict) else "state"
        )
    args.vision_profile = resolve_profile(args.interface, args.vision_profile, model)
    pool = openings(args.manifest, args.split)
    atomic_json(
        args.out / "run.json",
        {
            **provenance(args.manifest),
            "config": vars(args),
            "run_id": journal.state["run_id"],
            "model_sha256": journal.state.get("model_sha256"),
        },
    )
    with episode_csv(args.out / "episodes.csv") as append:

        def progress(opening, completed, decisions, frames):
            journal.state.update(
                phase="evaluating",
                opening=opening,
                completed_openings=completed,
                total_openings=len(pool),
                opening_decisions=decisions,
                opening_frames=frames,
            )
            journal.emit("evaluation_progress")

        def record(row):
            append(row)
            journal.state.update(
                completed_openings=journal.state["completed_openings"] + 1,
                opening_decisions=row["decisions"],
                opening_frames=row["frames"],
            )
            journal.state["game_frames"] += row["frames"]
            journal.state["decisions"] += row["decisions"]
            journal.emit(
                "episode_completed",
                opening=row["opening"],
                winner=row["winner"],
                reason=row["reason"],
                terminated=row["terminated"],
                truncated=row["truncated"],
                **(
                    {
                        key: row[key]
                        for key in (
                            "route_from_start",
                            "route_clear",
                            "boss_victory_frame",
                            "ending_frame",
                            "review_frames_dir",
                        )
                    }
                    if args.task == "route"
                    else {}
                ),
            )

        rows = evaluate(
            pool,
            str(args.model)
            if model
            else (f"constant:{args.constant_command}" if args.constant_command else args.policy),
            model,
            args.seed,
            args.out / "videos" if args.video else None,
            stderr_path=args.out / "evaluation.mame.log",
            on_episode=record,
            on_progress=progress,
            task=args.task,
            interface=args.interface,
            vision_profile=args.vision_profile,
        )
    summary = {"split": args.split, **summarize(rows)}
    journal.state["evaluation_summary"] = summary
    atomic_json(args.out / "summary.json", summary)
    journal.emit("evaluation_summary", **summary)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
