""" characteristics of every candle and side (past data only), signed in trading direction

usage: situation.py DBN OUT_CSV

All price based values are divided by the ATR of the candle and multiplied by the side,
so that positive values mean 'in trading direction' for long and short alike.
"""
import sys, csv
from pathlib import Path
import numpy as np

from plutos.chart import Chart, MarketModel
from plutos.hephaistos import config


def main(dbn: str, out: str):
    chart = Chart(candle_size=config.CANDLE_SIZE)
    model = MarketModel()
    model.charts.append(chart)
    model.simulate_file(Path(dbn))
    cs = list(chart)

    o = np.array([c.open for c in cs], dtype=float)
    h = np.array([c.high for c in cs], dtype=float)
    l = np.array([c.low for c in cs], dtype=float)
    cl = np.array([c.close for c in cs], dtype=float)
    v = np.array([c.volume for c in cs], dtype=float)
    ema = np.array([c.ema_slow for c in cs], dtype=float)
    atr = np.array([max(c.atr, 1) for c in cs], dtype=float)
    rng = h - l

    # swing history: current and previous swing low/high (identified by the candle of the extremum)
    sl_cur, sl_prev, sh_cur, sh_prev = [], [], [], []
    last_sl_id, last_sh_id, prev_sl, prev_sh, cur_sl, cur_sh = None, None, np.nan, np.nan, np.nan, np.nan
    for c in cs:
        sl_id = c.index - c.swing_low_age
        if sl_id != last_sl_id:
            prev_sl, cur_sl, last_sl_id = cur_sl, c.swing_low, sl_id
        sh_id = c.index - c.swing_high_age
        if sh_id != last_sh_id:
            prev_sh, cur_sh, last_sh_id = cur_sh, c.swing_high, sh_id
        sl_cur.append(cur_sl); sl_prev.append(prev_sl); sh_cur.append(cur_sh); sh_prev.append(prev_sh)
    sl_cur, sl_prev, sh_cur, sh_prev = map(np.array, (sl_cur, sl_prev, sh_cur, sh_prev))

    rows = []
    for n in range(120, len(cs)):
        a = atr[n]
        hi30, lo30 = h[n - 30:n].max(), l[n - 30:n].min()
        vol_rel = v[n] / max(v[n - 30:n].mean(), 1)
        squeeze = rng[n - 30:n].mean() / max(rng[n - 120:n].mean(), 1)   # < 1: calmer than before
        for side in (1, -1):
            if side > 0:
                own = (sl_cur[n] - sl_prev[n]) / a      # > 0: higher low
                other = (sh_cur[n] - sh_prev[n]) / a    # > 0: higher high
                range_pos = (cl[n] - lo30) / max(hi30 - lo30, 1)
                breakout = (cl[n] - hi30) / a
                close_in_candle = (cl[n] - l[n]) / max(rng[n], 1)
            else:
                own = (sh_prev[n] - sh_cur[n]) / a      # > 0: lower high
                other = (sl_prev[n] - sl_cur[n]) / a    # > 0: lower low
                range_pos = (hi30 - cl[n]) / max(hi30 - lo30, 1)
                breakout = (lo30 - cl[n]) / a
                close_in_candle = (h[n] - cl[n]) / max(rng[n], 1)
            rows.append(dict(
                index=n, side=side,
                mom5=(cl[n] - cl[n - 5]) * side / a,
                mom15=(cl[n] - cl[n - 15]) * side / a,
                mom50=(cl[n] - cl[n - 50]) * side / a,
                mom100=(cl[n] - cl[n - 100]) * side / a,
                ema_dist=(cl[n] - ema[n]) * side / a,
                ema_slope=(ema[n] - ema[n - 15]) * side / a,
                swing_own=own, swing_other=other,
                range_pos=range_pos, breakout=breakout,
                squeeze=squeeze, vol_rel=vol_rel,
                body=(cl[n] - o[n]) * side / a, close_in_candle=close_in_candle,
                atr=a,
            ))

    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(x, 3) if isinstance(x, float) else x) for k, x in r.items()})


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
