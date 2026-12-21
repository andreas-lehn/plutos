import pytest
import torch

from plutos.hephaistos.tcn import SequenceBranch, ProfileBranch, PyramidTCN


def batch(b: int = 4, seed: int = 0):
    """ random inputs in the shapes of the data set: short (b, 9, 12), long (b, 9, 6), profile (b, 45, 2), spans (b, 2) """
    g = torch.Generator().manual_seed(seed)
    return (torch.randn(b, 9, 12, generator=g), torch.randn(b, 9, 6, generator=g),
            torch.randn(b, 45, 2, generator=g), torch.randn(b, 2, generator=g))


def test_pyramid_tcn_gives_one_logit_per_class():
    model = PyramidTCN()
    assert model(*batch()).shape == (4, 4)


def test_pyramid_tcn_is_small():
    """ about 45,000 parameters: few against 415,000 noisy examples """
    n = sum(p.numel() for p in PyramidTCN().parameters())
    assert 30_000 < n < 60_000


@pytest.mark.parametrize("k", range(9))
def test_sequence_branch_is_causal(k):
    """ a change at time step k must not change the outputs before k, but the output at k """
    torch.manual_seed(0)
    branch = SequenceBranch(12).eval()
    x = torch.randn(1, 9, 12)
    y = x.clone()
    y[0, k] += 1.0
    before, after = branch.sequence(x), branch.sequence(y)
    assert torch.equal(before[..., :k], after[..., :k])
    assert not torch.allclose(before[..., k], after[..., k])


def test_sequence_branch_sees_the_whole_window():
    """ the last time step, the output of the branch, depends on the first one: the receptive field covers 9 steps """
    torch.manual_seed(0)
    branch = SequenceBranch(12).eval()
    x = torch.randn(1, 9, 12)
    y = x.clone()
    y[0, 0] += 1.0
    assert not torch.allclose(branch(x), branch(y))


def test_profile_branch_depends_on_both_ends_of_the_profile():
    torch.manual_seed(0)
    branch = ProfileBranch(2, 45).eval()
    x = torch.randn(1, 45, 2)
    for i in (0, 44):
        y = x.clone()
        y[0, i] += 1.0
        assert not torch.allclose(branch(x), branch(y))


def test_pyramid_tcn_uses_every_input():
    torch.manual_seed(0)
    model = PyramidTCN().eval()
    inputs = batch(1)
    reference = model(*inputs)
    for i in range(4):
        changed = [t.clone() for t in inputs]
        changed[i] += 1.0
        assert not torch.allclose(model(*changed), reference), f"input {i} has no effect"
