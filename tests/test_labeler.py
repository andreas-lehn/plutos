#
# Test trade results of the labeler
#

from types import SimpleNamespace

import pytest

from plutos.kairos import config
from plutos.hephaistos import config as hephaistos_config
from plutos.hephaistos.labeler import is_target, label, trade_results


SIZE = 12      # candle size in seconds
NOON = 5700    # candle index of 12:00 Chicago time (index 0 = 17:00)
LOCK = (4600, 4800)   # trading lock for the tests: 08:20 - 09:00


def candle(i, low=100, high=110, open=105, close=105, swing_low=95, swing_high=115,
           swing_low_age=2, swing_high_age=2, atr=10, index=None, value_area_width=200):
    """ a minimal candle with only the attributes the labeler and the position manager read """
    return SimpleNamespace(
        low=low, high=high, open=open, close=close,
        swing_low=swing_low, swing_high=swing_high,
        swing_low_age=swing_low_age, swing_high_age=swing_high_age,
        atr=atr, index=NOON + i if index is None else index, size=SIZE,
        value_area_width=value_area_width,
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
    monkeypatch.setattr(config, 'MIN_VALUE_AREA_WIDTH', 200)
    monkeypatch.setattr(hephaistos_config, 'MIN_PROFIT_RISK_RATIO', 1.0)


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


def test_long_between_two_ticks():
    """ close and open between two ticks: a buy rounds up, the risk gets bigger, the result smaller """
    candles = [candle(0, close=104.2, swing_high_age=9),   # long possible: stop 95, entry price 105
               candle(1, open=105.4),                       # entry at 106
               candle(2, low=90),                           # stopped out at 95
               candle(3)]
    trade_results(candles)
    assert (candles[0].risk_long, candles[0].result_long) == (105 - 95, 95 - 106)
    assert isinstance(candles[0].risk_long, int) and isinstance(candles[0].result_long, int)


def test_short_between_two_ticks():
    """ close and open between two ticks: a sell rounds down, the risk gets bigger, the result smaller """
    candles = [candle(0, close=105.8, swing_low_age=9),    # short possible: stop 115, entry price 105
               candle(1, open=104.6),                       # entry at 104
               candle(2, high=120),                         # stopped out at 115
               candle(3)]
    trade_results(candles)
    assert (candles[0].risk_short, candles[0].result_short) == (115 - 105, 104 - 115)
    assert isinstance(candles[0].risk_short, int) and isinstance(candles[0].result_short, int)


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


@pytest.mark.parametrize('result, risk, target', [
    (11,   10, True),
    (10,   10, False),     # exactly the risk is not enough
    (-11,  10, False),
    (None, 10, False),     # trade not finished
])
def test_is_target(result, risk, target):
    assert is_target(result, risk) is target


def test_is_target_uses_the_configured_ratio(monkeypatch):
    monkeypatch.setattr(hephaistos_config, 'MIN_PROFIT_RISK_RATIO', 2.0)
    assert is_target(20, 10) is False
    assert is_target(21, 10) is True


@pytest.mark.parametrize('swing_low, target', [(116, False), (117, True)])
def test_label_long(swing_low, target):
    """ risk 10, entry at 106: the stop has to be trailed beyond 116 """
    candles = [candle(0, swing_high_age=9),
               candle(1, open=106, low=118, high=130, close=128, swing_low=swing_low),
               candle(2, low=107, high=129, close=110),        # stopped out at the swing low
               candle(3, swing_low_age=9, swing_high_age=9)]
    label(candles)
    assert candles[0].target_long is target
    assert candles[0].target_short is False


@pytest.mark.parametrize('swing_high, target', [(94, False), (93, True)])
def test_label_short(swing_high, target):
    """ risk 10, entry at 104: the stop has to be trailed below 94 """
    candles = [candle(0, swing_low_age=9),
               candle(1, open=104, low=80, high=92, close=82, swing_high=swing_high),
               candle(2, low=81, high=103, close=100),         # stopped out at the swing high
               candle(3, swing_low_age=9, swing_high_age=9)]
    label(candles)
    assert candles[0].target_short is target
    assert candles[0].target_long is False


def test_no_entry_in_a_sideways_market():
    candles = [candle(0, value_area_width=199),     # sideways: no entry
               candle(1),                           # entry possible, the trade goes on in a sideways market
               candle(2, value_area_width=100),
               candle(3, low=90),                   # stopped out at 95
               candle(4)]
    trade_results(candles)
    assert (candles[0].pre_long, candles[0].pre_short) == (False, False)
    assert candles[0].result_long is None
    assert (candles[1].pre_long, candles[1].result_long) == (True, 95 - 105)
