#
# hephaistos/pyramid.py
#
# The input of the pattern recognition (N038): a pyramid of rolling candles and the volume profile of the last hour.
# Only measured values, no hand-crafted features.
#

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import click

import numpy as np
import pandas as pd

from ..sample import VolumeProfile, OrderFlow
from ..chart import Chart, RollingCandle, RollingChart
from .. import marketdata
from ..kairos import config as kairos_config
from . import config

SHORT = (1, 9)      # rolling candles of 1 candle (36 s), 9 of them: the short term level with the order flow
LONG  = (5, 9)      # rolling candles of 5 candles (3 min), 9 of them: the superior level
HOUR  = (1, 100)    # the last hour (100 candles of 36 s) for the volume profile
PROFILE_BINS  = 45  # number of price bins of the volume profile, odd: the middle bin holds the close
PROFILE_WIDTH = 9   # ticks per price bin, odd: the middle bin is centered on the close


def profile_bins(profile: VolumeProfile, center: float, n: int = PROFILE_BINS, width: int = PROFILE_WIDTH) -> np.ndarray:
    """ volume and delta of the profile in n bins of width ticks, the middle bin centered on the center price

    The bins lie on the tick grid: a center between two ticks is rounded to the nearest tick
    (round(): exactly between two ticks to the even one).
    Returns an array of shape (n, 2): column 0 volume, column 1 delta, row 0 the lowest prices.
    Bin i holds the prices c + (i - n // 2) * width - width // 2 .. c + (i - n // 2) * width + width // 2,
    c = round(center). Prices outside of all bins are ignored. The profile stays unchanged.
    """
    if n <= 0 or n % 2 == 0 or width <= 0 or width % 2 == 0:
        raise ValueError(f"profile_bins(): 'n' ({n}) and 'width' ({width}) must be odd and greater than zero")
    bins = np.zeros((n, 2), dtype=np.int64)
    if profile.volume == 0:
        return bins
    first = round(center) - (n // 2) * width - width // 2     # lowest price of the lowest bin
    for price in range(max(profile.low, first), min(profile.high, first + n * width - 1) + 1):
        i = (price - first) // width
        bins[i, 0] += profile[price]
        bins[i, 1] += profile.delta_at(price)
    return bins


def scaled_profile_bins(profile: VolumeProfile, center: float, n: int) -> np.ndarray:
    """ the profile without scale: volume and delta in n bins relative to the span of the profile,
    so that the footprint does not carry the ATR (N043)

    The span is the number of prices from the lowest to the highest price of the profile: high - low + 1 ticks.
    The bins reach from center - span to center + span, so that the whole profile fits wherever the center lies in it.
    They are 2 * span / n ticks wide, the middle bin is centered on the center price.
    Each price fills its tick evenly: its volume and delta are split over the bins in proportion to the overlap,
    so that the bins show no pattern of the tick grid. A profile stretched over k times as many ticks
    gives the same bins: a profile looks the same on every scale.

    Returns an array of shape (n, 2): column 0 volume, column 1 delta, both as shares of the volume of the profile
    (the volumes add up to 1), row 0 the lowest prices. An empty profile gives zeros. The profile stays unchanged.
    """
    if n <= 0 or n % 2 == 0:
        raise ValueError(f"scaled_profile_bins(): 'n' ({n}) must be odd and greater than zero")
    bins = np.zeros((n, 2))
    if profile.volume == 0:
        return bins
    if not profile.low <= center <= profile.high:
        raise ValueError(f"scaled_profile_bins(): the center {center} lies outside the profile "
                         f"({profile.low} - {profile.high})")
    prices = np.arange(profile.low, profile.high + 1)
    span = len(prices)
    edges = center - span + np.arange(n + 1) * (2 * span / n)     # of the bins
    bounds = np.append(prices - 0.5, profile.high + 0.5)           # of the ticks of the prices
    for column, values in enumerate(([profile[p] for p in prices], [profile.delta_at(p) for p in prices])):
        below = np.concatenate([[0], np.cumsum(values)])           # volume (delta) below each bound
        bins[:, column] = np.diff(np.interp(edges, bounds, below)) / profile.volume
    return bins


SEQUENCE_COLUMNS = ['open', 'high', 'low', 'close', 'volume', 'delta']
ORDER_COLUMNS    = ['orders_buy', 'orders_sell', 'max_order_buy', 'max_order_sell', 'spread_mean', 'spread_max']


def window_scale(rolling: list[RollingCandle]) -> tuple[Callable[[float], float], int]:
    """ the scale of the window of the rolling candles and the span of the window in ticks

    The scale is a function of a price: 0 at the lowest low of the window, 1 at its highest high,
    linear in between (0.5 for every price if the window has no span), so that a pattern looks the same
    on every time scale. It takes prices between two ticks as well, like the averages of the candles.
    """
    low, high = min(r.low for r in rolling), max(r.high for r in rolling)
    span = high - low
    scale = (lambda p: (p - low) / span) if span else (lambda p: 0.5)
    return scale, span


def sequence(chart: RollingChart, orders: bool = False) -> tuple[np.ndarray, int]:
    """ the rolling candles of a full chart as rows, oldest first, and the span of the window in ticks

    Columns: SEQUENCE_COLUMNS, with orders=True followed by ORDER_COLUMNS.
    Open, high, low and close are scaled to the window (see window_scale): 0 = its lowest low, 1 = its highest high
    (all 0.5 if the window has no span), so that a pattern looks the same on every time scale.
    Volume, delta and the order flow stay unscaled: they are normalized when training.
    The order flow of a rolling candle is the sum of the order flows of its candles;
    the mean spread is 0 if there were no orders.
    """
    if not chart.is_full:
        raise ValueError("sequence(): the rolling chart is not full yet")
    rolling = chart.candles
    scale, span = window_scale(rolling)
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


SCALED_SEQUENCE_COLUMNS = ['open', 'high', 'low', 'close', 'average', 'volume', 'delta']


def scaled_sequence(chart: RollingChart) -> np.ndarray:
    """ the rolling candles of a full chart without scale as rows, oldest first,
    so that the candles do not carry the ATR, like the footprint (N044)

    Columns: SCALED_SEQUENCE_COLUMNS. Open, high, low and close are the same as in sequence(),
    the average is scaled to the window the same way (see window_scale):
    the exact volume weighted average price of all trades of a rolling candle.
    Volume and delta are shares of the volume of the window, the volumes add up to 1:
    a quiet and a lively market with the same pattern give the same rows.
    Left out are the span of the window and the order flow: they carry the scale of the market.
    Every candle holds trades, so the window always has a volume.
    """
    if not chart.is_full:
        raise ValueError("scaled_sequence(): the rolling chart is not full yet")
    rolling = chart.candles
    scale, _ = window_scale(rolling)
    volume = sum(r.volume for r in rolling)
    return np.array([[scale(r.open), scale(r.high), scale(r.low), scale(r.close), scale(r.average),
                      r.volume / volume, r.delta / volume] for r in rolling], dtype=float)


@dataclass
class PyramidInput:
    """ the input of the pattern recognition for the decision after candle index """
    index: int              # index of the latest finished candle
    short: np.ndarray       # short term level: rows of SEQUENCE_COLUMNS + ORDER_COLUMNS, oldest first
    short_span: int         # span of the short term level in ticks
    long: np.ndarray        # superior level: rows of SEQUENCE_COLUMNS, oldest first
    long_span: int          # span of the superior level in ticks
    profile: np.ndarray     # volume profile of the last hour: rows of (volume, delta) around the close, lowest prices first
    short_profile: np.ndarray | None = None     # finer volume profile of the short term level (if configured), as profile
    long_profile: np.ndarray | None = None      # volume profile of the superior level (if configured), as profile


class Pyramid:
    """ the input of the pattern recognition (N038), built from the finished candles of a chart

    It attaches its rolling charts to the chart. The same code serves live trading and building the data set:
    after every finished candle, input() gives the input of the decision after this candle, once is_ready.
    Sizes as (n, length) of the rolling charts, profile as (bins, ticks per bin).
    short_profile and long_profile: optional volume profiles over the candles of the short and the superior level,
    as (bins, ticks per bin); a shorter level spans fewer prices and can be resolved finer than the hour.
    """

    def __init__(self, chart: Chart, short: tuple[int, int] = SHORT, long: tuple[int, int] = LONG,
                 hour: tuple[int, int] = HOUR, profile: tuple[int, int] = (PROFILE_BINS, PROFILE_WIDTH),
                 short_profile: tuple[int, int] | None = None, long_profile: tuple[int, int] | None = None):
        self.short = RollingChart(*short)
        self.long  = RollingChart(*long)
        self.hour  = RollingChart(*hour)
        self._profile = profile
        self._short_profile = short_profile
        self._long_profile = long_profile
        for rolling in (self.short, self.long, self.hour):
            rolling.attach_to(chart)

    @property
    def is_ready(self) -> bool:
        return self.short.is_full and self.long.is_full and self.hour.is_full

    def input(self) -> PyramidInput:
        """ the input of the decision after the latest finished candle; the profiles are centered on its close """
        latest = self.short.candles[-1].candles[-1]
        short, short_span = sequence(self.short, orders=True)
        long, long_span = sequence(self.long)
        def level_profile(rolling, size):
            return profile_bins(rolling.volumes, latest.close, *size) if size else None
        return PyramidInput(latest.index, short, short_span, long, long_span,
                            profile_bins(self.hour.volumes, latest.close, *self._profile),
                            level_profile(self.short, self._short_profile), level_profile(self.long, self._long_profile))


# forward label (N038): what happens in the next HORIZON candles after a candle
HORIZON      = 5
MOVE         = 0.6    # up / down: fitted move over the future window of at least this share of its span ...
DEV          = 0.18   # ... and a deviation from the fitted line of at most this share of its span
SIDE_MOVE    = 0.3    # side: fitted move below this share of the span ...
SIDE_RATIO   = 1.0    # ... and a future span not wider than this multiple of the span of as many candles before
LABELS       = ['none', 'up', 'down', 'side']    # the label is the index in this list
NO_LABEL     = -1     # candles without enough past or future


def shape(close: np.ndarray, high: np.ndarray, low: np.ndarray) -> tuple[float, float, int]:
    """ shape of a window: (move, dev, span)

    move: slope of the least-squares line through the closes times the window length, relative to the span,
          about +1 for a straight rise over the whole span, about 0 for no direction
    dev:  standard deviation of the closes from that line relative to the span: small for a calm trend or a narrow band
    span: highest high - lowest low of the window; move and dev are 0 without a span
    """
    span = high.max() - low.min()
    if span <= 0:
        return 0.0, 0.0, span
    x = np.arange(len(close)) - (len(close) - 1) / 2
    slope = (x * (close - close.mean())).sum() / (x * x).sum()
    resid = close - close.mean() - slope * x
    return float(slope * (len(close) - 1) / span), float(resid.std() / span), span


def forward_labels(candles: list, horizon: int = HORIZON) -> pd.DataFrame:
    """ the forward label of every candle of a day, with the values it is decided on (N038)

    Future window of candle t: the close of t and the candles t+1 .. t+horizon (offline only, it needs the future).
    Past window: the candles t-horizon+1 .. t, only for the span. Candles without enough past or future get NO_LABEL.
    """
    rows = []
    for t, candle in enumerate(candles):
        if t < horizon - 1 or t + horizon >= len(candles):
            rows.append((candle.index, np.nan, np.nan, np.nan, np.nan, np.nan, NO_LABEL))
            continue
        future, past = candles[t + 1:t + horizon + 1], candles[t - horizon + 1:t + 1]
        move, dev, span = shape(np.array([candle.close] + [c.close for c in future]),
                                np.array([candle.close] + [c.high for c in future]),
                                np.array([candle.close] + [c.low for c in future]))
        past_span = max(c.high for c in past) - min(c.low for c in past)
        ratio = span / past_span if past_span else (np.inf if span else 1.0)
        if move >= MOVE and dev <= DEV:
            label = LABELS.index('up')
        elif move <= -MOVE and dev <= DEV:
            label = LABELS.index('down')
        elif abs(move) < SIDE_MOVE and ratio <= SIDE_RATIO:
            label = LABELS.index('side')
        else:
            label = LABELS.index('none')
        rows.append((candle.index, move, dev, span, past_span, ratio, label))
    return pd.DataFrame(rows, columns=['index', 'move', 'dev', 'span', 'past_span', 'ratio', 'label'])


def build_day(file: Path, candle_size: int = kairos_config.CANDLE_SIZE, horizon: int = HORIZON, **sizes) -> dict[str, np.ndarray]:
    """ input and label of every candle of a day that has both (sizes: see Pyramid)

    The candles are built from the samples of the file, as in live trading. A candle is kept,
    if the pyramid is ready after it and its forward label is known.
    """
    chart = Chart(candle_size)
    pyramid = Pyramid(chart, **sizes)
    candles, inputs = [], {}
    def collect(candle, _):                             # registered after the pyramid: it already holds the candle
        candles.append(candle)
        if pyramid.is_ready:
            inputs[candle.index] = pyramid.input()
    chart.register_callback(collect)
    for sample in marketdata.from_file(file):
        chart.append(sample)

    labels = forward_labels(candles, horizon)
    labels = labels[(labels.label != NO_LABEL) & labels['index'].isin(inputs.keys())]
    x = [inputs[i] for i in labels['index']]
    return {
        'index':      labels['index'].to_numpy(),
        'short':      np.array([i.short for i in x]),
        'short_span': np.array([i.short_span for i in x]),
        'long':       np.array([i.long for i in x]),
        'long_span':  np.array([i.long_span for i in x]),
        'profile':    np.array([i.profile for i in x]),
        'label':      labels.label.to_numpy(),
        'move':       labels.move.to_numpy(),
        'dev':        labels.dev.to_numpy(),
        'ratio':      labels.ratio.to_numpy(),
    }


def dataset_path(file: Path, out_dir: Path) -> Path:
    """ the path of the data set of a day: SYMBOL_DATE_pyramid.npz in out_dir """
    parts = marketdata.parse_path(file)
    parts.update(parent=out_dir, content='pyramid', suffix='.npz', range=None)
    return marketdata.assemble_path(parts)


def write_day(file: Path, out_dir: Path, **kwargs) -> Path:
    """ builds the data set of a day (see build_day) and writes it compressed to out_dir """
    path = dataset_path(file, out_dir)
    np.savez_compressed(path, **build_day(file, **kwargs))
    return path


def load_day(path: Path) -> dict[str, np.ndarray]:
    with np.load(path) as data:
        return dict(data)


@click.command('pyramid')
@click.argument('files', nargs=-1, type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option('-o', '--out-dir', type=click.Path(file_okay=False, path_type=Path), default=None,
              help='output directory, default $HEPHAISTOS_DIR/pyramid')
def pyramid_cmd(files: tuple[Path], out_dir: Path): # pragma: no cover
    """ builds the data set of the pattern recognition from Databento files (*.dbn -> *_pyramid.npz) """
    out_dir = out_dir or config.PYRAMID_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    for file in files:
        path = write_day(file, out_dir)
        click.echo(f"{path}: {len(load_day(path)['label'])} candles")
