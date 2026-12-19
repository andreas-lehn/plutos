""" every possible entry played twice: current kairos (A) and with the full initial risk kept until the trade is in profit (B)

    Question: is a trade stopped out wrongly, because the trailing stop tightens the initial stop right after the entry?
    (relevant if the initial risk is bigger than TRAILING_STOP_ATR; check again if TRAILING_STOP_ATR is reduced)
    usage: early_stop.py DBN OUT_CSV """
import sys, csv
from pathlib import Path
from plutos.chart import MarketModel, Chart
from plutos.kairos import config
from plutos.kairos.core import PositionManager

class View:
    def __init__(self, candles, n): self.candles, self.n = candles, n
    def __len__(self): return self.n + 1
    def __getitem__(self, k): return self.candles[self.n + 1 + k]

class KeepRisk(PositionManager):
    """ trailing distance = max(TRAILING_STOP_ATR, initial risk - gain), gain = low above entry close (long) """
    def trail_stop_loss(self, candle):
        side = self.contracts
        gain = max(0, (candle.low - self.c0) if side > 0 else (self.c0 - candle.high))
        d = max(self.trailing_distance, self.risk - gain)
        if side > 0:
            self.move_stop_loss(candle.swing_low - self.swing_buffer, candle)
            self.move_stop_loss(candle.low - d, candle)
        else:
            self.move_stop_loss(candle.swing_high + self.swing_buffer, candle)
            self.move_stop_loss(candle.high + d, candle)

def play(cls, candles, n, side, stop):
    c = candles[n]
    pm = cls(); pm.enter(side, stop, c.atr); pm.c0 = c.close; pm.risk = (c.close - stop) * side
    entry = candles[n + 1].open
    for i in range(n + 1, len(candles) - 1):
        x = candles[i]; active = pm.stop_loss; x.signal = 0
        pm.on_candle(x, None)
        if x.exit:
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
        a, b = play(PositionManager, candles, n, side, stop), play(KeepRisk, candles, n, side, stop)
        if a and b:
            rows.append(dict(index=n, side=side, risk_atr=(c.close - stop) * side / c.atr,
                             res_a=a[0], exit_a=a[1], res_b=b[0], exit_b=b[1]))
with open(sys.argv[2], 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
