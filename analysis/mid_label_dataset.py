""" Data set of the examples and the mid price label of run 4 (N041), on candles of any size.

    Examples: the first candle of each slot of --slot seconds in the Kairos windows 18:00 - 08:20 and 10:00 - 14:45
    Chicago, once the window of the last hour is full (the data sets of the inputs start there).
    Left out are candles whose index two candles have: cme.sample_index rounds the time stamp of a sample (that of
    its last trade) to microseconds. If the last trade of the last but one second of a candle lies in its last half
    microsecond, the sample gets the index of the last second, the chart finishes the candle on it, and the sample of
    the last second starts a second candle with the same index (2026-02-03, candle 5582 of 12 s). The data sets of the
    inputs take every candle of a wanted index and would find it twice.
    Label: the mid price is (bid + ask) / 2 of the TBBO quote, the book right before a trade, in ticks.
    From the mid of the first valid quote of the next candle (when our order arrives at the earliest), which threshold
    + or - max(k * atr, 4 ticks) does the mid of the last valid quote of the next 15 candles touch first?
    0 side (none), 1 up, 2 down. atr is the chart's (mean range of the last 9 candles), k depends on the phase of the day.
    k was chosen so that 40 % of the examples are side in every phase:
      run 4 on 1 s candles (the defaults)   --size 1 --slot 30 --k 3.2,3.9,3.75,3.05,2.55
      12 s candles (the 189 days of N045)   --size 12 --slot 24 --k 2.15,2.25,2.25,2.15,2.1

    The days are those of DAYS_DIR, one file per day <contract>_<date>_<name>.npz, e.g. the data set of run 4.

    usage: mid_label_dataset.py BENTO_DIR DAYS_DIR OUT_DIR [DAYS] [--size SECONDS] [--slot SECONDS] [--k K1,K2,K3,K4,K5]
    e.g.   uv run python -I analysis/mid_label_dataset.py ../data/bento ../data/hephaistos/pyramid_1s_v2 \
               ../data/hephaistos/mid_labels_12s --size 12 --slot 24 --k 2.15,2.25,2.25,2.15,2.1
    writes OUT_DIR/<contract>_<date>_labels.npz with index, label, phase, atr and thr, skips days already written
"""
import argparse
import time
from datetime import datetime, timezone
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import pandas as pd
import databento as db
from plutos import cme, marketdata
from plutos.chart import Chart

SIZE = 1                                    # seconds of a candle: run 4 on 1 s candles
SLOT = 30                                   # seconds: run 4 took the first candle of each 30 s slot
K = [3.2, 3.9, 3.75, 3.05, 2.55]            # k of run 4 in the phases 1 to 5
N = 15                                      # candles of the label
MIN_TICKS = 4.0                             # the smallest threshold
HOUR = 3600                                 # seconds of the window of the last hour
WINDOWS = [(3600, 55200), (61200, 78300)]   # seconds since 17:00 Chicago: 18:00 - 08:20 and 10:00 - 14:45
PHASES = [3600, 18000, 32400, 46800, 61200]  # seconds since 17:00: the phases 1 to 5 begin at 18:00, 22:00, 02:00,
                                            # 06:00 and 10:00 Chicago


def stem(path: Path) -> str:
    """ <contract>_<date> of a file of the data sets """
    return '_'.join(path.name.split('_')[:2])


def mids(bento: Path, size: int) -> pd.DataFrame:
    """ the mid of the first and of the last valid quote of each candle of size seconds, in ticks, by candle index """
    df = db.DBNStore.from_file(bento).to_df()
    ts = df['ts_event'].astype('int64').to_numpy() // 10**9
    first = datetime.fromtimestamp(ts[0], tz=timezone.utc)
    start, end = cme.session(first)
    if first >= end:
        start = end
    second = ts - int(start.timestamp())
    bid, ask = df['bid_px_00'].to_numpy(), df['ask_px_00'].to_numpy()
    ok = (ask > bid) & (bid > 0) & (ask < 1e6)
    mid = pd.Series((bid + ask)[ok] / 2 / 0.25, index=second[ok])
    candle = mid.index.to_numpy() // size
    return pd.DataFrame({'first': mid.groupby(candle).first(), 'last': mid.groupby(candle).last()})


def first_touch(D: np.ndarray, thr: np.ndarray) -> np.ndarray:
    """ the label of the moves D of the mid (one row per example): 0 side, 1 up, 2 down """
    hit = np.abs(D) >= thr[:, None]
    first = hit.argmax(axis=1)
    up = D[np.arange(len(D)), first] > 0
    return np.where(~hit.any(axis=1), 0, np.where(up, 1, 2))


def build_day(args) -> tuple[str, int, float]:
    days_file, bento_dir, out_dir, size, slot, k = args
    start = time.time()
    bento = bento_dir / f'{stem(days_file)}_tbbo.dbn'
    chart = Chart(size)
    rows = []
    chart.register_callback(lambda candle, _: rows.append((candle.index, candle.atr)))
    for sample in marketdata.from_file(bento):
        chart.append(sample)
    index = np.array([r[0] for r in rows], dtype=np.int64)
    atr = np.array([np.nan if r[1] is None else r[1] for r in rows], dtype=np.float64)
    m = mids(bento, size).reindex(index)
    first_mid, last_mid = m['first'].to_numpy(), m['last'].to_numpy()

    seconds = index * size
    in_window = np.zeros(len(index), bool)
    for a, b in WINDOWS:
        in_window |= (seconds >= a) & (seconds < b)
    slots = seconds // slot
    first_in_slot = np.r_[True, slots[1:] != slots[:-1]]
    hour_full = np.arange(1, len(index) + 1) >= HOUR // size     # candles finished, the decision candle included
    values, counts = np.unique(index, return_counts=True)
    unique = np.isin(index, values[counts == 1])
    candidates = in_window & first_in_slot & hour_full
    duplicates = int((candidates & ~unique).sum())
    p = np.nonzero(candidates & unique)[0]
    p = p[p + N < len(index)]
    D = last_mid[p[:, None] + np.arange(1, N + 1)] - first_mid[p + 1][:, None]
    valid = ~(np.isnan(D).any(axis=1) | np.isnan(atr[p]))
    p, D = p[valid], D[valid]

    phase = np.searchsorted(PHASES, seconds[p], side='right')
    thr = np.maximum(np.array(k)[phase - 1] * atr[p], MIN_TICKS)
    np.savez_compressed(out_dir / f'{stem(days_file)}_labels.npz', index=index[p], label=first_touch(D, thr),
                        phase=phase.astype(np.int64), atr=atr[p], thr=thr)
    return stem(days_file).split('_')[1], len(p), duplicates, time.time() - start


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('bento', type=Path)
    ap.add_argument('days_dir', type=Path)
    ap.add_argument('out_dir', type=Path)
    ap.add_argument('days', type=int, nargs='?', help='only the first days (a test)')
    ap.add_argument('--size', type=int, default=SIZE, help='seconds of a candle')
    ap.add_argument('--slot', type=int, default=SLOT, help='seconds of a slot, one example per slot')
    ap.add_argument('--k', type=lambda s: [float(x) for x in s.split(',')], default=K, help='k of the phases 1 to 5')
    a = ap.parse_args()
    if HOUR % a.size or len(a.k) != len(PHASES):
        raise SystemExit(f'an hour must be a whole number of candles, and k needs {len(PHASES)} values')
    a.out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(a.days_dir.glob('*.npz'))
    if a.days:
        files = files[:a.days]
    todo = [(f, a.bento, a.out_dir, a.size, a.slot, a.k) for f in files
            if not (a.out_dir / f'{stem(f)}_labels.npz').exists()]
    print(f'{len(files)} days, {len(todo)} to build, size {a.size} s, slot {a.slot} s, k {a.k}', flush=True)
    with Pool(8) as pool:
        for day, n, duplicates, seconds in pool.imap_unordered(build_day, todo):
            print(f'{day}: {n} examples, {duplicates} left out at a candle index of two candles, {seconds:.0f} s',
                  flush=True)
