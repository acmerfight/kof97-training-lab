"""Train a visual or state-based PPO baseline with local checkpoints and episode metrics."""

import argparse
import math
import shutil
import tomllib
import traceback
from collections import Counter, deque
from dataclasses import asdict
from functools import partial
from pathlib import Path
from time import monotonic

import torch
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.logger import configure
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.utils import FloatSchedule
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv, VecCheckNan

from .env import ACTIONS, KofEnv
from .evaluate import episode_csv, evaluate, summarize
from .policy import RmsBoundedTanh
from .runtime import (
    BOUT_MANIFEST,
    FORMAL_MANIFEST,
    manifest_splits,
    openings,
    provenance,
    session,
    sha256,
)
from .telemetry import atomic_json, host_metrics, run_log, save_checkpoint
from .vision import (
    COMMANDS,
    FRAME_SHAPES,
    LEGACY_PROFILE,
    BoutOutcomeVisionEnv,
    VisionEnv,
    action_spec,
    resolve_profile,
)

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


class TimedMonitor(Monitor):
    """Report each reset once, on the first decision of the episode."""

    def __init__(self, *args, error_path=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.error_path = error_path

    def log_worker_error(self):
        if self.error_path is not None:
            with self.error_path.open("a") as stream:
                traceback.print_exc(file=stream)

    def reset(self, **kwargs):
        started = monotonic()
        try:
            result = super().reset(**kwargs)
        except Exception:
            self.log_worker_error()
            raise
        self.reset_seconds = monotonic() - started
        return result

    def step(self, action):
        try:
            obs, reward, terminated, truncated, info = super().step(action)
        except Exception:
            self.log_worker_error()
            raise
        if self.reset_seconds is not None:
            info["reset_seconds"] = self.reset_seconds
            self.reset_seconds = None
        return obs, reward, terminated, truncated, info


class StopAfterCheckpoint(Exception):
    """A requested stop at a completed PPO update boundary."""


def validation_rank(summary):
    if "clear_rate" not in summary:
        return (summary["win_rate"],)
    if summary["clear_rate"] is None or summary["eligible_attempts"] != summary["attempts"]:
        return None
    return (summary["clear_rate"], summary["mean_defeated"])


class TrainingMonitor(BaseCallback):
    def __init__(
        self, journal, validation, interval, seed, task="round", interface="state", game_frames=None
    ):
        super().__init__()
        self.game_frames = game_frames
        self.practice_frames = 0
        self.practice_decisions = 0
        self.journal = journal
        self.directory = journal.directory
        self.interface = interface
        self.task = task
        self.validation = validation
        self.interval = interval
        self.seed = seed
        self.frames = 0
        self.last_save = 0
        self.best = None
        self.started = monotonic()
        self.actions = Counter()
        self.window = deque(maxlen=100)
        self.route_counts = deque(maxlen=100)
        self.episodes = 0
        self.practice_episodes = 0
        self.last_heartbeat = self.started
        self.update_started = None
        self.rollouts = 0

    def _on_training_start(self):
        self.start_step = self.last_save = self.num_timesteps
        requested = self.locals["total_timesteps"] - self.start_step
        per_update = self.model.n_steps * self.model.n_envs
        updates = (requested + per_update - 1) // per_update
        self.journal.state.update(
            target_decisions=self.start_step + updates * per_update,
            target_game_frames=self.game_frames,
            phase="sampling",
        )

    def _on_step(self):
        self.actions.update(int(a) for a in self.locals["actions"].flat)
        infos = self.locals["infos"]
        self.frames += sum(info["delta_frames"] for info in infos)
        self.practice_frames += sum(i["delta_frames"] for i in infos if i.get("practice"))
        self.practice_decisions += sum(bool(i.get("practice")) for i in infos)
        self.episodes += sum("episode" in info for info in infos)
        self.journal.state.update(
            decisions=self.num_timesteps,
            segment_decisions=self.num_timesteps - self.start_step,
            game_frames=self.frames,
            practice_game_frames=self.practice_frames,
            practice_decisions=self.practice_decisions,
            episodes=self.episodes,
        )
        for info in infos:
            if "reset_seconds" in info:
                self.logger.record_mean("perf/reset_seconds", info["reset_seconds"])
            if "episode" in info:
                if info.get("practice"):
                    self.practice_episodes += 1
                    win = int(info["winner"] == "p1")
                    self.logger.record_mean("practice/win_rate", win)
                    self.logger.record_mean(f"practice/{info['opening']}_win_rate", win)
                    self.journal.emit(
                        "practice_finished",
                        opening=info["opening"],
                        opponent=info["opponent"],
                        winner=info["winner"],
                        reason=info["reason"],
                        frames=info["frames"],
                    )
                    continue
                self.window.append((info["winner"], info["reason"]))
                if self.task == "route":
                    self.route_counts.append(info["defeated"])
                    self.logger.record_mean("route/defeated", info["defeated"])
                    self.journal.emit(
                        "route_finished",
                        **{
                            key: info[key]
                            for key in (
                                "opponent",
                                "frames",
                                "reason",
                                "defeated",
                                "bouts_json",
                                "route_from_start",
                                "route_clear",
                                "ending_frame",
                                "boss_victory_frame",
                                "review_frames_dir",
                            )
                        },
                    )
                else:
                    self.logger.record_mean("arcade/train_win_rate", float(info["winner"] == "p1"))
                self.logger.record_mean(
                    "arcade/truncation_rate",
                    float(info.get("TimeLimit.truncated", info["reason"] == "frame_limit")),
                )
        self.logger.record("arcade/game_frames", self.frames)
        self.logger.record(
            "arcade/game_frames_per_second", self.frames / (monotonic() - self.started)
        )
        if monotonic() - self.last_heartbeat >= 10:
            self.journal.emit("heartbeat")
            self.last_heartbeat = monotonic()
        return True

    def _on_rollout_start(self):
        self.finish_update()

        self.journal.state["phase"] = "sampling"
        self.journal.emit("sampling_started")
        self.rollout_started = monotonic()
        self.first_frame = self.frames
        self.actions.clear()

    def _on_rollout_end(self):
        seconds = monotonic() - self.rollout_started
        metrics = host_metrics(self.directory)
        if self.model.device.type == "mps":
            metrics["system/mps_tensor_mib"] = torch.mps.current_allocated_memory() / 2**20
            metrics["system/mps_driver_mib"] = torch.mps.driver_allocated_memory() / 2**20
        metrics.update(
            {
                "perf/rollout_seconds": seconds,
                "perf/sampling_decisions_per_second": self.actions.total() / seconds,
                "perf/sampling_frames_per_second": (self.frames - self.first_frame) / seconds,
                "arcade/completed_episodes": self.episodes,
                "practice/completed_episodes": self.practice_episodes,
                "practice/decisions": self.practice_decisions,
                "practice/game_frames": self.practice_frames,
            }
        )
        names = (c.name for c in COMMANDS) if self.interface == "vision" else ACTIONS
        for i, name in enumerate(names):
            metrics["actions/" + name] = self.actions[i] / self.actions.total()
        if self.window:
            metrics["arcade/last100_episodes"] = len(self.window)
            if self.task == "route":
                metrics["route/last100_mean_defeated"] = sum(self.route_counts) / len(
                    self.route_counts
                )
                metrics["route/last100_max_defeated"] = max(self.route_counts)
            else:
                for label in ("p1", "p2", "draw"):
                    metrics["arcade/last100_" + label + "_rate"] = sum(
                        w == label for w, _ in self.window
                    ) / len(self.window)
            for label in ("frame_limit", "time_over", "double_ko"):
                metrics["arcade/last100_" + label + "_rate"] = sum(
                    r == label for _, r in self.window
                ) / len(self.window)
        for key, value in metrics.items():
            self.logger.record(key, value)
        self.journal.state.update(
            available_memory_gib=metrics["system/available_memory_gib"],
            disk_free_gib=metrics["system/disk_free_gib"],
            phase="updating",
            sampling_decisions_per_second=metrics["perf/sampling_decisions_per_second"],
            sampling_frames_per_second=metrics["perf/sampling_frames_per_second"],
        )
        self.journal.emit("rollout", metrics=metrics)
        self.last_heartbeat = monotonic()
        self.rollouts += 1
        self.update_started = monotonic()

    def finish_update(self, final=False):
        if self.update_started is None:
            return
        update_seconds = monotonic() - self.update_started
        self.journal.state["update_seconds"] = update_seconds
        self.logger.record("perf/policy_update_seconds", update_seconds)
        for key in ("train/loss", "train/value_loss", "train/approx_kl"):
            value = self.logger.name_to_value.get(key)
            if value is not None and not math.isfinite(float(value)):
                raise FloatingPointError(
                    f"{key} is non-finite at decision {self.num_timesteps}: {value}"
                )

        stop_file = self.directory / "STOP"
        requested = stop_file.exists()
        budget_reached = self.game_frames is not None and self.frames >= self.game_frames
        if (
            requested
            or final
            or budget_reached
            or self.num_timesteps - self.last_save >= self.interval
        ):
            try:
                self.checkpoint(validate=not requested)
            except StopAfterCheckpoint:
                requested = True
        # A stop can also arrive during validation, after this checkpoint was saved.
        requested = requested or (self.last_save == self.num_timesteps and stop_file.exists())
        # SB3 normally dumps before the PPO update. Align all metrics with the
        # actual trained checkpoint and write one CSV row per completed rollout.
        self.model.dump_logs(iteration=self.rollouts)
        self.update_started = None
        if requested or budget_reached:
            self.journal.state["stop_reason"] = (
                "requested_after_update" if requested else "game_frame_budget"
            )
            raise StopAfterCheckpoint

    def _on_training_end(self):
        self.finish_update(final=True)

    def checkpoint(self, *, validate=True):
        step = self.num_timesteps
        self.journal.state["phase"] = "checkpoint"
        self.journal.emit("checkpoint_started")
        path = save_checkpoint(self.model, self.directory, f"ppo-{step}.zip")
        digest = sha256(path)
        self.journal.state.update(checkpoint=path.name, checkpoint_sha256=digest)
        self.journal.emit("checkpoint_saved")
        self.last_save = step
        if validate and self.validation:
            started = monotonic()
            self.journal.state.update(phase="validating", validation_openings=len(self.validation))
            self.journal.emit("validation_started")
            with episode_csv(self.directory / f"validation-{step}.csv") as append:
                rows = evaluate(
                    self.validation,
                    "ppo",
                    self.model,
                    self.seed,
                    stderr_path=self.directory / "validation.mame.log",
                    task=self.task,
                    interface=self.interface,
                    on_episode=append,
                    on_progress=self.validation_progress,
                )
            summary = summarize(rows)
            self.logger.record("perf/validation_seconds", monotonic() - started)
            self.journal.state["last_validation"] = {
                key: summary[key]
                for key in (
                    "attempts",
                    "eligible_attempts",
                    "clear_rate",
                    "mean_defeated",
                    "win_rate",
                    "mean_dominant_action_fraction",
                    "unresolved_attempts",
                )
                if key in summary
            }
            self.journal.state["validation_completed_openings"] = len(rows)
            self.journal.emit("validation_completed", summary=summary)
            if self.task == "route":
                metric = "mean_defeated"
                if summary["clear_rate"] is not None:
                    self.logger.record("eval/clear_rate", summary["clear_rate"])
                self.logger.record(
                    "eval/mean_dominant_action_fraction", summary["mean_dominant_action_fraction"]
                )
            else:
                metric = "win_rate"
                for opponent, result in summary["by_opponent"].items():
                    self.logger.record(f"eval/opponent_{opponent}_win_rate", result["win_rate"])
            score = summary[metric]
            self.logger.record(f"eval/{metric}", score)
            rank = validation_rank(summary)
            if rank is not None and (self.best is None or rank > self.best):
                # Publish the exact bytes of the already validated checkpoint.
                tmp = self.directory / ".best.tmp"
                shutil.copyfile(path, tmp)
                tmp.replace(self.directory / "best.zip")
                self.journal.state["best_checkpoint"] = path.name
                self.journal.state["best_validation"] = self.journal.state["last_validation"].copy()
                self.journal.emit("best_selected", rank=rank, **{metric: score})
                self.best = rank

    def validation_progress(self, opening, completed, decisions, frames):
        if (self.directory / "STOP").exists():
            raise StopAfterCheckpoint
        self.journal.state.update(
            validation_opening=opening,
            validation_completed_openings=completed,
            validation_decisions=decisions,
            validation_game_frames=frames,
        )
        self.journal.emit("validation_progress")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Exercise PPO on one training opening (legacy manifests use their regression split)",
    )
    parser.add_argument(
        "--steps", type=int, default=32768, help="Target policy decisions across workers"
    )
    parser.add_argument("--interface", choices=("vision", "state"), default="vision")
    parser.add_argument(
        "--bout-outcome-reward",
        action="store_true",
        help="Use scaled damage and a bout win/loss bonus in visual training",
    )
    parser.add_argument(
        "--prefetch-openings",
        action="store_true",
        help="Stage the next fresh emulator during training",
    )
    parser.add_argument("--vision-profile", choices=tuple(FRAME_SHAPES))
    parser.add_argument("--task", choices=("round", "route"), default="route")
    parser.add_argument(
        "--resume", type=Path, help="Continue an audited checkpoint in a new run directory"
    )
    parser.add_argument(
        "--workers", type=int, help="Total emulator workers; default 2 for mixed training"
    )
    parser.add_argument(
        "--practice-workers", type=int, help="Single-bout workers; 0 runs the route-only baseline"
    )
    parser.add_argument(
        "--game-frames",
        type=int,
        help="Stop after the PPO update reaching this segment frame budget",
    )
    parser.add_argument(
        "--torch-threads",
        type=int,
        default=1,
        help="CPU threads for policy inference and PPO updates",
    )
    parser.add_argument(
        "--rollout",
        type=int,
        help="Decisions per worker per rollout (default 256, or inherited on resume)",
    )
    parser.add_argument(
        "--learning-rate",
        type=float,
        help="Constant PPO learning rate; resume inherits it by default",
    )
    parser.add_argument("--checkpoint-every", type=int, default=8192)
    parser.add_argument("--seed", type=int, default=97)
    parser.add_argument(
        "--device",
        choices=("cpu", "mps"),
        default="cpu",
        help="Device for PPO inference and updates",
    )
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.manifest = args.manifest or FORMAL_MANIFEST
    if not args.manifest.is_file():
        parser.error(
            f"Missing {args.manifest}. Prepare the formal splits with python -m koflab.prepare_openings"
        )
    if args.device == "mps" and not torch.backends.mps.is_available():
        parser.error("--device mps requires an available Apple Metal backend")
    model = PPO.load(args.resume, device=args.device) if args.resume else None
    previous = getattr(model, "koflab_contract", {})
    args.bout_outcome_reward = args.bout_outcome_reward or previous.get(
        "bout_outcome_reward", False
    )
    if args.bout_outcome_reward and args.interface != "vision":
        parser.error("--bout-outcome-reward requires the vision interface")
    mixed = (
        args.manifest.resolve() == FORMAL_MANIFEST
        and args.task == "route"
        and args.interface == "vision"
    )
    if args.workers is None:
        args.workers = previous.get("workers", 2 if mixed and not args.smoke else 1)
    if args.practice_workers is None:
        default_practice = args.workers // 2 if mixed and not args.smoke and not args.resume else 0
        args.practice_workers = previous.get("practice_workers", default_practice)
    if not 0 <= args.practice_workers < args.workers or (args.practice_workers and not mixed):
        parser.error("Use Level 8 visual route training, with at least one route worker")
    if args.practice_workers and not BOUT_MANIFEST.is_file():
        parser.error("Prepare single-bout starts with python -m koflab.prepare_bouts")
    if args.game_frames is not None and args.game_frames < 1:
        parser.error("--game-frames must be positive")
    if min(args.steps, args.workers, args.torch_threads, args.checkpoint_every) < 1 or (
        args.rollout is not None and args.rollout < 2
    ):
        parser.error("Positive steps/workers/threads/interval and rollout >= 2 required")
    if args.learning_rate is not None and not (
        math.isfinite(args.learning_rate) and args.learning_rate > 0
    ):
        parser.error("Learning rate must be finite and positive")
    batch = min(64, args.workers * (args.rollout or 256))
    if not args.resume and args.workers * (args.rollout or 256) % batch:
        parser.error("Choose a rollout whose total samples are divisible by the minibatch size")
    with run_log(args.out, "training", vars(args)) as journal:
        train_ppo(args, batch, journal, model)


def train_ppo(args, batch, journal, model):
    split = (
        "regression" if args.smoke and "train" not in manifest_splits(args.manifest) else "train"
    )
    train = openings(args.manifest, split)
    if args.smoke and split == "train":
        train = train[:1]
    validation = [] if args.smoke else openings(args.manifest, "validation")

    torch.set_num_threads(args.torch_threads)
    args.vision_profile = resolve_profile(args.interface, args.vision_profile, model)
    meta = {
        **provenance(args.manifest),
        "config": vars(args),
        "actions": action_spec(args.interface),
        "training": [asdict(o) for o in train],
        "validation": [asdict(o) for o in validation],
    }
    practice = openings(BOUT_MANIFEST, "practice") if args.practice_workers else []
    if practice:
        with args.manifest.open("rb") as stream:
            formal = tomllib.load(stream)["opening"]
        if {o.source for o in practice} & {o["source"] for o in formal} or {
            o.sha256 for o in practice
        } & {o["sha256"] for o in formal}:
            raise ValueError("Practice source or save overlaps the formal split")
        meta["practice"] = [asdict(o) for o in practice]
        meta["practice_manifest_sha256"] = sha256(BOUT_MANIFEST)
    meta["run_id"] = journal.state["run_id"]
    atomic_json(args.out / "run.json", meta)

    visual = args.interface == "vision"
    visual_env = BoutOutcomeVisionEnv if args.bout_outcome_reward else VisionEnv
    env_class = partial(visual_env, profile=args.vision_profile) if visual else KofEnv

    def worker(i):
        def create():
            is_practice = i < args.practice_workers
            # Deal stages across practice workers; each shuffles its share without replacement.
            pool = (
                (practice[i :: args.practice_workers] or [practice[i % len(practice)]])
                if is_practice
                else train
            )
            task = "round" if is_practice else args.task
            return TimedMonitor(
                env_class(
                    pool,
                    prefetch_openings=args.prefetch_openings,
                    task=task,
                    review_dir=args.out / "reviews" / f"worker-{i}",
                    factory=partial(session, stderr_path=args.out / f"worker-{i}.mame.log"),
                ),
                str(args.out / f"worker-{i}"),
                info_keywords=EPISODE_FIELDS
                + ("practice",)
                + (
                    (
                        "difficulty",
                        "opponent_name",
                        "defeated",
                        "bouts_json",
                        "review_frames_dir",
                        "route_from_start",
                        "route_clear",
                        "ending_frame",
                        "boss_victory_frame",
                    )
                    if task == "route"
                    else ("difficulty",)
                    if is_practice
                    else ()
                )
                + (("meter_blocks", "commands_executed") if visual else ()),
                error_path=args.out / f"worker-{i}.error.log",
            )

        return create

    factories = [worker(i) for i in range(args.workers)]
    env = (
        DummyVecEnv(factories)
        if args.workers == 1
        else SubprocVecEnv(factories, start_method="spawn")
    )
    env = VecCheckNan(env, raise_exception=True)
    try:
        contract = {
            "task": args.task,
            "interface": args.interface,
            "actions": meta["actions"],
            "manifest": meta["manifest_sha256"],
            "training_states": [o.sha256 for o in train],
            "workers": args.workers,
            "seed": args.seed,
        }
        if practice:
            contract.update(
                practice_workers=args.practice_workers,
                practice_manifest=meta["practice_manifest_sha256"],
            )
        if args.bout_outcome_reward:
            contract["bout_outcome_reward"] = True
        if visual:
            contract["vision_profile"] = args.vision_profile
        if args.resume:
            previous = dict(getattr(model, "koflab_contract", {}))
            if visual:
                previous.setdefault("vision_profile", LEGACY_PROFILE)
            if previous != contract:
                raise ValueError(
                    "Resume requires the original checkpoint training contract (task, actions, split, workers, reward and seed)"
                )
            model.set_env(env, force_reset=True)
            if args.learning_rate is not None:
                model.learning_rate = args.learning_rate
                model.lr_schedule = FloatSchedule(args.learning_rate)
            if args.rollout is not None and model.n_steps != args.rollout:
                raise ValueError("Resume requires the original rollout size")
            # Start fresh MAME episodes at a reproducible segment-specific RNG seed.
            restart_seed = (args.seed + model.num_timesteps) % (2**32)
            model.set_random_seed(restart_seed)
            meta["resume"] = {
                "sha256": sha256(args.resume),
                "parent_decisions": model.num_timesteps,
                "restart_seed": restart_seed,
                "optimizer_updates": model._n_updates,
            }
            journal.state["parent_decisions"] = model.num_timesteps
            journal.emit("checkpoint_restored", **meta["resume"])
        else:
            model = PPO(
                "MultiInputPolicy" if visual else "MlpPolicy",
                env,
                device=args.device,
                seed=args.seed,
                n_steps=args.rollout or 256,
                batch_size=batch,
                learning_rate=args.learning_rate or 3e-4,
                ent_coef=0.01 if visual else 0.0,
                policy_kwargs={
                    "features_extractor_kwargs": {"cnn_output_dim": 1024},
                    "activation_fn": RmsBoundedTanh,
                }
                if visual
                else None,
                verbose=0,
            )
        model.koflab_contract = contract
        meta["ppo"] = {
            name: getattr(model, name)
            for name in (
                "n_steps",
                "batch_size",
                "n_epochs",
                "gamma",
                "gae_lambda",
                "learning_rate",
                "ent_coef",
                "vf_coef",
                "max_grad_norm",
                "normalize_advantage",
                "target_kl",
            )
        }
        meta["ppo"]["clip_range"] = float(model.clip_range(1.0))
        meta["ppo"]["policy"] = type(model.policy).__name__
        meta["ppo"]["device"] = str(model.device)
        meta["ppo"]["net_arch"] = model.policy.net_arch
        if visual:
            image_encoder = model.policy.features_extractor.extractors["frames"]
            meta["ppo"]["image_features_dim"] = image_encoder.features_dim
            meta["ppo"]["head_activation"] = model.policy.activation_fn.__name__
        atomic_json(args.out / "run.json", meta)
        model.set_logger(configure(str(args.out), ["csv", "tensorboard"]))
        try:
            model.learn(
                total_timesteps=args.steps,
                reset_num_timesteps=not args.resume,
                log_interval=None,
                callback=TrainingMonitor(
                    journal,
                    validation,
                    args.checkpoint_every,
                    args.seed,
                    args.task,
                    args.interface,
                    args.game_frames,
                ),
            )
        except StopAfterCheckpoint:
            journal.emit(
                "training_budget_reached"
                if journal.state.get("stop_reason") == "game_frame_budget"
                else "stop_acknowledged"
            )
        finally:
            model.logger.close()
    finally:
        env.close()


if __name__ == "__main__":
    main()
