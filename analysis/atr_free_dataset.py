""" Data set of the ATR-free model: the candles and the volume profiles of run 4, both without scale.

    Examples and labels are read from EXAMPLES_DIR, one file per day <contract>_<date>_<name>.npz with index, label,
    phase, atr and thr, e.g. the data set of run 4 (N041): the same candles, the same mid price label.
    The volume profiles without scale are those of the footprint model (N044), read from its data set, so that
    against the footprint model only the candles are new. The candles are built from the TBBO files as in live trading,
    with the rolling windows of run 4: the short level (29 candles) and the superior level (29 rolling candles
    of 5 candles) as scaled_sequence, open, high, low, close and average scaled to the window, volume and delta
    as shares of the volume of the window; no spans, no order flow, no time of day. atr and thr are copied only
    to evaluate, they are no input.

    usage: atr_free_dataset.py BENTO_DIR EXAMPLES_DIR FOOTPRINT_DIR OUT_DIR [DAYS] [--size SECONDS]
    e.g.   uv run python -I analysis/atr_free_dataset.py ../data/bento ../data/hephaistos/pyramid_1s_v2 \
               ../data/hephaistos/footprint_1s ../data/hephaistos/atr_free_1s
    writes OUT_DIR/<contract>_<date>_atrfree.npz, skips days already written
"""
import argparse
import time
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from plutos import marketdata
from plutos.chart import Chart, RollingChart
from plutos.hephaistos.pyramid import scaled_sequence

WINDOWS = dict(short=(1, 29), long=(5, 29))     # the rolling windows of run 4 in candles
SIZE = 1                                        # seconds of a candle: run 4 on 1 s candles
HOUR = 3600                                     # run 4 took examples once its window of the last hour was full
PROFILES = dict(profile='hour', short_profile='short', long_profile='long')     # name here = name in the footprint
COPY = ['label', 'phase', 'atr', 'thr']         # from the data set of the examples


def ready(size: int) -> int:
    """ the candles of size seconds in the window of the last hour """
    if HOUR % size:
        raise ValueError(f"ready(): an hour is no whole number of candles of {size} s")
    return HOUR // size


def stem(path: Path) -> str:
    """ <contract>_<date> of a file of the data sets """
    return '_'.join(path.name.split('_')[:2])


def build_day(args) -> tuple[str, int, float]:
    examples_file, bento_dir, footprint_dir, out_dir, size = args
    start = time.time()
    examples = np.load(examples_file)
    footprint = np.load(footprint_dir / f'{stem(examples_file)}_footprint.npz')
    if not np.array_equal(footprint['index'], examples['index']):
        raise ValueError(f"{examples_file.name}: the examples of the footprint differ")
    wanted = set(examples['index'].tolist())
    candles_ready = ready(size)
    chart = Chart(size)
    levels = {name: RollingChart(*size) for name, size in WINDOWS.items()}
    for rolling in levels.values():
        rolling.attach_to(chart)
    finished, index, rows = 0, [], {name: [] for name in levels}

    def collect(candle, _):         # registered after the rolling charts: they already hold the candle
        nonlocal finished
        finished += 1
        if candle.index in wanted and finished >= candles_ready:
            index.append(candle.index)
            for name, rolling in levels.items():
                rows[name].append(scaled_sequence(rolling))
    chart.register_callback(collect)
    for sample in marketdata.from_file(bento_dir / f'{stem(examples_file)}_tbbo.dbn'):
        chart.append(sample)

    if not np.array_equal(index, examples['index']):
        raise ValueError(f"{examples_file.name}: the examples differ ({len(index)} / {len(examples['index'])})")
    data = {'index': np.array(index)}
    data.update({name: np.array(r, dtype=np.float32) for name, r in rows.items()})
    data.update({name: footprint[key] for name, key in PROFILES.items()})
    data.update({key: examples[key] for key in COPY})
    np.savez_compressed(out_dir / f'{stem(examples_file)}_atrfree.npz', **data)
    return stem(examples_file).split('_')[1], len(index), time.time() - start


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('bento', type=Path)
    ap.add_argument('examples_dir', type=Path)
    ap.add_argument('footprint_dir', type=Path)
    ap.add_argument('out_dir', type=Path)
    ap.add_argument('days', type=int, nargs='?', help='only the first days (a test)')
    ap.add_argument('--size', type=int, default=SIZE, help='seconds of a candle')
    a = ap.parse_args()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(a.examples_dir.glob('*.npz'))
    if a.days:
        files = files[:a.days]
    todo = [(f, a.bento, a.footprint_dir, a.out_dir, a.size) for f in files
            if not (a.out_dir / f'{stem(f)}_atrfree.npz').exists()]
    print(f'{len(files)} days, {len(todo)} to build', flush=True)
    with Pool(4) as pool:
        for day, n, seconds in pool.imap_unordered(build_day, todo):
            print(f'{day}: {n} examples, {seconds:.0f} s', flush=True)
