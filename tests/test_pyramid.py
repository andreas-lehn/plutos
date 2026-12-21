import numpy as np
import pytest

from plutos.sample import VolumeProfile
from plutos.hephaistos.pyramid import profile_bins


def make_profile(trades: list[tuple[int, int, int]]) -> VolumeProfile:
    """ a volume profile from trades (price, volume, delta) """
    profile = VolumeProfile()
    for price, volume, delta in trades:
        profile.add_trade(price, volume, delta)
    return profile


def test_profile_bins_sum_volume_and_delta_around_the_center():
    """ 5 bins of 3 ticks around 1000: 993-995, 996-998, 999-1001, 1002-1004, 1005-1007 """
    profile = make_profile([(999, 2, 2), (1001, 3, -3),      # middle bin
                            (993, 1, 1),                     # lowest price of the lowest bin
                            (1007, 4, -4),                   # highest price of the highest bin
                            (992, 7, 0), (1008, 5, 5)])      # outside: ignored
    bins = profile_bins(profile, center=1000, n=5, width=3)
    assert bins.shape == (5, 2)
    assert bins[:, 0].tolist() == [1, 0, 5, 0, 4]            # volume
    assert bins[:, 1].tolist() == [1, 0, -1, 0, -4]          # delta


def test_profile_bins_leave_the_profile_unchanged():
    profile = make_profile([(999, 2, 2), (1001, 3, -3)])
    profile_bins(profile, center=1000, n=5, width=3)
    assert (profile.volume, profile.delta, profile.low, profile.high) == (5, -1, 999, 1001)


def test_profile_bins_of_an_empty_profile_are_zero():
    assert not profile_bins(VolumeProfile(), center=1000, n=5, width=3).any()


def test_profile_bins_default_to_45_bins_of_9_ticks():
    """ N038: 45 bins of 9 ticks reach from center - 202 to center + 202 """
    profile = make_profile([(1000 - 202, 1, 0), (1000 + 202, 2, 0), (1000 - 203, 4, 0), (1000 + 203, 8, 0)])
    bins = profile_bins(profile, center=1000)
    assert bins.shape == (45, 2)
    assert (bins[0, 0], bins[-1, 0], bins[:, 0].sum()) == (1, 2, 3)


@pytest.mark.parametrize("n, width", [(4, 3), (5, 2), (0, 3), (5, 0)])
def test_profile_bins_need_an_odd_number_of_bins_and_ticks(n, width):
    """ odd, so that the center bin is centered on the center price """
    with pytest.raises(ValueError):
        profile_bins(VolumeProfile(), center=1000, n=n, width=width)
