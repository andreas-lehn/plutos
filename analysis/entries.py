""" simulate every possible entry of a day with the real PositionManager

usage: entries.py DBN OUT_CSV

For every candle n outside the trading lock and for each side, the entry conditions
of PositionManager.try_entry are checked (without the model probability).
If an entry is possible, the trade is played with PositionManager.on_candle
until it is left. Prices as in 'plutos estimate':
entry at the open of candle n+1, stop out at the active stop, lock exit at the next open.
"""
import sys, csv
from pathlib import Path

from plutos.chart import Chart, MarketModel
from plutos.hephaistos import config
from plutos.hephaistos.core import PositionManager


class ChartView:
    """ the candles up to and including candle n, as the position manager sees them at candle n """
    def __init__(self, candles, n):
        self.candles, self.n = candles, n

    def __len__(self):
        return self.n + 1

    def __getitem__(self, k):
        assert k < 0
        return self.candles[self.n + 1 + k]


def play(candles, n, side, stop_loss, min_distance):
    """ play a trade entered at candle n; returns (result, exit candle, reason) or None at end of data """
    pm = PositionManager()
    pm.contracts, pm.stop_loss, pm.min_distance = side, stop_loss, min_distance
    entry = candles[n + 1].open
    for i in range(n + 1, len(candles) - 1):
        c = candles[i]
        active_stop = pm.stop_loss
        pm.on_candle(c, None)
        if c.exit:
            if c.locked:
                return (candles[i + 1].open - entry) * side, i, 'lock'
            return (active_stop - entry) * side, i, 'stop'
    return None


def main(dbn: str, out: str):
    chart = Chart(candle_size=config.CANDLE_SIZE)
    model = MarketModel()
    model.charts.append(chart)
    model.simulate_file(Path(dbn))
    candles = list(chart)

    rows = []
    for n in range(10, len(candles) - 2):
        c = candles[n]
        if PositionManager.is_trading_locked(c):
            continue
        view = ChartView(candles, n)
        for side in (1, -1):
            age = c.swing_low_age if side > 0 else c.swing_high_age
            if age > config.MAX_SWING_AGE:
                continue
            stop = PositionManager.initial_stop_loss(side, c, view)
            risk = (c.close - stop) * side
            if not 0 < risk < config.RISK:
                continue
            min_distance = round(config.TRAIL_MIN_DISTANCE_ATR * c.atr)
            r = play(candles, n, side, stop, min_distance)
            if r is None:
                continue
            result, exit_index, reason = r
            rows.append(dict(index=n, side=side, seconds=n * c.size, atr=round(c.atr, 1), risk=risk,
                             age=age, result=result, exit_index=exit_index, duration=exit_index - n,
                             reason=reason))

    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['index', 'side', 'seconds', 'atr', 'risk', 'age', 'result',
                                          'exit_index', 'duration', 'reason'])
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
