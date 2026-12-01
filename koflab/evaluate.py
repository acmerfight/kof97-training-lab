"""Evaluate each selected opening exactly once per policy seed."""

import argparse
import csv
import json
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from .env import SCRIPT, KofEnv
from .runtime import DEFAULT_MANIFEST, openings


def evaluate(pool, policy="script", model=None, seed=97, video_dir=None):
    rows = []
    for opening in pool:
        env = KofEnv([opening], render_mode="rgb_array")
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
            while True:
                if model is not None:
                    action, _ = model.predict(obs, deterministic=True)
                    action = int(action)
                elif policy == "script":
                    action = SCRIPT[step % len(SCRIPT)]
                else:
                    action = env.action_space.sample()
                obs, reward, terminated, truncated, info = env.step(action)
                if video is not None:
                    video.send(env.render())
                total += reward
                step += 1
                if terminated or truncated:
                    break
            rows.append(
                dict(
                    **info,
                    episode_return=total,
                    split=opening.split,
                    source=opening.source,
                    seed=seed,
                    state_sha256=opening.sha256,
                    policy=policy,
                )
            )
    return rows


def save_rows(rows, path):
    with path.open("x", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument(
        "--split", choices=("regression", "validation", "test", "train"), default="regression"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--policy", choices=("script", "random"), default="script")
    group.add_argument("--model", type=Path)
    parser.add_argument("--seed", type=int, default=97)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--video", action="store_true")
    args = parser.parse_args()
    model = None
    if args.model:
        from stable_baselines3 import PPO

        model = PPO.load(args.model, device="cpu")
    pool = openings(args.manifest, args.split)
    args.out.mkdir(parents=True, exist_ok=False)
    rows = evaluate(
        pool,
        str(args.model) if model else args.policy,
        model,
        args.seed,
        args.out / "videos" if args.video else None,
    )
    save_rows(rows, args.out / "episodes.csv")
    counts = Counter(row["winner"] or row["reason"] for row in rows)
    summary = {
        "split": args.split,
        "openings": len(rows),
        "outcomes": counts,
        "win_rate": counts["p1"] / len(rows),
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
