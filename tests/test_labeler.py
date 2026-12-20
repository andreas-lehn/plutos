#
# Test trade results of the labeler
#

from types import SimpleNamespace

import pytest

from plutos.kairos import config
from plutos.hephaistos.labeler import trade_results


SIZE = 12      # candle size in seconds
NOON = 5700    # candle index of 12:00 Chicago time (index 0 = 17:00)
LOCK = (4600, 4800)   # trading lock for the tests: 08:20 - 09:00


def candle(i, low=100, high=110, open=105, close=105, swing_low=95, swing_high=115,
           swing_low_age=2, swing_high_age=2, atr=10, index=None):
    """ a minimal candle with only the attributes the labeler and the position manager read """
    return SimpleNamespace(
        low=low, high=high, open=open, close=close,
        swing_low=swing_low, swing_high=swing_high,
        swing_low_age=swing_low_age, swing_high_age=swing_high_age,
        atr=atr, index=NOON + i if index is None else index, size=SIZE,
    )


@pytest.fixture(autouse=True)
def fixed_config(monkeypatch):
    """ make tests independent of the current tuning in config.py """
    monkeypatch.setattr(config, 'MAX_RISK_ATR', 4.8)
    monkeypatch.setattr(config, 'MIN_SWING_DISTANCE_ATR', 0)
    monkeypatch.setattr(config, 'MAX_SWING_AGE', 5)
    monkeypatch.setattr(config, 'TRAILING_STOP_ATR', 100)   # trailing stop far away: off
    monkeypatch.setattr(config, 'SWING_STOP_BUFFER_ATR', 0)
    monkeypatch.setattr(config, 'TRADING_LOCKS', [LOCK])


def test_long_stopped_out():
    candles = [candle(0, swing_high_age=9),     # long possible: stop 95, short blocked (old swing)
               candle(1, open=106),             # entry at open 106
               candle(2, low=90),               # stopped out at 95
               candle(3)]
    trade_results(candles)
    assert candles[0].risk_long == 105 - 95                    # from the close to the initial stop
    assert candles[0].result_long == 95 - 106
    assert (candles[0].risk_short, candles[0].result_short) == (None, None)
    assert (candles[0].pre_long, candles[0].pre_short) == (True, False)


def test_short_stopped_out():
    candles = [candle(0, swing_low_age=9),      # short possible: stop 115
               candle(1, open=104),             # entry at open 104
               candle(2, high=120),             # stopped out at 115
               candle(3)]
    trade_results(candles)
    assert candles[0].risk_short == 115 - 105
    assert candles[0].result_short == 104 - 115
    assert (candles[0].risk_long, candles[0].result_long) == (None, None)
    assert (candles[0].pre_long, candles[0].pre_short) == (False, True)


def test_profit_after_trailing():
    candles = [candle(0, swing_high_age=9),                                  # long, stop 95
               candle(1, open=106, low=110, high=130, close=128, swing_low=108),  # stop follows swing low 108
               candle(2, low=107, high=129, close=110),                     # stopped out at 108
               candle(3)]
    trade_results(candles)
    assert candles[0].result_long == 108 - 106


def test_trade_goes_on_within_trading_lock():
    first = LOCK[0]
    candles = [candle(0, swing_high_age=9, index=first - 2),   # entry before the lock
               candle(1, open=106, index=first - 1),
               candle(2, index=first),                         # lock starts: position goes on
               candle(3, low=90, index=first + 1),             # stopped out within the lock at 95
               candle(4, index=first + 2)]
    trade_results(candles)
    assert candles[0].result_long == 95 - 106
    assert candles[2].result_long is None                      # but no new entry while locked
    assert (candles[2].pre_long, candles[2].pre_short) == (False, False)


def test_no_result_if_swing_too_old():
    candles = [candle(0, swing_low_age=6, swing_high_age=6), candle(1), candle(2), candle(3)]
    trade_results(candles)
    assert (candles[0].result_long, candles[0].result_short) == (None, None)
    assert (candles[0].pre_long, candles[0].pre_short) == (False, False)


def test_no_result_if_risk_too_big():
    candles = [candle(0, low=100, close=150, high=150, swing_low=100, swing_high_age=9),
               candle(1), candle(2), candle(3)]
    trade_results(candles)
    assert candles[0].result_long is None
    assert candles[0].pre_long is False


def test_no_result_if_trade_not_finished():
    candles = [candle(0, swing_high_age=9), candle(1), candle(2), candle(3)]
    trade_results(candles)
    assert candles[0].result_long is None
    assert candles[0].pre_long is True                         # entry possible, only the result is unknown


def test_no_entry_at_last_candle():
    candles = [candle(0), candle(1)]
    trade_results(candles)
    assert (candles[1].pre_long, candles[1].pre_short) == (False, False)
    assert (candles[0].pre_long, candles[0].pre_short) == (True, True)


def test_candles_are_not_modified_by_position_manager():
    candles = [candle(0, swing_high_age=9), candle(1, open=106), candle(2, low=90), candle(3)]
    for c in candles:
        c.contracts, c.stop_loss, c.entry, c.exit = 7, 77, 'x', 'y'
    trade_results(candles)
    assert all((c.contracts, c.stop_loss, c.entry, c.exit) == (7, 77, 'x', 'y') for c in candles)
