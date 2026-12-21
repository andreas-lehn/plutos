#
# hephaistos/pyramid.py
#
# The input of the pattern recognition (N038): a pyramid of rolling candles and the volume profile of the last hour.
# Only measured values, no hand-crafted features.
#

from dataclasses import dataclass

import numpy as np

from ..sample import VolumeProfile, OrderFlow
from ..chart import Chart, RollingChart

SHORT = (1, 9)      # rolling candles of 1 candle (36 s), 9 of them: the short term level with the order flow
LONG  = (5, 9)      # rolling candles of 5 candles (3 min), 9 of them: the superior level
HOUR  = (1, 100)    # the last hour (100 candles of 36 s) for the volume profile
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


SEQUENCE_COLUMNS = ['open', 'high', 'low', 'close', 'volume', 'delta']
ORDER_COLUMNS    = ['orders_buy', 'orders_sell', 'max_order_buy', 'max_order_sell', 'spread_mean', 'spread_max']


def sequence(chart: RollingChart, orders: bool = False) -> tuple[np.ndarray, int]:
    """ the rolling candles of a full chart as rows, oldest first, and the span of the window in ticks

    Columns: SEQUENCE_COLUMNS, with orders=True followed by ORDER_COLUMNS.
    Open, high, low and close are scaled to the window: 0 = its lowest low, 1 = its highest high
    (all 0.5 if the window has no span), so that a pattern looks the same on every time scale.
    Volume, delta and the order flow stay unscaled: they are normalized when training.
    The order flow of a rolling candle is the sum of the order flows of its candles;
    the mean spread is 0 if there were no orders.
    """
    if not chart.is_full:
        raise ValueError("sequence(): the rolling chart is not full yet")
    rolling = chart.candles
    low, high = min(r.low for r in rolling), max(r.high for r in rolling)
    span = high - low
    scale = (lambda p: (p - low) / span) if span else (lambda p: 0.5)
    rows = []
    for r in rolling:
        row = [scale(r.open), scale(r.high), scale(r.low), scale(r.close), r.volume, r.delta]
        if orders:
            flow = OrderFlow()
            for candle in r.candles:
                flow += candle.orders
            row += [flow.orders_buy, flow.orders_sell, flow.max_order_buy, flow.max_order_sell,
                    flow.spread_mean or 0, flow.spread_max]
        rows.append(row)
    return np.array(rows, dtype=float), span


@dataclass
class PyramidInput:
    """ the input of the pattern recognition for the decision after candle index """
    index: int              # index of the latest finished candle
    short: np.ndarray       # short term level: rows of SEQUENCE_COLUMNS + ORDER_COLUMNS, oldest first
    short_span: int         # span of the short term level in ticks
    long: np.ndarray        # superior level: rows of SEQUENCE_COLUMNS, oldest first
    long_span: int          # span of the superior level in ticks
    profile: np.ndarray     # volume profile of the last hour: rows of (volume, delta) around the close, lowest prices first


class Pyramid:
    """ the input of the pattern recognition (N038), built from the finished candles of a chart

    It attaches its rolling charts to the chart. The same code serves live trading and building the data set:
    after every finished candle, input() gives the input of the decision after this candle, once is_ready.
    Sizes as (n, length) of the rolling charts, profile as (bins, ticks per bin).
    """

    def __init__(self, chart: Chart, short: tuple[int, int] = SHORT, long: tuple[int, int] = LONG,
                 hour: tuple[int, int] = HOUR, profile: tuple[int, int] = (PROFILE_BINS, PROFILE_WIDTH)):
        self.short = RollingChart(*short)
        self.long  = RollingChart(*long)
        self.hour  = RollingChart(*hour)
        self._profile = profile
        for rolling in (self.short, self.long, self.hour):
            rolling.attach_to(chart)

    @property
    def is_ready(self) -> bool:
        return self.short.is_full and self.long.is_full and self.hour.is_full

    def input(self) -> PyramidInput:
        """ the input of the decision after the latest finished candle; the profile is centered on its close """
        latest = self.short.candles[-1].candles[-1]
        short, short_span = sequence(self.short, orders=True)
        long, long_span = sequence(self.long)
        return PyramidInput(latest.index, short, short_span, long, long_span,
                            profile_bins(self.hour.volumes, latest.close, *self._profile))
