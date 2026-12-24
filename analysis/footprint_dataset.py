""" Data set of the footprint model: the volume profiles of run 4 without scale, and nothing else (N043).

    Examples and labels are those of run 4 (N041), read from its data set: the same candles, the same mid price label.
    Only the input changes: the volume profiles of the last hour, of the short level (29 candles of 1 s) and of the
    superior level (29 candles of 5 s) as scaled_profile_bins, centered on the close of the candle; no candles,
    no spans, no order flow, no time of day. The charts are built from the TBBO files as in live trading,
    with the rolling windows of run 4. atr and thr are copied only to evaluate, they are no input.

    usage: footprint_dataset.py BENTO_DIR RUN4_DIR OUT_DIR [DAYS] [--bins BINS]
    e.g.   uv run python -I analysis/footprint_dataset.py ../data/bento ../data/hephaistos/pyramid_1s_v2 \
               ../data/hephaistos/footprint_1s
    writes OUT_DIR/<file>_footprint.npz, skips days already written
"""
import argparse
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from plutos import marketdata
from plutos.chart import Chart
from plutos.hephaistos.pyramid import Pyramid, scaled_profile_bins

BINS = 31
WINDOWS = dict(short=(1, 29), long=(5, 29), hour=(1, 3600))    # the rolling windows of run 4 on 1 s candles
PROFILES = ['hour', 'short', 'long']                           # in this order the inputs of the model
COPY = ['label', 'phase', 'atr', 'thr']                        # from the data set of run 4


def footprint(pyramid: Pyramid, close: int, bins: int) -> list[np.ndarray]:
    """ the profiles of the windows without scale, centered on the close """
    return [scaled_profile_bins(getattr(pyramid, window).volumes, close, bins) for window in PROFILES]


def build_day(args) -> tuple[str, int]:
    run4_file, bento_dir, out_dir, bins = args
    run4 = np.load(run4_file)
    wanted = set(run4['index'].tolist())
    chart = Chart(1)
    pyramid = Pyramid(chart, **WINDOWS)
    index, profiles = [], []

    def collect(candle, _):         # registered after the pyramid: it already holds the candle
        if candle.index in wanted and pyramid.is_ready:
            index.append(candle.index)
            profiles.append(footprint(pyramid, candle.close, bins))
    chart.register_callback(collect)
    for sample in marketdata.from_file(bento_dir / run4_file.name.replace('_pyramid.npz', '_tbbo.dbn')):
        chart.append(sample)

    if not np.array_equal(index, run4['index']):
        raise ValueError(f"{run4_file.name}: the examples differ from run 4 ({len(index)} / {len(run4['index'])})")
    data = {'index': np.array(index)}
    data.update({name: np.array([p[i] for p in profiles], dtype=np.float32) for i, name in enumerate(PROFILES)})
    data.update({key: run4[key] for key in COPY})
    np.savez_compressed(out_dir / run4_file.name.replace('_pyramid', '_footprint'), **data)
    return run4_file.name[6:16], len(index)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('bento', type=Path)
    ap.add_argument('run4_dir', type=Path)
    ap.add_argument('out_dir', type=Path)
    ap.add_argument('days', type=int, nargs='?', help='only the first days (a test)')
    ap.add_argument('--bins', type=int, default=BINS, help='bins of each profile, odd')
    a = ap.parse_args()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(a.run4_dir.glob('*_pyramid.npz'))
    if a.days:
        files = files[:a.days]
    todo = [(f, a.bento, a.out_dir, a.bins) for f in files
            if not (a.out_dir / f.name.replace('_pyramid', '_footprint')).exists()]
    print(f'{len(files)} days, {len(todo)} to build', flush=True)
    with Pool(4) as pool:
        for day, n in pool.imap_unordered(build_day, todo):
            print(f'{day}: {n} examples', flush=True)
