""" Data set of the ATR-free model: the candles and the volume profiles of run 4, both without scale.

    Examples and labels are those of run 4 (N041), read from its data set: the same candles, the same mid price label.
    The volume profiles without scale are those of the footprint model (N044), read from its data set, so that
    against the footprint model only the candles are new. The candles are built from the TBBO files as in live trading,
    with the rolling windows of run 4: the short level (29 candles of 1 s) and the superior level (29 candles of 5 s)
    as scaled_sequence, open, high, low, close and average scaled to the window, volume and delta as shares of
    the volume of the window; no spans, no order flow, no time of day. atr and thr are copied only to evaluate,
    they are no input.

    usage: atr_free_dataset.py BENTO_DIR RUN4_DIR FOOTPRINT_DIR OUT_DIR [DAYS]
    e.g.   uv run python -I analysis/atr_free_dataset.py ../data/bento ../data/hephaistos/pyramid_1s_v2 \
               ../data/hephaistos/footprint_1s ../data/hephaistos/atr_free_1s
    writes OUT_DIR/<file>_atrfree.npz, skips days already written
"""
import argparse
import time
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from plutos import marketdata
from plutos.chart import Chart, RollingChart
from plutos.hephaistos.pyramid import scaled_sequence

WINDOWS = dict(short=(1, 29), long=(5, 29))     # the rolling windows of run 4 on 1 s candles
READY = 3600                                    # run 4 took examples once its hour window of 3600 candles was full
PROFILES = dict(profile='hour', short_profile='short', long_profile='long')     # name here = name in the footprint
COPY = ['label', 'phase', 'atr', 'thr']         # from the data set of run 4


def build_day(args) -> tuple[str, int, float]:
    run4_file, bento_dir, footprint_dir, out_dir = args
    start = time.time()
    run4 = np.load(run4_file)
    footprint = np.load(footprint_dir / run4_file.name.replace('_pyramid', '_footprint'))
    if not np.array_equal(footprint['index'], run4['index']):
        raise ValueError(f"{run4_file.name}: the examples of the footprint differ from run 4")
    wanted = set(run4['index'].tolist())
    chart = Chart(1)
    levels = {name: RollingChart(*size) for name, size in WINDOWS.items()}
    for rolling in levels.values():
        rolling.attach_to(chart)
    finished, index, rows = 0, [], {name: [] for name in levels}

    def collect(candle, _):         # registered after the rolling charts: they already hold the candle
        nonlocal finished
        finished += 1
        if candle.index in wanted and finished >= READY:
            index.append(candle.index)
            for name, rolling in levels.items():
                rows[name].append(scaled_sequence(rolling))
    chart.register_callback(collect)
    for sample in marketdata.from_file(bento_dir / run4_file.name.replace('_pyramid.npz', '_tbbo.dbn')):
        chart.append(sample)

    if not np.array_equal(index, run4['index']):
        raise ValueError(f"{run4_file.name}: the examples differ from run 4 ({len(index)} / {len(run4['index'])})")
    data = {'index': np.array(index)}
    data.update({name: np.array(r, dtype=np.float32) for name, r in rows.items()})
    data.update({name: footprint[key] for name, key in PROFILES.items()})
    data.update({key: run4[key] for key in COPY})
    np.savez_compressed(out_dir / run4_file.name.replace('_pyramid', '_atrfree'), **data)
    return run4_file.name[6:16], len(index), time.time() - start


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('bento', type=Path)
    ap.add_argument('run4_dir', type=Path)
    ap.add_argument('footprint_dir', type=Path)
    ap.add_argument('out_dir', type=Path)
    ap.add_argument('days', type=int, nargs='?', help='only the first days (a test)')
    a = ap.parse_args()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(a.run4_dir.glob('*_pyramid.npz'))
    if a.days:
        files = files[:a.days]
    todo = [(f, a.bento, a.footprint_dir, a.out_dir) for f in files
            if not (a.out_dir / f.name.replace('_pyramid', '_atrfree')).exists()]
    print(f'{len(files)} days, {len(todo)} to build', flush=True)
    with Pool(4) as pool:
        for day, n, seconds in pool.imap_unordered(build_day, todo):
            print(f'{day}: {n} examples, {seconds:.0f} s', flush=True)
