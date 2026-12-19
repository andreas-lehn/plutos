""" run 'hephaistos sim' and log for every signal candle why the position manager did (not) enter
    usage: signal_log.py [KEY=VALUE ...] DBN OUT_CHART OUT_LOG """
import sys, csv
from plutos.hephaistos import config
from plutos.kairos import config as kairos_config
from plutos.kairos.core import PositionManager
from plutos.hephaistos.cli import hephaistos

# optional config overrides: KEY=VALUE arguments before the positional ones
while '=' in sys.argv[1]:
    key, value = sys.argv.pop(1).split('=')
    setattr(kairos_config if hasattr(kairos_config, key) else config, key, float(value))

log = []
orig = PositionManager.on_candle

def on_candle(self, candle, chart):
    was_flat = self.is_flat
    orig(self, candle, chart)
    sl, ss = candle.p_long >= config.P_THRESHOLD_LONG, candle.p_short >= config.P_THRESHOLD_SHORT
    if not (sl or ss):
        return
    side = 'conflict' if sl and ss else ('long' if sl else 'short')
    age = risk = distance = None
    if side != 'conflict':
        c = 1 if side == 'long' else -1
        age = candle.swing_low_age if c > 0 else candle.swing_high_age
        stop = PositionManager.initial_stop_loss(c, candle, chart)
        risk = (candle.close - stop) * c
        distance = (candle.close - (candle.swing_low if c > 0 else candle.swing_high)) * c
    if candle.entry:                       reason = 'entry'
    elif not was_flat and not candle.exit: reason = 'in_position'
    elif candle.exit:                      reason = 'exit_candle'
    elif candle.locked:                    reason = 'locked'
    elif side == 'conflict':               reason = 'conflict'
    elif age > kairos_config.MAX_SWING_AGE:       reason = 'swing_age'
    elif distance < kairos_config.MIN_SWING_DISTANCE_ATR * candle.atr: reason = 'swing_too_close'
    elif risk > kairos_config.MAX_RISK_ATR * candle.atr: reason = 'risk_too_big'
    elif risk <= 0:                        reason = 'risk_zero'
    else:                                  reason = '???'
    log.append(dict(index=candle.index, side=side, p_long=round(candle.p_long, 3), p_short=round(candle.p_short, 3),
                    age=age, risk=risk, atr=round(candle.atr), reason=reason))

PositionManager.on_candle = on_candle
try:
    hephaistos(['sim', sys.argv[1], '-o', sys.argv[2]], standalone_mode=False)
finally:
    with open(sys.argv[3], 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['index', 'side', 'p_long', 'p_short', 'age', 'risk', 'atr', 'reason'])
        w.writeheader(); w.writerows(log)
