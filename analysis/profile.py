""" volume profile characteristics of every candle and side (past data only)

usage: profile.py DBN PREV_DBN|- OUT_CSV

sess_*: profile of the current session up to and including candle n
prev_*: complete profile of the previous session (fixed for the whole day)

Nodes (HVN) are found like in visu.py: smoothed profile, scipy find_peaks with
distance 5 and prominence 5% of the maximum.
"""
import sys, csv
from pathlib import Path
import numpy as np
from scipy.signal import find_peaks

from plutos.chart import Chart, MarketModel
from plutos.hephaistos import config

SMOOTH = 8          # half width of smoothing window in ticks
NO_NODE = 50.0      # distance (in ATR) if there is no node in that direction


def build(dbn):
    chart = Chart(candle_size=config.CANDLE_SIZE)
    model = MarketModel()
    model.charts.append(chart)
    model.simulate_file(Path(dbn))
    return list(chart)


def smooth(vol):
    k = np.ones(2 * SMOOTH + 1) / (2 * SMOOTH + 1)
    return np.convolve(vol, k, mode='same')


def nodes(sm):
    if sm.max() <= 0:
        return np.array([], dtype=int)
    peaks, _ = find_peaks(sm, distance=5, prominence=sm.max() * 0.05)
    return peaks


def characteristics(vol, sm, peaks, base, price, side, atr, prefix):
    """ all values in trading direction, distances in ATR """
    i = int(price - base)
    total = vol.sum()
    out = {}
    if total <= 0 or not 0 <= i < len(vol):
        return {f'{prefix}_{k}': np.nan for k in ['poc', 'behind', 'density', 'room', 'support']}
    poc = int(np.argmax(sm))
    below, above = vol[:i].sum() / total, vol[i + 1:].sum() / total
    above_peaks, below_peaks = peaks[peaks > i], peaks[peaks < i]
    up = (above_peaks.min() - i) / atr if len(above_peaks) else NO_NODE
    down = (i - below_peaks.max()) / atr if len(below_peaks) else NO_NODE
    out[f'{prefix}_poc'] = (i - poc) * side / atr
    out[f'{prefix}_behind'] = below if side > 0 else above
    out[f'{prefix}_density'] = sm[i] / sm.max()
    out[f'{prefix}_room'] = up if side > 0 else down
    out[f'{prefix}_support'] = down if side > 0 else up
    return out


def main(dbn, prev_dbn, out):
    cs = build(dbn)
    lo = min(c.low for c in cs) - 200
    hi = max(c.high for c in cs) + 200

    prev = None
    if prev_dbn != '-':
        pcs = build(prev_dbn)
        lo = min(lo, min(c.low for c in pcs) - 200)
        hi = max(hi, max(c.high for c in pcs) + 200)
        prev = np.zeros(hi - lo + 1)
        for c in pcs:
            for p, v in c.volumes:
                prev[p - lo] += v
        prev_sm = smooth(prev)
        prev_peaks = nodes(prev_sm)

    vol = np.zeros(hi - lo + 1)
    rows = []
    for n, c in enumerate(cs):
        for p, v in c.volumes:
            vol[p - lo] += v
        if n < 120:
            continue
        sm = smooth(vol)
        peaks = nodes(sm)
        atr = max(c.atr, 1)
        for side in (1, -1):
            r = dict(index=n, side=side)
            r.update(characteristics(vol, sm, peaks, lo, c.close, side, atr, 'sess'))
            if prev is not None:
                r.update(characteristics(prev, prev_sm, prev_peaks, lo, c.close, side, atr, 'prev'))
            rows.append(r)

    fields = ['index', 'side'] + [f'{p}_{k}' for p in ['sess', 'prev'] for k in ['poc', 'behind', 'density', 'room', 'support']]
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(x, 3) if isinstance(x, float) else x) for k, x in r.items()})


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
