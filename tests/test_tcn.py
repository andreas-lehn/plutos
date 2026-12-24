import pytest
import torch

from plutos.hephaistos.tcn import SequenceBranch, ProfileBranch, PyramidTCN, FootprintNet

WINDOW = 29                 # candles of a level of the pyramid
LEVEL_BINS = (77, 105)      # bins of the volume profiles of the short and the long level
FOOTPRINT_BINS = 31         # bins of each volume profile without scale (hour, short and long level)


def batch(b: int = 4, seed: int = 0):
    """ random inputs in the shapes of the data set: short (b, 29, 12), long (b, 29, 6), profile (b, 45, 2), spans (b, 2) """
    g = torch.Generator().manual_seed(seed)
    return (torch.randn(b, WINDOW, 12, generator=g), torch.randn(b, WINDOW, 6, generator=g),
            torch.randn(b, 45, 2, generator=g), torch.randn(b, 2, generator=g))


def level_profiles(b: int = 4, seed: int = 1):
    """ random volume profiles of the short (b, 77, 2) and the long level (b, 105, 2) """
    g = torch.Generator().manual_seed(seed)
    return tuple(torch.randn(b, n, 2, generator=g) for n in LEVEL_BINS)


def test_pyramid_tcn_gives_one_logit_per_class():
    model = PyramidTCN()
    assert model(*batch()).shape == (4, 4)


def test_pyramid_tcn_is_small():
    """ about 58,000 parameters: few against 440,000 noisy examples """
    n = sum(p.numel() for p in PyramidTCN().parameters())
    assert 30_000 < n < 60_000


@pytest.mark.parametrize("k", range(WINDOW))
def test_sequence_branch_is_causal(k):
    """ a change at time step k must not change the outputs before k, but the output at k """
    torch.manual_seed(0)
    branch = SequenceBranch(12).eval()
    x = torch.randn(1, WINDOW, 12)
    y = x.clone()
    y[0, k] += 1.0
    before, after = branch.sequence(x), branch.sequence(y)
    assert torch.equal(before[..., :k], after[..., :k])
    assert not torch.allclose(before[..., k], after[..., k])


def test_sequence_branch_sees_the_whole_window():
    """ the last time step, the output of the branch, depends on the first one: the receptive field covers 29 steps """
    torch.manual_seed(0)
    branch = SequenceBranch(12).eval()
    x = torch.randn(1, WINDOW, 12)
    y = x.clone()
    y[0, 0] += 1.0
    assert not torch.allclose(branch(x), branch(y))


def test_two_blocks_do_not_see_the_whole_window():
    """ why three blocks: with dilation 1 and 2 the last time step does not see the beginning of 29 candles """
    torch.manual_seed(0)
    branch = SequenceBranch(12, dilations=(1, 2)).eval()
    x = torch.randn(1, WINDOW, 12)
    y = x.clone()
    y[0, 0] += 1.0
    assert torch.equal(branch(x), branch(y))


@pytest.mark.parametrize("bins", (45,) + LEVEL_BINS + (FOOTPRINT_BINS,))
def test_profile_branch_depends_on_both_ends_of_the_profile(bins):
    """ also if the pooling by 3 does not divide the bins (77, 31): the convolutions reach the last bins """
    torch.manual_seed(0)
    branch = ProfileBranch(2, bins).eval()
    x = torch.randn(1, bins, 2)
    for i in (0, bins - 1):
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


def test_pyramid_tcn_takes_further_scalar_inputs():
    """ e.g. the side of an entry next to the two spans """
    short, long, profile, spans = batch()
    scalars = torch.cat([spans, torch.ones(4, 1)], dim=1)
    assert PyramidTCN(scalars=3)(short, long, profile, scalars).shape == (4, 4)


def test_pyramid_tcn_uses_its_further_scalar_input():
    torch.manual_seed(0)
    model = PyramidTCN(scalars=3).eval()
    short, long, profile, spans = batch(1)
    def with_side(side: float):
        return torch.cat([spans, torch.full((1, 1), side)], dim=1)
    assert not torch.allclose(model(short, long, profile, with_side(1.0)), model(short, long, profile, with_side(-1.0)))


def test_pyramid_tcn_with_level_profiles_gives_one_logit_per_class():
    model = PyramidTCN(level_bins=LEVEL_BINS)
    assert model(*batch(), *level_profiles()).shape == (4, 4)


def test_pyramid_tcn_with_level_profiles_is_still_small():
    """ about 129,000 parameters: a profile branch per level (28,400 and 38,640) and a wider head """
    n = sum(p.numel() for p in PyramidTCN(level_bins=LEVEL_BINS).parameters())
    assert 100_000 < n < 150_000


def test_pyramid_tcn_needs_its_level_profiles():
    with pytest.raises(ValueError):
        PyramidTCN(level_bins=LEVEL_BINS)(*batch())
    with pytest.raises(ValueError):
        PyramidTCN()(*batch(), *level_profiles())


def test_pyramid_tcn_uses_every_input_including_the_level_profiles():
    torch.manual_seed(0)
    model = PyramidTCN(level_bins=LEVEL_BINS).eval()
    inputs = batch(1) + level_profiles(1)
    reference = model(*inputs)
    for i in range(6):
        changed = [t.clone() for t in inputs]
        changed[i] += 1.0
        assert not torch.allclose(model(*changed), reference), f"input {i} has no effect"


def footprints(b: int = 4, seed: int = 2):
    """ random volume profiles without scale of the hour, the short and the long level, (b, 31, 2) each """
    g = torch.Generator().manual_seed(seed)
    return tuple(torch.randn(b, FOOTPRINT_BINS, 2, generator=g) for _ in range(3))


def test_footprint_net_gives_one_logit_per_class():
    """ side, up and down """
    assert FootprintNet()(*footprints()).shape == (4, 3)


def test_footprint_net_is_small():
    """ 45,523 parameters: three profile branches of 13,040 and a head of 6,403 """
    n = sum(p.numel() for p in FootprintNet().parameters())
    assert 40_000 < n < 50_000


def test_footprint_net_uses_every_profile():
    torch.manual_seed(0)
    model = FootprintNet().eval()
    inputs = footprints(1)
    reference = model(*inputs)
    for i in range(3):
        changed = [t.clone() for t in inputs]
        changed[i] += 1.0
        assert not torch.allclose(model(*changed), reference), f"profile {i} has no effect"


def test_footprint_net_needs_its_profiles():
    with pytest.raises(ValueError):
        FootprintNet()(*footprints()[:2])
    with pytest.raises(ValueError):
        FootprintNet(profiles=2)(*footprints())
