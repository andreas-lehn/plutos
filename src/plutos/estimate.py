#
# Estimate the trading result recorded in chart files
#
# Any trading module (Hephaistos, YesterdaysWeather, ...) records its trades in the chart.
# This module evaluates the chart, independent of the module that traded.
#

import click
import pandas as pd
from pathlib import Path

from . import marketdata
from .sim import STATISTICS_HEADER, statistics_row


def estimate_trades(chart: pd.DataFrame) -> pd.DataFrame:
    """ estimate the trades recorded in the candles of a chart

    The chart needs the columns written by the position manager:
    'contracts', 'stop_loss', 'entry', 'exit', 'locked' and the candle columns 'index', 'open'.

    Assumptions:
     * entry at candle n: the order is executed at the open of candle n+1
     * stopped out at candle n: the position is closed at the stop loss valid during candle n
       (the stop loss of candle n-1)
     * closed because of the trading lock at candle n: closed at the open of candle n+1
     * a position still open at the end of the chart is not counted

    Returns one row per trade with the columns of a trade pair:
    'open_time', 'open_price', 'close_time', 'close_price', 'size' and additionally 'exit_reason'.
    Times are candle indices, prices are in ticks.
    """
    trades = []
    open_trade = None
    rows = chart.to_dict('records')
    for n, candle in enumerate(rows):
        if candle['exit'] and open_trade:
            if candle['locked']:
                if n + 1 >= len(rows):
                    break
                close_time, close_price, reason = rows[n + 1]['index'], rows[n + 1]['open'], 'lock'
            else:
                close_time, close_price, reason = candle['index'], rows[n - 1]['stop_loss'], 'stop'
            trades.append(dict(open_trade, close_time=close_time, close_price=int(close_price), exit_reason=reason))
            open_trade = None

        if candle['entry']:
            if n + 1 >= len(rows):
                break
            next_candle = rows[n + 1]
            open_trade = dict(open_time=next_candle['index'], open_price=int(next_candle['open']), size=int(candle['contracts']))

    return pd.DataFrame(trades, columns=['open_time', 'open_price', 'close_time', 'close_price', 'size', 'exit_reason'])


def chart_label(file: Path) -> str:
    """ short label of a chart file: its date, if the file follows the Plutos naming convention """
    try:
        return str(marketdata.parse_path(file)['date'])
    except ValueError:
        return Path(file).stem


FEE = 4 # costs of a trade (round trip) per contract in ticks: 3.5 at Tradovate, rounded up to be conservative


@click.command('estimate')
@click.argument('chart_files', nargs=-1, required=True, type=click.Path(exists=True, dir_okay=False))
@click.option('-f', '--fee', type=int, default=FEE, show_default=True, help="costs of a trade (round trip) per contract in ticks")
@click.option('-o', '--out-file', type=click.Path(writable=True), help="output file for the estimated trades")
def estimate_cmd(chart_files, fee, out_file): # pragma: no cover
    """ estimate the trading result from chart files (e.g. written by 'hephaistos sim')

    Entries are assumed at the open of the next candle, stop outs at the stop loss.
    All figures in the table are gross, fees are shown separately. The net result per day is shown below.
    Several chart files give one row per chart and a total.
    """
    all_trades = []
    click.secho(f"{'chart':12s}  {STATISTICS_HEADER}", bold=True)
    for file in sorted(chart_files):
        trades = estimate_trades(pd.read_csv(file))
        trades.insert(0, 'chart', chart_label(file))
        all_trades.append(trades)
        click.echo(f"{chart_label(file):12s}  {statistics_row(trades, fee)}")

    total = pd.concat(all_trades, ignore_index=True)
    if len(chart_files) > 1:
        click.secho(f"{'total':12s}  {statistics_row(total, fee)}", bold=True)

    gross = int(((total['close_price'] - total['open_price']) * total['size']).sum())
    fees = int(fee * total['size'].abs().sum())
    days = len(chart_files)
    click.echo()
    click.secho(f"net: {gross - fees} ticks = {(gross - fees) / days:.1f} ticks per day ({days} days, fee {fee} ticks per contract)", bold=True)
    click.echo(f"exit reasons: {total['exit_reason'].value_counts().to_dict()}")

    if out_file:
        total.to_csv(out_file, index=False)
        click.echo(f"trades written to '{out_file}'")
