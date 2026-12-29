#
# labeler.py
#

import csv
import click
from pathlib import Path
from types import SimpleNamespace

from .. import marketdata
from ..chart import MarketModel, Chart, Candle
from . import config
from ..kairos import config as kairos_config
from ..kairos.core import PositionManager


def label(chart: Chart):
    """ label a chart

    pre_long / pre_short: the position manager could enter at this candle (see trade_results).
    target_long / target_short: the trade entered at this candle is worth its risk (see is_target).
    """
    candles = list(chart)
    trade_results(candles)
    for candle in candles:
        candle.target_long = candle.pre_long and is_target(candle.result_long, candle.risk_long)
        candle.target_short = candle.pre_short and is_target(candle.result_short, candle.risk_short)


def is_target(result: int | None, risk: int) -> bool:
    """ True if the trade earns more than config.MIN_PROFIT_RISK_RATIO times its initial risk

    result is None if the trade is not finished at the end of the chart: no target.
    """
    return result is not None and result > config.MIN_PROFIT_RISK_RATIO * risk


RESULT_FIELDNAMES = ['risk_long', 'result_long', 'risk_short', 'result_short']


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
    """ set pre_long / pre_short, risk_long / risk_short and result_long / result_short of each candle

    pre is True if the position manager would be allowed to enter at this candle
    (ignoring the model signal): not trading locked, the entry conditions of
    PositionManager.entry_stop_loss are met, and there is a next candle for the entry.

    The risk is the distance in ticks from the entry price at the close (see PositionManager.entry_price)
    to the initial stop loss, as the position manager checks it at the entry. None if no entry is possible.

    The result is the gross profit in ticks of a trade entered at this candle,
    if the position manager would have been allowed to enter (ignoring the model signal),
    and then played with the position manager until it is left.
    None if no entry is possible (trading locked, swing too old, risk too big)
    or the trade is not finished at the end of the chart.
    A trade entered before a trading lock goes on within the lock, as in the position manager.

    Prices as in 'plutos estimate': entry at the open of the next candle, rounded against the position
    (see PositionManager.entry_price), stop out at the active stop.
    """
    # light copies: the position manager writes its decisions into the candles it gets,
    # this must not overwrite the decisions of a real simulation in the chart
    copies = [SimpleNamespace(low=c.low, high=c.high, close=c.close, swing_low=c.swing_low,
                              swing_high=c.swing_high, index=c.index, size=c.size,
                              value_area_width=c.value_area_width, signal_long=False, signal_short=False) for c in candles]

    for n, candle in enumerate(candles):
        candle.pre_long, candle.pre_short = False, False
        candle.risk_long, candle.risk_short = None, None
        candle.result_long, candle.result_short = None, None
        if n >= len(candles) - 1 or PositionManager.is_trading_locked(candle):
            continue
        view = ChartView(candles, n)
        for side in (1, -1):
            stop_loss = PositionManager.entry_stop_loss(side, candle, view)
            if stop_loss is None:
                continue
            risk = (PositionManager.entry_price(side, candle.close) - stop_loss) * side
            result = play_trade(candles, copies, n, side, stop_loss, candle.atr)
            if side > 0:
                candle.pre_long, candle.risk_long, candle.result_long = True, risk, result
            else:
                candle.pre_short, candle.risk_short, candle.result_short = True, risk, result


def play_trade(candles: list, copies: list, n: int, contracts: int, stop_loss: int, atr: float) -> int:
    """ play a trade entered at candle n with the position manager, returns the gross result in ticks """
    pm = PositionManager()
    pm.enter(contracts, stop_loss, atr)
    entry = PositionManager.entry_price(contracts, candles[n + 1].open)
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
    model.add_chart(main_chart)
    model.simulate_file(file)
    return main_chart


@click.command('label')
@click.argument('file', type=click.Path(), help='name of market data file (.dbn)')
def label_cmd(file: Path): # pragma: no cover
    """ create a labeled chart """
    chart = generate_chart(file, kairos_config.CANDLE_SIZE)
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
