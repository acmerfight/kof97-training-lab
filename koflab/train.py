"""Train a state-based PPO baseline with local checkpoints and episode metrics."""

import argparse
import json
import platform
import subprocess
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from time import monotonic

import torch
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.logger import configure
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv

from .env import ACTIONS, KofEnv
from .evaluate import evaluate, save_rows
from .runtime import DEFAULT_MANIFEST, REVISION, ROOT, emulator, openings, rom_dir, sha256

EPISODE_FIELDS = (
    "opening",
    "opponent",
    "frames",
    "decisions",
    "winner",
    "reason",
    "p1_hp",
    "p2_hp",
)


class TrainingMonitor(BaseCallback):
    def __init__(self, directory, validation, interval, seed):
        super().__init__()
        self.directory = directory
        self.validation = validation
        self.interval = interval
        self.seed = seed
        self.frames = 0
        self.last_save = 0
        self.best = -1
        self.started = monotonic()

    def _on_step(self):
        for info in self.locals["infos"]:
            self.frames += info["delta_frames"]
            if "episode" in info:
                self.logger.record_mean("arcade/train_win_rate", float(info["winner"] == "p1"))
                self.logger.record_mean(
                    "arcade/truncation_rate", float(info["reason"] == "frame_limit")
                )
        self.logger.record("arcade/game_frames", self.frames)
        self.logger.record(
            "arcade/game_frames_per_second", self.frames / (monotonic() - self.started)
        )
        return True

    def _on_rollout_start(self):
        if self.num_timesteps - self.last_save >= self.interval:
            self.checkpoint()

    def _on_training_end(self):
        self.checkpoint()
        self.logger.dump(self.num_timesteps)

    def checkpoint(self):
        step = self.num_timesteps
        self.model.save(self.directory / f"ppo-{step}.zip")
        self.last_save = step
        if self.validation:
            rows = evaluate(self.validation, "ppo", self.model, self.seed)
            save_rows(rows, self.directory / f"validation-{step}.csv")
            rate = sum(row["winner"] == "p1" for row in rows) / len(rows)
            self.logger.record("eval/win_rate", rate)
            if rate > self.best:
                self.model.save(self.directory / "best.zip")
                self.best = rate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument(
        "--smoke", action="store_true", help="Exercise PPO on the regression opening"
    )
    parser.add_argument(
        "--steps", type=int, default=32768, help="Target policy decisions across workers"
    )
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--rollout", type=int, default=256, help="Decisions per worker per rollout")
    parser.add_argument("--checkpoint-every", type=int, default=8192)
    parser.add_argument("--seed", type=int, default=97)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if min(args.steps, args.workers, args.checkpoint_every) < 1 or args.rollout < 2:
        parser.error("Positive steps/workers/interval and rollout >= 2 required")
    batch = min(64, args.workers * args.rollout)
    if args.workers * args.rollout % batch:
        parser.error("Choose a rollout whose total samples are divisible by the minibatch size")
    train = openings(args.manifest, "regression" if args.smoke else "train")
    validation = [] if args.smoke else openings(args.manifest, "validation")
    args.out.mkdir(parents=True, exist_ok=False)

    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()

    meta = {
        "config": vars(args),
        "actions": ACTIONS,
        "training": [asdict(o) for o in train],
        "validation": [asdict(o) for o in validation],
        "bridge_revision": REVISION,
        "lock_sha256": sha256(ROOT / "uv.lock"),
        "git": git("rev-parse", "HEAD"),
        "dirty": bool(git("status", "--porcelain")),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "versions": {
            p: version(p)
            for p in ("torch", "stable-baselines3", "gymnasium", "numpy", "tensorboard")
        },
        "mame": subprocess.check_output([emulator(), "-version"], text=True).strip(),
        "rom_sha256": {name: sha256(rom_dir() / name) for name in ("kof97.zip", "neogeo.zip")},
    }
    (args.out / "run.json").write_text(json.dumps(meta, default=str, indent=2))
    torch.set_num_threads(1)

    def worker(i):
        def create():
            return Monitor(
                KofEnv(train), str(args.out / f"worker-{i}"), info_keywords=EPISODE_FIELDS
            )

        return create

    factories = [worker(i) for i in range(args.workers)]
    env = (
        DummyVecEnv(factories)
        if args.workers == 1
        else SubprocVecEnv(factories, start_method="spawn")
    )
    try:
        model = PPO(
            "MlpPolicy",
            env,
            device="cpu",
            seed=args.seed,
            n_steps=args.rollout,
            batch_size=batch,
            learning_rate=3e-4,
            verbose=0,
        )
        model.set_logger(configure(str(args.out), ["csv", "tensorboard"]))
        try:
            model.learn(
                total_timesteps=args.steps,
                callback=TrainingMonitor(args.out, validation, args.checkpoint_every, args.seed),
            )
        finally:
            model.logger.close()
    finally:
        env.close()


if __name__ == "__main__":
    main()
