"""Activations for the visual PPO actor and value heads."""

import torch
from torch import nn


class RmsBoundedTanh(nn.Module):
    """Limit each observation's hidden RMS to one before applying tanh."""

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        # A 64-unit layer now has |x_i| <= sqrt(64), below FP32 tanh's plateau.
        scale = inputs.square().mean(dim=-1, keepdim=True).clamp_min(1.0).sqrt()
        return torch.tanh(inputs / scale)
