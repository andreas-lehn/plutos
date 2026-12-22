""" Kairos labels per candle for a candle size: every candle at which Kairos could enter, with the trade result.

    For the entry model (notes N039, N040): Kairos without model and without the sideways lock, with the time locks
    and today's parameters; only the candle size changes. Per day a CSV with the candles that have a precondition:
    index, close, atr, pre_long, pre_short, risk_long, risk_short, result_long, result_short, target_long, target_short.
    Days whose CSV exists already are skipped, so an interrupted run can simply be started again.

    usage: kairos_labels.py BENTO_DIR OUT_DIR CANDLE_SIZE [DAYS]
    e.g.   uv run python -I analysis/kairos_labels.py ../data/bento ../data/hephaistos/labels_3s 3
"""
import sys
from multiprocessing import Pool
from pathlib import Path
import pandas as pd
from plutos import marketdata
from plutos.chart import Chart, MarketModel
from plutos.hephaistos import labeler
from plutos.kairos import config

# days left out (notes N037): shortened holiday sessions, contract roll Mondays, days with degraded data
EXCLUDED = {'2026-01-19', '2026-02-16', '2026-04-03', '2026-05-25', '2026-06-19', '2026-07-03', '2026-09-07',
            '2026-11-26', '2026-11-27',
            '2026-03-16', '2026-06-15', '2026-09-14', '2026-12-14',
            '2026-03-17', '2026-04-10', '2026-11-02', '2026-11-09', '2026-11-16', '2026-11-23'}

# the trading locks of kairos/config.py in seconds since session start (17:00 Chicago): 17:00 - 18:00, 08:20 - 10:00, 14:45 - 16:00
LOCK_SECONDS = [(0, 3600), (55200, 61200), (78300, 82800)]

COLUMNS = ['index', 'close', 'atr', 'pre_long', 'pre_short', 'risk_long', 'risk_short',
           'result_long', 'result_short', 'target_long', 'target_short']


def day_of(file: Path) -> str:
    return file.name[6:16]


def label_day(args) -> tuple:
    file, out_dir, size = args
    config.CANDLE_SIZE = size
    config.TRADING_LOCKS = [(first // size, end // size) for first, end in LOCK_SECONDS]
    config.MIN_VALUE_AREA_WIDTH = 0  # no sideways lock: a value area that is not known yet still locks (first hour)
    chart = Chart(candle_size=size)
    model = MarketModel()
    model.add_chart(chart)
    model.feed_with_samples(marketdata.from_file(file))
    labeler.label(chart)
    rows = [{k: getattr(c, k) for k in COLUMNS} for c in chart if c.pre_long or c.pre_short]
    pd.DataFrame(rows, columns=COLUMNS).to_csv(out_dir / f'{day_of(file)}.csv', index=False)
    return day_of(file), len(chart), len(rows)


if __name__ == '__main__':
    bento, out_dir, size = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
    out_dir.mkdir(parents=True, exist_ok=True)
    files = [f for f in sorted(bento.glob('*_tbbo.dbn')) if day_of(f) not in EXCLUDED]
    if len(sys.argv) > 4:
        files = files[:int(sys.argv[4])]
    todo = [(f, out_dir, size) for f in files if not (out_dir / f'{day_of(f)}.csv').exists()]
    print(f'{len(files)} days, {len(todo)} to label', flush=True)
    with Pool(4) as pool:
        for day, candles, rows in pool.imap_unordered(label_day, todo):
            print(f'{day}: {candles} candles, {rows} with a precondition', flush=True)
