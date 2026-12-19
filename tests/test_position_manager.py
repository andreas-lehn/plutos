#
# Test PositionManager
#

from types import SimpleNamespace

import pytest

from plutos.hephaistos import config as hephaistos_config
from plutos.kairos import config
from plutos.kairos.core import PositionManager


SIZE = 12  # candle size in seconds
CONFIG_TRADING_LOCKS = config.TRADING_LOCKS   # before the fixture replaces it


def candle(low=100, high=110, close=105, swing_low=95, swing_high=115, p_long=0.0, p_short=0.0,
           index=5700, swing_low_age=2, swing_high_age=2, atr=10):
    """ a minimal candle with only the attributes the position manager reads """
    return SimpleNamespace(
        low=low, high=high, close=close,
        swing_low=swing_low, swing_high=swing_high,
        swing_low_age=swing_low_age, swing_high_age=swing_high_age,
        p_long=p_long, p_short=p_short,
        index=index, size=SIZE, atr=atr,
    )


def feed(pm, c):
    """ process a single candle, the chart contains only this candle """
    pm.on_candle(c, [c])
    return c


@pytest.fixture
def pm():
    return PositionManager()


@pytest.fixture(autouse=True)
def fixed_config(monkeypatch):
    """ make tests independent of the current tuning in config.py """
    monkeypatch.setattr(hephaistos_config, 'P_THRESHOLD_LONG', 0.4)
    monkeypatch.setattr(hephaistos_config, 'P_THRESHOLD_SHORT', 0.4)
    monkeypatch.setattr(config, 'MAX_RISK_ATR', 2.0)
    monkeypatch.setattr(config, 'MAX_SWING_AGE', 5)
    monkeypatch.setattr(config, 'MIN_SWING_DISTANCE_ATR', 0)
    monkeypatch.setattr(config, 'STOP_LOSS_ADAPTION_DELAY', 3)
    monkeypatch.setattr(config, 'STOP_LOSS_ADAPTION_FACTOR', 0.5)
    monkeypatch.setattr(config, 'TRAIL_MIN_DISTANCE_ATR', 0)
    monkeypatch.setattr(config, 'SWING_STOP_BUFFER_ATR', 0)
    monkeypatch.setattr(config, 'TRADING_LOCKS', [(4600, 4800)])   # 08:20 - 09:00


def test_stays_flat_without_signal(pm):
    c = candle()
    pm.on_candle(c, [c])
    assert (c.contracts, c.stop_loss, c.entry, c.exit) == (0, None, False, False)


def test_enter_long_with_stop_at_swing_low(pm):
    c = candle(p_long=0.5)
    pm.on_candle(c, [c])
    assert (c.contracts, c.stop_loss, c.entry) == (1, 95, True)


def test_enter_short_with_stop_at_swing_high(pm):
    c = candle(p_short=0.5)
    pm.on_candle(c, [c])
    assert (c.contracts, c.stop_loss, c.entry) == (-1, 115, True)


def test_no_entry_if_swing_too_far_away(pm):
    c = candle(p_long=0.5, low=190, high=210, close=200, swing_low=200 - 48)
    pm.on_candle(c, [c])
    assert c.contracts == 0


@pytest.mark.parametrize('age, contracts', [(5, 1), (6, 0)])
def test_long_entry_only_if_swing_low_is_young(pm, age, contracts):
    c = candle(p_long=0.5, swing_low_age=age)
    pm.on_candle(c, [c])
    assert c.contracts == contracts


@pytest.mark.parametrize('age, contracts', [(5, -1), (6, 0)])
def test_short_entry_only_if_swing_high_is_young(pm, age, contracts):
    c = candle(p_short=0.5, swing_high_age=age)
    pm.on_candle(c, [c])
    assert c.contracts == contracts


def test_long_stop_at_lowest_low_since_swing_low(pm):
    """ the candles after the swing low went below it, but no new swing low is detected yet """
    after_swing = candle(low=93)
    c = candle(p_long=0.5, low=100, close=105, swing_low=95, swing_low_age=2)
    pm.on_candle(c, [after_swing, c])
    assert (c.contracts, c.stop_loss) == (1, 93)


def test_short_stop_at_wick_of_signal_candle(pm):
    """ the signal candle itself has a wick above the swing high """
    c = candle(p_short=0.5, high=120, close=105, swing_high=115, swing_high_age=2)
    pm.on_candle(c, [candle(), c])
    assert (c.contracts, c.stop_loss) == (-1, 120)


def test_stop_ignores_candles_before_swing(pm):
    """ only candles after the swing count, older ones are not looked at """
    before_swing = candle(high=200)
    c = candle(p_short=0.5, high=110, close=105, swing_high=115, swing_high_age=1)
    pm.on_candle(c, [before_swing, c])
    assert (c.contracts, c.stop_loss) == (-1, 115)


@pytest.mark.parametrize('close, contracts', [(104, 0), (105, 1), (106, 1)])
def test_long_entry_only_if_close_is_away_from_swing_low(pm, monkeypatch, close, contracts):
    monkeypatch.setattr(config, 'MIN_SWING_DISTANCE_ATR', 0.5)
    c = feed(pm, candle(p_long=0.5, close=close, low=close - 2, swing_low=95, atr=20))  # min distance 10
    assert c.contracts == contracts


@pytest.mark.parametrize('close, contracts', [(106, 0), (105, -1), (104, -1)])
def test_short_entry_only_if_close_is_away_from_swing_high(pm, monkeypatch, close, contracts):
    monkeypatch.setattr(config, 'MIN_SWING_DISTANCE_ATR', 0.5)
    c = feed(pm, candle(p_short=0.5, close=close, high=close + 2, swing_high=115, atr=20))  # min distance 10
    assert c.contracts == contracts


def test_entry_stop_loss_none_if_entry_not_possible():
    c = candle(swing_low_age=6)
    assert PositionManager.entry_stop_loss(1, c, [c]) is None
    assert PositionManager.entry_stop_loss(-1, c, [c]) == 115


@pytest.mark.parametrize('close, contracts', [(115, 1), (116, 0)])
def test_long_entry_only_if_risk_is_at_most_max_risk_atr(pm, close, contracts):
    c = feed(pm, candle(p_long=0.5, low=close - 2, high=close + 2, close=close, swing_low=95, atr=10))  # max risk 20
    assert c.contracts == contracts


@pytest.mark.parametrize('close, contracts', [(95, -1), (94, 0)])
def test_short_entry_only_if_risk_is_at_most_max_risk_atr(pm, close, contracts):
    c = feed(pm, candle(p_short=0.5, low=close - 2, high=close + 2, close=close, swing_high=115, atr=10))  # max risk 20
    assert c.contracts == contracts


def test_no_entry_if_wick_makes_risk_too_big(pm):
    c = candle(p_short=0.5, high=105 + 48, close=105, swing_high=115)
    pm.on_candle(c, [c])
    assert c.contracts == 0


def test_no_entry_on_conflicting_signals(pm):
    c = candle(p_long=0.5, p_short=0.5)
    pm.on_candle(c, [c])
    assert c.contracts == 0


def test_no_entry_on_conflicting_signals_even_if_only_one_side_is_possible(pm):
    """ case of candle 4676 on 2026-10-01: short not possible (swing high too far away), long possible """
    c = candle(p_long=0.41, p_short=0.46, close=105, swing_low=95, swing_high=105 + 48)
    pm.on_candle(c, [c])
    assert c.contracts == 0


def test_stopped_out_long(pm):
    feed(pm, candle(p_long=0.5))            # enter, stop at 95
    c = candle(low=94, p_long=0.5)                     # crosses stop
    pm.on_candle(c, [c])
    assert (c.contracts, c.stop_loss, c.exit, c.entry) == (0, None, True, False)


def test_stopped_out_short(pm):
    feed(pm, candle(p_short=0.5))           # enter, stop at 115
    c = candle(high=116)
    pm.on_candle(c, [c])
    assert (c.contracts, c.exit) == (0, True)


def test_touching_stop_is_not_a_stop_out(pm):
    """ same rule as the broker simulation: price must cross the stop """
    feed(pm, candle(p_long=0.5))
    c = candle(low=95)
    pm.on_candle(c, [c])
    assert c.contracts == 1


def test_reentry_possible_one_candle_after_exit(pm):
    feed(pm, candle(p_long=0.5))
    feed(pm, candle(low=94))                 # stopped out
    c = candle(low=100, swing_low=93, p_long=0.5)
    pm.on_candle(c, [c])
    assert (c.contracts, c.entry) == (1, True)


def test_stop_follows_higher_swing_low(pm):
    feed(pm, candle(p_long=0.5))            # stop at 95
    c = candle(swing_low=99)
    pm.on_candle(c, [c])
    assert c.stop_loss == 99


def test_stop_is_never_widened(pm):
    feed(pm, candle(p_long=0.5))            # stop at 95
    c = candle(swing_low=90)
    pm.on_candle(c, [c])
    assert c.stop_loss == 95


def test_stop_stays_below_close(pm):
    feed(pm, candle(p_long=0.5))
    c = candle(low=100, close=105, swing_low=106)
    pm.on_candle(c, [c])
    assert c.stop_loss == 95


def test_short_stop_follows_lower_swing_high(pm):
    feed(pm, candle(p_short=0.5))           # stop at 115
    c = candle(swing_high=112)
    pm.on_candle(c, [c])
    assert c.stop_loss == 112


def test_stop_follows_low_after_delay(pm):
    feed(pm, candle(p_long=0.5))            # enter, stop at 95
    c1 = candle(low=105, close=110)
    pm.on_candle(c1, [c1])                             # candle 1 in position
    c2 = candle(low=105, close=110)
    pm.on_candle(c2, [c2])                             # candle 2 in position
    assert c2.stop_loss == 95                          # no adaption before delay
    c3 = candle(low=105, close=110)
    pm.on_candle(c3, [c3])                             # candle 3: adaption starts
    assert c3.stop_loss == 100                         # 0.5 * 105 + 0.5 * 95


def test_long_stop_follows_swing_low_without_min_distance(pm, monkeypatch):
    monkeypatch.setattr(config, 'TRAIL_MIN_DISTANCE_ATR', 2)
    feed(pm, candle(p_long=0.5, atr=10))             # enter, stop at 95, min distance 20
    c = feed(pm, candle(low=110, close=115, swing_low=105))
    assert c.stop_loss == 105                          # new swing low, only 5 below the low


def test_short_stop_follows_swing_high_without_min_distance(pm, monkeypatch):
    monkeypatch.setattr(config, 'TRAIL_MIN_DISTANCE_ATR', 2)
    feed(pm, candle(p_short=0.5, atr=10))            # enter, stop at 115, min distance 20
    c = feed(pm, candle(high=100, close=95, swing_high=105))
    assert c.stop_loss == 105                          # new swing high, only 5 above the high


def test_long_stop_is_placed_buffer_below_swing_low(pm, monkeypatch):
    monkeypatch.setattr(config, 'SWING_STOP_BUFFER_ATR', 0.25)
    feed(pm, candle(p_long=0.5, atr=20))             # enter, stop at 95, buffer 5
    c = feed(pm, candle(low=110, close=115, swing_low=105))
    assert c.stop_loss == 100                          # 5 below the new swing low


def test_short_stop_is_placed_buffer_above_swing_high(pm, monkeypatch):
    monkeypatch.setattr(config, 'SWING_STOP_BUFFER_ATR', 0.25)
    feed(pm, candle(p_short=0.5, atr=20))            # enter, stop at 115, buffer 5
    c = feed(pm, candle(high=100, close=95, swing_high=105))
    assert c.stop_loss == 110                          # 5 above the new swing high


def test_buffer_never_widens_the_stop(pm, monkeypatch):
    monkeypatch.setattr(config, 'SWING_STOP_BUFFER_ATR', 0.25)
    feed(pm, candle(p_long=0.5, atr=20))             # enter, stop at 95 (at the swing low), buffer 5
    c = feed(pm, candle(low=110, close=115, swing_low=95))
    assert c.stop_loss == 95                           # 95 - 5 would widen the stop


def test_long_adaption_to_low_keeps_min_distance(pm, monkeypatch):
    monkeypatch.setattr(config, 'TRAIL_MIN_DISTANCE_ATR', 2)
    feed(pm, candle(p_long=0.5, atr=10))             # enter, stop at 95, min distance 20
    feed(pm, candle(low=110, close=115))             # candle 1 in position
    feed(pm, candle(low=110, close=115))             # candle 2
    c = feed(pm, candle(low=110, close=115))         # candle 3: adaption to 0.5 * 110 + 0.5 * 95 = 102
    assert c.stop_loss == 95                           # 102 > 110 - 20: too close
    c = feed(pm, candle(low=140, close=145))         # adaption to 0.5 * 140 + 0.5 * 95 = 118 (rounded)
    assert c.stop_loss == 118                          # 118 <= 140 - 20


def test_short_adaption_to_high_keeps_min_distance(pm, monkeypatch):
    monkeypatch.setattr(config, 'TRAIL_MIN_DISTANCE_ATR', 2)
    feed(pm, candle(p_short=0.5, atr=10))            # enter, stop at 115, min distance 20
    feed(pm, candle(high=100, close=95))
    feed(pm, candle(high=100, close=95))
    c = feed(pm, candle(high=100, close=95))         # adaption to 0.5 * 100 + 0.5 * 115 = 108
    assert c.stop_loss == 115                          # 108 < 100 + 20: too close
    c = feed(pm, candle(high=70, close=65))          # adaption to 0.5 * 70 + 0.5 * 115 = 92 (rounded)
    assert c.stop_loss == 92                           # 92 >= 70 + 20


@pytest.mark.parametrize('index, locked', [
    (4599, False),     # last candle before the lock
    (4600, True),      # first candle of the lock
    (4650, True),      # Nasdaq open
    (4799, True),      # last candle of the lock
    (4800, False),     # first candle after the lock
])
def test_trading_lock_window(index, locked):
    assert PositionManager.is_trading_locked(candle(index=index)) == locked


def test_trading_locks_of_config_for_12s_candles():
    assert config.CANDLE_SIZE == 12
    assert CONFIG_TRADING_LOCKS == [(0, 75), (4600, 5100), (6525, 6900)]   # 17:00-17:15, 08:20-10:00, 14:45-16:00


def test_several_trading_locks(monkeypatch):
    monkeypatch.setattr(config, 'TRADING_LOCKS', [(0, 75), (6525, 6900)])
    locked = lambda index: PositionManager.is_trading_locked(candle(index=index))
    assert locked(0) and locked(74) and not locked(75)
    assert not locked(6524) and locked(6525) and locked(6899)


def test_no_entry_while_locked(pm):
    c = candle(p_long=0.5, index=4675)
    pm.on_candle(c, [c])
    assert (c.contracts, c.entry, c.locked) == (0, False, True)


def test_open_position_goes_on_when_lock_starts(pm):
    feed(pm, candle(p_long=0.5, index=4599))   # enter before lock, stop at 95
    c = feed(pm, candle(p_long=0.5, index=4600))   # lock starts
    assert (c.contracts, c.stop_loss, c.exit, c.entry, c.locked) == (1, 95, False, False, True)


def test_stop_out_within_lock(pm):
    feed(pm, candle(p_long=0.5, index=4599))   # enter before lock, stop at 95
    c = feed(pm, candle(low=90, index=4625))       # stopped out within the lock
    assert (c.contracts, c.exit) == (0, True)


def test_stop_is_trailed_within_lock(pm):
    feed(pm, candle(p_long=0.5, index=4599))   # enter before lock, stop at 95
    c = feed(pm, candle(low=105, close=110, swing_low=101, index=4600))
    assert c.stop_loss == 101


def test_entry_possible_after_lock(pm):
    c = candle(p_long=0.5, index=4800)
    pm.on_candle(c, [c])
    assert (c.contracts, c.entry, c.locked) == (1, True, False)
