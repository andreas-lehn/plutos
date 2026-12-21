#
# hephaistos/pyramid.py
#
# The input of the pattern recognition (N038): a pyramid of rolling candles and the volume profile of the last hour.
# Only measured values, no hand-crafted features.
#

import numpy as np

from ..sample import VolumeProfile

PROFILE_BINS  = 45  # number of price bins of the volume profile, odd: the middle bin holds the close
PROFILE_WIDTH = 9   # ticks per price bin, odd: the middle bin is centered on the close


def profile_bins(profile: VolumeProfile, center: int, n: int = PROFILE_BINS, width: int = PROFILE_WIDTH) -> np.ndarray:
    """ volume and delta of the profile in n bins of width ticks, the middle bin centered on the center price

    Returns an array of shape (n, 2): column 0 volume, column 1 delta, row 0 the lowest prices.
    Bin i holds the prices center + (i - n // 2) * width - width // 2 .. center + (i - n // 2) * width + width // 2.
    Prices outside of all bins are ignored. The profile stays unchanged.
    """
    if n <= 0 or n % 2 == 0 or width <= 0 or width % 2 == 0:
        raise ValueError(f"profile_bins(): 'n' ({n}) and 'width' ({width}) must be odd and greater than zero")
    bins = np.zeros((n, 2), dtype=np.int64)
    if profile.volume == 0:
        return bins
    first = center - (n // 2) * width - width // 2     # lowest price of the lowest bin
    for price in range(max(profile.low, first), min(profile.high, first + n * width - 1) + 1):
        i = (price - first) // width
        bins[i, 0] += profile[price]
        bins[i, 1] += profile.delta_at(price)
    return bins
