"""Compare live and opening images at fixed meter on four training openings."""

import argparse
import json
from contextlib import closing
from pathlib import Path

import numpy as np
import torch
from stable_baselines3 import PPO

from koflab.runtime import FORMAL_MANIFEST, openings
from koflab.vision import COMMANDS, VisionEnv


def collect_pairs():
    names = [command.name for command in COMMANDS]
    actions = [
        names.index(name)
        for name in ("right", "left", "right_yamibarai_A", "jump_right", "left_aoihana_A")
    ]
    live, frozen, meters = [], [], []
    for opening in openings(FORMAL_MANIFEST, "train")[:4]:
        with closing(VisionEnv([opening], task="route")) as env:
            obs, _ = env.reset(seed=97)
            first = obs["frames"].copy()
            for i in range(64):
                live.append(obs["frames"].copy())
                frozen.append(first)
                meters.append(obs["meter"].copy())
                obs, _, done, truncated, _ = env.step(actions[i % len(actions)])
                if done or truncated:
                    break
    return np.stack(live), np.stack(frozen), np.stack(meters)


@torch.no_grad()
def probe(model, live, frozen, meters):
    policy = model.policy
    different = (live != frozen).any(axis=(1, 2, 3))
    if not different.any():
        raise ValueError("No distinct image pairs")
    frames = np.concatenate([live[different], frozen[different]])
    meter = np.tile(meters[different], (2, 1))
    obs, _ = policy.obs_to_tensor({"frames": frames, "meter": meter})
    features = policy.extract_features(obs)
    actor = policy.mlp_extractor.policy_net
    hidden = actor[1](actor[0](features))
    probs = policy.get_distribution(obs).distribution.probs

    def changed(values):
        left, right = values.reshape(len(frames), -1).chunk(2)
        return int((left != right).any(dim=1).sum())

    return {
        "steps": model.num_timesteps,
        "input_images": len(live),
        "distinct_pairs": int(different.sum()),
        "image_features_dim": policy.features_extractor.extractors["frames"].features_dim,
        "activation": policy.activation_fn.__name__,
        "changed_features": changed(features),
        "changed_first_actor_layer": changed(hidden),
        "first_actor_layer_exact_saturation_fraction": float((hidden.abs() == 1).float().mean()),
        "changed_probabilities": changed(probs),
        "changed_preferred_actions": changed(probs.argmax(dim=1)),
        "changed_values": changed(policy.predict_values(obs)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    print(json.dumps(probe(PPO.load(args.checkpoint, device="cpu"), *collect_pairs()), indent=2))
