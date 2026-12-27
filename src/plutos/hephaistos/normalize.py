#
# hephaistos/normalize.py
#
# Normalization of the inputs of the pattern recognition (N038) before they enter the network.
#
# Two steps per column:
#   1. compress: prices stay as they are (already 0..1 in the window), counts and spans get log1p,
#      delta gets the signed log1p (it can be negative). Shares stay as they are (already -1..1).
#   2. z-score: mean 0 and standard deviation 1, with mean and deviation from the training days only,
#      so that nothing of the test days leaks into the training. Prices are not z-scored.
#
# The data set of the footprint without scale (N043) has its own inputs: FootprintNormalizer.
# So has the data set of the candles without scale (analysis/atr_free_dataset.py): AtrFreeNormalizer.
#

import numpy as np

from .pyramid import SEQUENCE_COLUMNS, ORDER_COLUMNS, SCALED_SEQUENCE_COLUMNS

PRICE, LOG, SIGNED, SHARE = 'price', 'log', 'signed', 'share'

KIND = {'open': PRICE, 'high': PRICE, 'low': PRICE, 'close': PRICE, 'volume': LOG, 'delta': SIGNED,
        **{column: LOG for column in ORDER_COLUMNS}}

KINDS = {
    'short':   [KIND[c] for c in SEQUENCE_COLUMNS + ORDER_COLUMNS],
    'long':    [KIND[c] for c in SEQUENCE_COLUMNS],
    'profile': [LOG, SIGNED],          # volume and delta of each price bin of the hour
    'spans':   [LOG, LOG],             # span of the short and of the long level in ticks
    'short_profile': [LOG, SIGNED],    # optional: volume and delta of each price bin of the short level
    'long_profile':  [LOG, SIGNED],    # optional: volume and delta of each price bin of the superior level
}

LEVEL_PROFILES = ['short_profile', 'long_profile']     # optional inputs, in the order of PyramidTCN.forward()


def compress(x: np.ndarray, kinds: list[str]) -> np.ndarray:
    """ step 1: the transform of each column (last axis) according to its kind """
    if x.shape[-1] != len(kinds):
        raise ValueError(f"compress(): {x.shape[-1]} columns, but {len(kinds)} kinds")
    y = np.array(x, dtype=float)
    for i, kind in enumerate(kinds):
        if kind == LOG:
            y[..., i] = np.log1p(y[..., i])
        elif kind == SIGNED:
            y[..., i] = np.sign(y[..., i]) * np.log1p(np.abs(y[..., i]))
    return y


def inputs(day: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """ the inputs of the network from a day of the data set, in the order of PyramidTCN.forward()

    The two spans become one array (examples, 2). The level profiles follow, if the day has them.
    """
    x = {'short': day['short'], 'long': day['long'], 'profile': day['profile'],
         'spans': np.stack([day['short_span'], day['long_span']], axis=1)}
    x.update({key: day[key] for key in LEVEL_PROFILES if key in day})
    return x


class Normalizer:
    """ fit on the training days, then transform any day

    The statistics of a column are taken over all examples and all time steps (or price bins),
    so that the shape along time and along the price stays as it is.
    The inputs of a day and the kinds of their columns are class attributes: a data set with other inputs
    gets a subclass, and normalizers saved before still load (pickle keeps only mean and std).
    """

    kinds = KINDS                       # the kinds of the columns of each input
    inputs = staticmethod(inputs)       # the inputs of the network from a day of the data set: inputs() above

    def __init__(self):
        self.mean: dict[str, np.ndarray] = {}
        self.std: dict[str, np.ndarray] = {}

    def fit(self, days: list[dict[str, np.ndarray]]) -> 'Normalizer':
        """ statistics of the inputs the days have (see inputs()) """
        sums, squares, counts = {}, {}, {}
        for day in days:                                # running sums: the days need not be in memory together
            x_day = self.inputs(day)
            if sums and list(x_day) != list(sums):
                raise ValueError(f"Normalizer.fit(): the days have different inputs: {list(sums)} and {list(x_day)}")
            for key, x in x_day.items():
                y = compress(x, self.kinds[key]).reshape(-1, len(self.kinds[key]))
                sums[key] = sums.get(key, 0.0) + y.sum(axis=0)
                squares[key] = squares.get(key, 0.0) + (y ** 2).sum(axis=0)
                counts[key] = counts.get(key, 0) + len(y)
        if not counts or not all(counts.values()):
            raise ValueError("Normalizer.fit(): no examples")
        for key, count in counts.items():
            kinds = self.kinds[key]
            mean = sums[key] / count
            std = np.sqrt(np.maximum(squares[key] / count - mean ** 2, 0.0))
            prices = np.array([kind == PRICE for kind in kinds])
            mean[prices], std[prices] = 0.0, 1.0        # prices are not z-scored
            std[std == 0] = 1.0                         # a constant column stays constant instead of becoming NaN
            self.mean[key], self.std[key] = mean, std
        return self

    def transform(self, day: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        """ the normalized inputs of a day; the day must have exactly the inputs of the fitted days """
        if not self.mean:
            raise ValueError("Normalizer.transform(): call fit() first")
        x_day = self.inputs(day)
        if list(x_day) != list(self.mean):
            raise ValueError(f"Normalizer.transform(): fitted on {list(self.mean)}, the day has {list(x_day)}")
        return {key: ((compress(x, self.kinds[key]) - self.mean[key]) / self.std[key]).astype(np.float32)
                for key, x in x_day.items()}


FOOTPRINT = ['hour', 'short', 'long']          # the volume profiles without scale, in the order of FootprintNet.forward()
FOOTPRINT_KINDS = {key: [SHARE, SHARE] for key in FOOTPRINT}     # volume and delta as shares of the profile volume


def footprint_inputs(day: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """ the inputs of the FootprintNet from a day of the footprint data set: its three volume profiles """
    return {key: day[key] for key in FOOTPRINT}


class FootprintNormalizer(Normalizer):
    """ the footprint without scale: the shares are not compressed, only z-scored

    Each profile has its own statistics: the delta shares of the hour spread far less than those of the levels.
    """

    kinds = FOOTPRINT_KINDS
    inputs = staticmethod(footprint_inputs)


ATR_FREE = ['short', 'long', 'profile', *LEVEL_PROFILES]     # in the order of PyramidTCN.forward(), it has no scalars
SCALED_KIND = {**{c: PRICE for c in ['open', 'high', 'low', 'close', 'average']}, 'volume': SHARE, 'delta': SHARE}
ATR_FREE_KINDS = {
    'short': [SCALED_KIND[c] for c in SCALED_SEQUENCE_COLUMNS],     # the columns of scaled_sequence()
    'long':  [SCALED_KIND[c] for c in SCALED_SEQUENCE_COLUMNS],
    **{key: [SHARE, SHARE] for key in ['profile', *LEVEL_PROFILES]},  # the three profiles of the footprint
}


def atr_free_inputs(day: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """ the inputs of the PyramidTCN from a day of the data set of the candles without scale:
    the two levels and the three profiles, no spans (the network gets no scalars) """
    return {key: day[key] for key in ATR_FREE}


class AtrFreeNormalizer(Normalizer):
    """ the candles without scale: the prices stay as they are (already 0..1 in the window),
    the shares of volume and delta are not compressed, only z-scored, the profiles as in the FootprintNormalizer

    Each input has its own statistics.
    """

    kinds = ATR_FREE_KINDS
    inputs = staticmethod(atr_free_inputs)
