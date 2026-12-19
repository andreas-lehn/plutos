""" every possible entry (entry conditions of kairos, no model) played with the current position manager
    usage: kairos_entries.py DBN OUT_CSV
    with changed config: run_with.py TRAILING_STOP_ATR=2.0 analysis/kairos_entries.py DBN OUT_CSV """
import sys, csv
from pathlib import Path
from plutos.chart import MarketModel, Chart
from plutos.kairos import config
from plutos.kairos.core import PositionManager


class View:
    def __init__(self, candles, n): self.candles, self.n = candles, n
    def __len__(self): return self.n + 1
    def __getitem__(self, k): return self.candles[self.n + 1 + k]


def play(candles, n, side, stop, atr):
    pm = PositionManager(); pm.enter(side, stop, atr)
    entry = candles[n + 1].open
    for i in range(n + 1, len(candles) - 1):
        c = candles[i]; active = pm.stop_loss
        c.signal = 0
        pm.on_candle(c, None)
        if c.exit:
            return (active - entry) * side, i
    return None


chart = Chart(candle_size=config.CANDLE_SIZE)
model = MarketModel(); model.charts.append(chart); model.simulate_file(Path(sys.argv[1]))
candles = list(chart)
rows = []
for n in range(10, len(candles) - 2):
    c = candles[n]
    if PositionManager.is_trading_locked(c):
        continue
    for side in (1, -1):
        stop = PositionManager.entry_stop_loss(side, c, View(candles, n))
        if stop is None:
            continue
        r = play(candles, n, side, stop, c.atr)
        if r:
            rows.append(dict(index=n, side=side, result=r[0], exit_index=r[1], duration=r[1] - n))
with open(sys.argv[2], 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['index', 'side', 'result', 'exit_index', 'duration']); w.writeheader(); w.writerows(rows)
