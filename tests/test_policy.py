import torch

from koflab.policy import RmsBoundedTanh


def test_visual_head_keeps_small_inputs_and_distinguishes_saturated_patterns():
    small = torch.linspace(-0.5, 0.5, 64)
    large = torch.full((64,), 40.0)
    different = large.clone()
    different[0] = 80
    inputs = torch.stack([small, large, different]).requires_grad_()
    assert torch.equal(torch.tanh(large), torch.tanh(different))

    outputs = RmsBoundedTanh()(inputs)
    torch.testing.assert_close(outputs[0], torch.tanh(small), rtol=0, atol=0)
    assert torch.all(outputs.abs() < 1)
    assert not torch.equal(outputs[1], outputs[2])
    outputs[2, 0].backward()
    assert torch.isfinite(inputs.grad).all()
    assert inputs.grad[2, 0] > 0
