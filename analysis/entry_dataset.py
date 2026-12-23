""" Data set of the entry model: the pyramid before every candle at which Kairos would enter, with the trade's outcome.

    Examples are the candles with exactly one precondition (Kairos does not enter if long and short are both possible)
    whose trade is finished; side +1 long, -1 short; label 1 if the trade earns more than its risk (target).
    The test days of datasetcategory keep all candidates (Kairos is played on them with the model);
    of the other days a random share KEEP is kept: neighbouring candidates mostly share the same trade.

    usage: entry_dataset.py BENTO_DIR LABEL_DIR OUT_DIR CANDLE_SIZE [DAYS] [--keep SHARE]
    e.g.   uv run python -I analysis/entry_dataset.py ../data/bento ../data/hephaistos/labels_3s ../data/hephaistos/entry_3s 3
    writes OUT_DIR/train/<file>_pyramid.npz and OUT_DIR/test/<file>_pyramid.npz, skips days already written
"""
import argparse
import datetime as dt
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import pandas as pd
from plutos import marketdata
from plutos.chart import Chart
from plutos.hephaistos.pyramid import Pyramid
from plutos.hephaistos.datasetcategory import category_path

KEEP = 0.4
# as run 4 (1 s candles), on the candles of the given size: two levels of 29 candles, the last hour for the profile
LEVELS = dict(short=(1, 29), long=(5, 29), profile=(45, 9), short_profile=(77, 3), long_profile=(105, 5))
HOUR_SECONDS = 3600
FLOAT32 = ['short', 'long', 'profile', 'short_profile', 'long_profile']


def day_of(file: Path) -> str:
    return file.name[6:16]


def candidates(labels: pd.DataFrame, day: str, test: bool, keep: float = KEEP) -> pd.DataFrame:
    """ the candles with exactly one precondition and a finished trade, all of them on test days, else the share keep """
    long = labels.pre_long & ~labels.pre_short & labels.result_long.notna()
    short = labels.pre_short & ~labels.pre_long & labels.result_short.notna()
    c = pd.DataFrame({
        'index': labels['index'], 'side': np.where(long, 1, -1), 'atr': labels.atr,
        'label': np.where(long, labels.target_long, labels.target_short).astype(int),
        'result': np.where(long, labels.result_long, labels.result_short),
        'risk': np.where(long, labels.risk_long, labels.risk_short)})[long | short]
    if not test:
        rng = np.random.default_rng(int(day.replace('-', '')))
        c = c[rng.random(len(c)) < keep]
    return c.reset_index(drop=True)


def build_day(args) -> tuple:
    file, label_dir, out_dir, size, keep = args
    day = day_of(file)
    test = category_path(dt.date.fromisoformat(day)) == 'test'
    c = candidates(pd.read_csv(label_dir / f'{day}.csv'), day, test, keep)
    wanted = {int(i): j for j, i in enumerate(c['index'])}
    chart = Chart(size)
    pyramid = Pyramid(chart, hour=(1, HOUR_SECONDS // size), **LEVELS)
    x, rows = [], []

    def collect(candle, _):         # registered after the pyramid: it already holds the candle
        if candle.index in wanted and pyramid.is_ready:
            x.append(pyramid.input())
            rows.append(wanted[candle.index])
    chart.register_callback(collect)
    for sample in marketdata.from_file(file):
        chart.append(sample)

    r = np.array(rows, dtype=int)
    data = {k: np.array([getattr(i, k) for i in x]) for k in ['index', 'short', 'short_span', 'long', 'long_span',
                                                              'profile', 'short_profile', 'long_profile']}
    data = {k: (v.astype(np.float32) if k in FLOAT32 else v) for k, v in data.items()}
    for k in ['side', 'label', 'result', 'risk', 'atr']:
        data[k] = c[k].to_numpy()[r]
    path = out_dir / ('test' if test else 'train') / f'{file.stem.removesuffix("_tbbo")}_pyramid.npz'
    np.savez_compressed(path, **data)
    return day, test, len(r), len(c)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('bento', type=Path)
    ap.add_argument('label_dir', type=Path)
    ap.add_argument('out_dir', type=Path)
    ap.add_argument('size', type=int)
    ap.add_argument('days', type=int, nargs='?', help='only the first days (a test)')
    ap.add_argument('--keep', type=float, default=KEEP, help='share of the candidates kept on days that are not test days')
    a = ap.parse_args()
    bento, label_dir, out_dir, size = a.bento, a.label_dir, a.out_dir, a.size
    for part in ('train', 'test'):
        (out_dir / part).mkdir(parents=True, exist_ok=True)
    done = {p.name.split('_')[1] for p in out_dir.glob('*/*_pyramid.npz')}
    files = [f for f in sorted(bento.glob('*_tbbo.dbn')) if (label_dir / f'{day_of(f)}.csv').exists()]
    if a.days:
        files = files[:a.days]
    todo = [(f, label_dir, out_dir, size, a.keep) for f in files if day_of(f) not in done]
    print(f'{len(files)} labeled days, {len(todo)} to build', flush=True)
    with Pool(4) as pool:
        for day, test, n, m in pool.imap_unordered(build_day, todo):
            print(f'{day} {"test" if test else "train"}: {n} examples of {m} candidates', flush=True)
