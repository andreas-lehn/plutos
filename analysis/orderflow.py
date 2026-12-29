""" aggressor volume per candle: buy (side 'B') and sell (side 'A') volume

usage: orderflow.py DBN OUT_CSV

The trades are assigned to candles like the chart does: candle index = seconds since session start // 12.
The chart is built as well, to map the candle index to the row number used in the other tables
and to check that the volumes match.
"""
import sys, csv
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import databento as db

from plutos.chart import Chart, MarketModel
from plutos.marketdata import SampleBuilder
from plutos.kairos import config


def main(dbn: str, out: str):
    chart = Chart(candle_size=config.CANDLE_SIZE)
    model = MarketModel()
    model.charts.append(chart)
    model.simulate_file(Path(dbn))
    candles = list(chart)

    buy, sell, other = defaultdict(int), defaultdict(int), defaultdict(int)
    for r in db.DBNStore.from_file(dbn):
        idx = SampleBuilder.sample_index(r.ts_event) // config.CANDLE_SIZE
        side = r.side
        if side == 'B':
            buy[idx] += r.size
        elif side == 'A':
            sell[idx] += r.size
        else:
            other[idx] += r.size

    rows, mismatch = [], 0
    for n, c in enumerate(candles):
        b, s, o = buy[c.index], sell[c.index], other[c.index]
        if b + s + o != c.volume:
            mismatch += 1
        rows.append(dict(index=n, candle_index=c.index, buy=b, sell=s, none=o, volume=c.volume))
    print(f'{dbn}: {len(candles)} candles, volume mismatch in {mismatch}', file=sys.stderr)

    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
