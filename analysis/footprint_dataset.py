""" Data set of the footprint model: the volume profiles of run 4 without scale, and nothing else (N043).

    Examples and labels are read from EXAMPLES_DIR, one file per day <contract>_<date>_<name>.npz with index, label,
    phase, atr and thr, e.g. the data set of run 4 (N041): the same candles, the same mid price label.
    Only the input changes: the volume profiles of the last hour, of the short level (29 candles) and of the
    superior level (29 rolling candles of 5 candles) as scaled_profile_bins, centered on the close of the candle;
    no candles, no spans, no order flow, no time of day. The charts are built from the TBBO files as in live trading,
    with the rolling windows of run 4. atr and thr are copied only to evaluate, they are no input.

    usage: footprint_dataset.py BENTO_DIR EXAMPLES_DIR OUT_DIR [DAYS] [--bins BINS] [--size SECONDS]
    e.g.   uv run python -I analysis/footprint_dataset.py ../data/bento ../data/hephaistos/pyramid_1s_v2 \
               ../data/hephaistos/footprint_1s
    writes OUT_DIR/<contract>_<date>_footprint.npz, skips days already written
"""
import argparse
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from plutos import marketdata
from plutos.chart import Chart
from plutos.hephaistos.pyramid import Pyramid, scaled_profile_bins

BINS = 31
SIZE = 1                                                       # seconds of a candle: run 4 on 1 s candles
HOUR = 3600                                                    # seconds of the volume profile of the last hour
PROFILES = ['hour', 'short', 'long']                           # in this order the inputs of the model
COPY = ['label', 'phase', 'atr', 'thr']                        # from the data set of the examples


def windows(size: int) -> dict[str, tuple[int, int]]:
    """ the rolling windows of run 4 on candles of size seconds: the short and the long level in candles, the hour in time """
    if HOUR % size:
        raise ValueError(f"windows(): an hour is no whole number of candles of {size} s")
    return dict(short=(1, 29), long=(5, 29), hour=(1, HOUR // size))


def stem(path: Path) -> str:
    """ <contract>_<date> of a file of the data sets """
    return '_'.join(path.name.split('_')[:2])


def footprint(pyramid: Pyramid, close: int, bins: int) -> list[np.ndarray]:
    """ the profiles of the windows without scale, centered on the close """
    return [scaled_profile_bins(getattr(pyramid, window).volumes, close, bins) for window in PROFILES]


def build_day(args) -> tuple[str, int]:
    examples_file, bento_dir, out_dir, bins, size = args
    examples = np.load(examples_file)
    wanted = set(examples['index'].tolist())
    chart = Chart(size)
    pyramid = Pyramid(chart, **windows(size))
    index, profiles = [], []

    def collect(candle, _):         # registered after the pyramid: it already holds the candle
        if candle.index in wanted and pyramid.is_ready:
            index.append(candle.index)
            profiles.append(footprint(pyramid, candle.close, bins))
    chart.register_callback(collect)
    for sample in marketdata.from_file(bento_dir / f'{stem(examples_file)}_tbbo.dbn'):
        chart.append(sample)

    if not np.array_equal(index, examples['index']):
        raise ValueError(f"{examples_file.name}: the examples differ ({len(index)} / {len(examples['index'])})")
    data = {'index': np.array(index)}
    data.update({name: np.array([p[i] for p in profiles], dtype=np.float32) for i, name in enumerate(PROFILES)})
    data.update({key: examples[key] for key in COPY})
    np.savez_compressed(out_dir / f'{stem(examples_file)}_footprint.npz', **data)
    return stem(examples_file).split('_')[1], len(index)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('bento', type=Path)
    ap.add_argument('examples_dir', type=Path)
    ap.add_argument('out_dir', type=Path)
    ap.add_argument('days', type=int, nargs='?', help='only the first days (a test)')
    ap.add_argument('--bins', type=int, default=BINS, help='bins of each profile, odd')
    ap.add_argument('--size', type=int, default=SIZE, help='seconds of a candle')
    a = ap.parse_args()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(a.examples_dir.glob('*.npz'))
    if a.days:
        files = files[:a.days]
    todo = [(f, a.bento, a.out_dir, a.bins, a.size) for f in files
            if not (a.out_dir / f'{stem(f)}_footprint.npz').exists()]
    print(f'{len(files)} days, {len(todo)} to build', flush=True)
    with Pool(4) as pool:
        for day, n in pool.imap_unordered(build_day, todo):
            print(f'{day}: {n} examples', flush=True)
