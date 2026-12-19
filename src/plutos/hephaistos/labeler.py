#
# labeler.py
#

import csv
import click
from pathlib import Path
from collections import deque

from .. import marketdata
from ..chart import MarketModel, Chart, Candle
from . import config
from ..kairos import config as kairos_config


def label(chart: Chart):
    """ label a chart """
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
    chart = generate_chart(file, kairos_config.CANDLE_SIZE)
    label(chart)

    file_parts = marketdata.parse_path(file)
    file_parts['parent'] = '.'
    file_parts['suffix'] = '.csv'
    file_parts['content'] = 'labeled-chart'
    chart_file = marketdata.assemble_path(file_parts)

    fieldnames = Candle.FIELDNAMES + ['pre_short', 'target_short', 'pre_long', 'target_long']
    with open(chart_file, 'w', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows([candle.to_filtered_dict(fieldnames) for candle in chart])
    click.echo(f"Labeled chart written to '{chart_file}'")
