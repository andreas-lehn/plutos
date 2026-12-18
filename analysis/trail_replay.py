""" replay the stop trailing of the existing trades with different minimum distances

usage: trail_replay.py CHART_DIR close|extreme

CHART_DIR contains chart files of 'hephaistos sim'. The entries stay the same, only the
trailing is replayed. The min distance is measured from the close or from the extreme
(high for short, low for long) of the candle. Note: the trailing logic is a copy of an
earlier state of PositionManager.trail_stop_loss.
"""
import sys, glob
import pandas as pd
from plutos.estimate import estimate_trades

DELAY, FACTOR = 3, 0.5
REF = sys.argv[2]

def replay(c, n, side, stop, min_dist):
    """ n = signal candle, returns (result in ticks, exit candle, reason) """
    entry = c.open[n + 1]
    k = 0
    for i in range(n + 1, len(c)):
        k += 1
        hit = c.high[i] > stop if side < 0 else c.low[i] < stop
        if hit:
            return (entry - stop) * side * -1 if side < 0 else (stop - entry), i, 'stop'
        if c.locked[i] or i == len(c) - 2:
            return (c.open[i + 1] - entry) * side, i, 'lock'
        cands = [c.swing_high[i] if side < 0 else c.swing_low[i]]
        if k >= DELAY:
            ext = c.high[i] if side < 0 else c.low[i]
            cands.append(round(FACTOR * ext + (1 - FACTOR) * stop))
        for x in cands:
            d = min_dist(c, i, n)
            ref_s = c.high[i] if REF == 'extreme' else c.close[i]
            ref_l = c.low[i] if REF == 'extreme' else c.close[i]
            if side < 0 and c.close[i] < x < stop and x >= ref_s + d: stop = x
            if side > 0 and stop < x < c.close[i] and x <= ref_l - d: stop = x
    return 0, len(c), 'end'

def atr(c, n): return (c.high - c.low)[n - 8:n + 1].mean()

variants = {
    'aktuell':            lambda c, i, n: 0 if REF == 'extreme' else 1,
    '0.5 atr':            lambda c, i, n: 0.5 * atr(c, n),
    '1 atr':              lambda c, i, n: 1 * atr(c, n),
    '1.5 atr':            lambda c, i, n: 1.5 * atr(c, n),
    '2 atr':              lambda c, i, n: 2 * atr(c, n),
}
rows = []
for f in sorted(glob.glob(sys.argv[1] + '/*.csv')):
    c = pd.read_csv(f)
    for t in estimate_trades(c).itertuples():
        n = t.open_time - 1
        side = 1 if t.size > 0 else -1
        r = {'trade': f"{f.split('_')[-2][5:]}/{n}", 'init': int(abs(c.close[n] - c.stop_loss[n])), 'atr': round(atr(c, n))}
        for name, fn in variants.items():
            res, ex, why = replay(c, n, side, c.stop_loss[n], fn)
            r[name] = f"{int(res):4d} {why[0]}{ex - n:3d}"
            r[name + '_v'] = res
        rows.append(r)
df = pd.DataFrame(rows)
print(df[['trade', 'init', 'atr'] + list(variants)].to_string(index=False))
print('brutto   ', '  '.join(f"{k}: {int(df[k + '_v'].sum())}" for k in variants))
