#
# labeler.py
#

import csv
import click
from pathlib import Path
from collections import deque
from types import SimpleNamespace

from .. import marketdata
from ..chart import MarketModel, Chart, Candle
from . import config


def label(chart: Chart):
    """ label a chart """
    trade_results(list(chart))
    for i, candle in enumerate(chart):
        candle.pre_short, candle.target_short = False, False
        candle.pre_long,  candle.target_long  = False, False
        if i > 2:
            candle_1 = chart[i - 1]
            candle_2 = chart[i - 2]
            delta_1 = (  candle.average - candle_1.average) / candle_1.average
            delta_2 = (candle_1.average - candle_2.average) / candle_2.average
            candle.pre_short = delta_1 < -config.TREND_FACTOR and delta_2 < -config.TREND_FACTOR
            candle.pre_long  = delta_1 >  config.TREND_FACTOR and delta_2 >  config.TREND_FACTOR

        if i < len(chart) - 2:
            candle_1 = chart[i + 1]
            candle_2 = chart[i + 2]
            delta = (candle_2.average - candle_1.average) / candle_1.average
            candle.target_short = (delta < -config.WIN_FACTOR) and candle.pre_short
            candle.target_long  = (delta >  config.WIN_FACTOR) and candle.pre_long


RESULT_FIELDNAMES = ['result_long', 'result_short']


class ChartView:
    """ the candles up to and including candle n, as the position manager sees them at candle n """

    def __init__(self, candles: list, n: int):
        self.candles, self.n = candles, n

    def __len__(self):
        return self.n + 1

    def __getitem__(self, k: int):
        assert k < 0, "only negative indices (counted from candle n backwards) are supported"
        return self.candles[self.n + 1 + k]


def trade_results(candles: list):
    """ set result_long / result_short of each candle

    The result is the gross profit in ticks of a trade entered at this candle,
    if the position manager would have been allowed to enter (ignoring the model signal),
    and then played with the position manager until it is left.
    None if no entry is possible (trading locked, swing too old, risk too big)
    or the trade is not finished at the end of the chart.
    A trade entered before a trading lock goes on within the lock, as in the position manager.

    Prices as in 'plutos estimate': entry at the open of the next candle, stop out at the active stop.
    """
    from .core import PositionManager   # imported here: core imports labeler

    # light copies: the position manager writes its decisions into the candles it gets,
    # this must not overwrite the decisions of a real simulation in the chart
    copies = [SimpleNamespace(low=c.low, high=c.high, close=c.close, swing_low=c.swing_low,
                              swing_high=c.swing_high, index=c.index, size=c.size) for c in candles]

    for n, candle in enumerate(candles):
        candle.result_long, candle.result_short = None, None
        if n >= len(candles) - 1 or PositionManager.is_trading_locked(candle):
            continue
        view = ChartView(candles, n)
        for side in (1, -1):
            age = candle.swing_low_age if side > 0 else candle.swing_high_age
            if age > config.MAX_SWING_AGE:
                continue
            stop_loss = PositionManager.initial_stop_loss(side, candle, view)
            if not 0 < (candle.close - stop_loss) * side < config.RISK:
                continue
            result = play_trade(candles, copies, n, side, stop_loss,
                                round(config.TRAIL_MIN_DISTANCE_ATR * candle.atr))
            if side > 0:
                candle.result_long = result
            else:
                candle.result_short = result


def play_trade(candles: list, copies: list, n: int, contracts: int, stop_loss: int, min_distance: int) -> int:
    """ play a trade entered at candle n with the position manager, returns the gross result in ticks """
    from .core import PositionManager

    pm = PositionManager()
    pm.contracts, pm.stop_loss, pm.min_distance = contracts, stop_loss, min_distance
    entry = candles[n + 1].open
    for i in range(n + 1, len(candles) - 1):
        active_stop = pm.stop_loss
        pm.on_candle(copies[i], None)
        if copies[i].exit:
            return (active_stop - entry) * contracts
    return None


def generate_chart(file: Path, candle_size: int) -> Chart:  # pragma: no cover
    """ generate a chart from a file with a given candle size """
    main_chart = Chart(candle_size=candle_size)
    model = MarketModel()
    model.charts.append(main_chart)
    model.simulate_file(file)
    return main_chart


@click.command('label')
@click.argument('file', type=click.Path(), help='name of market data file (.dbn)')
def label_cmd(file: Path): # pragma: no cover
    """ create a labeled chart """
    chart = generate_chart(file, config.CANDLE_SIZE)
    label(chart)

    file_parts = marketdata.parse_path(file)
    file_parts['parent'] = '.'
    file_parts['suffix'] = '.csv'
    file_parts['content'] = 'labeled-chart'
    chart_file = marketdata.assemble_path(file_parts)

    fieldnames = Candle.FIELDNAMES + ['pre_short', 'target_short', 'pre_long', 'target_long'] + RESULT_FIELDNAMES
    with open(chart_file, 'w', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows([candle.to_filtered_dict(fieldnames) for candle in chart])
    click.echo(f"Labeled chart written to '{chart_file}'")
