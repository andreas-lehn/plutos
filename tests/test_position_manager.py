#
# Test PositionManager
#

from types import SimpleNamespace

import pytest

from plutos.kairos import config
from plutos.kairos.core import PositionManager


SIZE = 12  # candle size in seconds
CONFIG_TRADING_LOCKS = config.TRADING_LOCKS   # before the fixture replaces it
position_size = PositionManager.position_size   # before the fixture replaces it


def candle(low=100, high=110, close=105, swing_low=95, swing_high=115, signal=0,
           index=5700, swing_low_age=2, swing_high_age=2, atr=10, value_area_width=200):
    """ a minimal candle with only the attributes the position manager reads

    signal: 1 = long, -1 = short, 0 = none, 'both' = long and short
    """
    return SimpleNamespace(
        low=low, high=high, close=close,
        swing_low=swing_low, swing_high=swing_high,
        swing_low_age=swing_low_age, swing_high_age=swing_high_age,
        signal_long=signal in (1, 'both'), signal_short=signal in (-1, 'both'),
        index=index, size=SIZE, atr=atr, value_area_width=value_area_width,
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
    monkeypatch.setattr(config, 'MAX_RISK_ATR', 2.0)
    monkeypatch.setattr(config, 'MAX_SWING_AGE', 5)
    monkeypatch.setattr(config, 'MIN_SWING_DISTANCE_ATR', 0)
    monkeypatch.setattr(config, 'TRAILING_STOP_ATR', 100)   # trailing stop far away: off, tests for it set it
    monkeypatch.setattr(config, 'SWING_STOP_BUFFER_ATR', 0)
    monkeypatch.setattr(config, 'TRADING_LOCKS', [(4600, 4800)])   # 08:20 - 09:00
    monkeypatch.setattr(config, 'MIN_VALUE_AREA_WIDTH', 200)
    monkeypatch.setattr(PositionManager, 'position_size', staticmethod(lambda risk: 1))   # tests for it restore it


def test_stays_flat_without_signal(pm):
    c = candle()
    pm.on_candle(c, [c])
    assert (c.contracts, c.stop_loss, c.entry, c.exit) == (0, None, False, False)


def test_enter_long_with_stop_at_swing_low(pm):
    c = candle(signal=1)
    pm.on_candle(c, [c])
    assert (c.contracts, c.stop_loss, c.entry) == (1, 95, True)


def test_enter_short_with_stop_at_swing_high(pm):
    c = candle(signal=-1)
    pm.on_candle(c, [c])
    assert (c.contracts, c.stop_loss, c.entry) == (-1, 115, True)


def test_no_entry_if_swing_too_far_away(pm):
    c = candle(signal=1, low=190, high=210, close=200, swing_low=200 - 48)
    pm.on_candle(c, [c])
    assert c.contracts == 0


@pytest.mark.parametrize('age, contracts', [(5, 1), (6, 0)])
def test_long_entry_only_if_swing_low_is_young(pm, age, contracts):
    c = candle(signal=1, swing_low_age=age)
    pm.on_candle(c, [c])
    assert c.contracts == contracts


@pytest.mark.parametrize('age, contracts', [(5, -1), (6, 0)])
def test_short_entry_only_if_swing_high_is_young(pm, age, contracts):
    c = candle(signal=-1, swing_high_age=age)
    pm.on_candle(c, [c])
    assert c.contracts == contracts


def test_long_stop_at_lowest_low_since_swing_low(pm):
    """ the candles after the swing low went below it, but no new swing low is detected yet """
    after_swing = candle(low=93)
    c = candle(signal=1, low=100, close=105, swing_low=95, swing_low_age=2)
    pm.on_candle(c, [after_swing, c])
    assert (c.contracts, c.stop_loss) == (1, 93)


def test_short_stop_at_wick_of_signal_candle(pm):
    """ the signal candle itself has a wick above the swing high """
    c = candle(signal=-1, high=120, close=105, swing_high=115, swing_high_age=2)
    pm.on_candle(c, [candle(), c])
    assert (c.contracts, c.stop_loss) == (-1, 120)


def test_stop_ignores_candles_before_swing(pm):
    """ only candles after the swing count, older ones are not looked at """
    before_swing = candle(high=200)
    c = candle(signal=-1, high=110, close=105, swing_high=115, swing_high_age=1)
    pm.on_candle(c, [before_swing, c])
    assert (c.contracts, c.stop_loss) == (-1, 115)


@pytest.mark.parametrize('close, contracts', [(104, 0), (105, 1), (106, 1)])
def test_long_entry_only_if_close_is_away_from_swing_low(pm, monkeypatch, close, contracts):
    monkeypatch.setattr(config, 'MIN_SWING_DISTANCE_ATR', 0.5)
    c = feed(pm, candle(signal=1, close=close, low=close - 2, swing_low=95, atr=20))  # min distance 10
    assert c.contracts == contracts


@pytest.mark.parametrize('close, contracts', [(106, 0), (105, -1), (104, -1)])
def test_short_entry_only_if_close_is_away_from_swing_high(pm, monkeypatch, close, contracts):
    monkeypatch.setattr(config, 'MIN_SWING_DISTANCE_ATR', 0.5)
    c = feed(pm, candle(signal=-1, close=close, high=close + 2, swing_high=115, atr=20))  # min distance 10
    assert c.contracts == contracts


def test_entry_stop_loss_none_if_entry_not_possible():
    c = candle(swing_low_age=6)
    assert PositionManager.entry_stop_loss(1, c, [c]) is None
    assert PositionManager.entry_stop_loss(-1, c, [c]) == 115


@pytest.mark.parametrize('close, contracts', [(115, 1), (116, 0)])
def test_long_entry_only_if_risk_is_at_most_max_risk_atr(pm, close, contracts):
    c = feed(pm, candle(signal=1, low=close - 2, high=close + 2, close=close, swing_low=95, atr=10))  # max risk 20
    assert c.contracts == contracts


@pytest.mark.parametrize('close, contracts', [(95, -1), (94, 0)])
def test_short_entry_only_if_risk_is_at_most_max_risk_atr(pm, close, contracts):
    c = feed(pm, candle(signal=-1, low=close - 2, high=close + 2, close=close, swing_high=115, atr=10))  # max risk 20
    assert c.contracts == contracts


def test_no_entry_if_wick_makes_risk_too_big(pm):
    c = candle(signal=-1, high=105 + 48, close=105, swing_high=115)
    pm.on_candle(c, [c])
    assert c.contracts == 0


def test_stopped_out_long(pm):
    feed(pm, candle(signal=1))            # enter, stop at 95
    c = candle(low=94, signal=1)                     # crosses stop
    pm.on_candle(c, [c])
    assert (c.contracts, c.stop_loss, c.exit, c.entry) == (0, None, True, False)


def test_stopped_out_short(pm):
    feed(pm, candle(signal=-1))           # enter, stop at 115
    c = candle(high=116)
    pm.on_candle(c, [c])
    assert (c.contracts, c.exit) == (0, True)


def test_touching_stop_is_not_a_stop_out(pm):
    """ same rule as the broker simulation: price must cross the stop """
    feed(pm, candle(signal=1))
    c = candle(low=95)
    pm.on_candle(c, [c])
    assert c.contracts == 1


def test_reentry_possible_one_candle_after_exit(pm):
    feed(pm, candle(signal=1))
    feed(pm, candle(low=94))                 # stopped out
    c = candle(low=100, swing_low=93, signal=1)
    pm.on_candle(c, [c])
    assert (c.contracts, c.entry) == (1, True)


def test_stop_follows_higher_swing_low(pm):
    feed(pm, candle(signal=1))            # stop at 95
    c = candle(swing_low=99)
    pm.on_candle(c, [c])
    assert c.stop_loss == 99


def test_stop_is_never_widened(pm):
    feed(pm, candle(signal=1))            # stop at 95
    c = candle(swing_low=90)
    pm.on_candle(c, [c])
    assert c.stop_loss == 95


def test_stop_stays_below_close(pm):
    feed(pm, candle(signal=1))
    c = candle(low=100, close=105, swing_low=106)
    pm.on_candle(c, [c])
    assert c.stop_loss == 95


def test_short_stop_follows_lower_swing_high(pm):
    feed(pm, candle(signal=-1))           # stop at 115
    c = candle(swing_high=112)
    pm.on_candle(c, [c])
    assert c.stop_loss == 112


def test_long_trailing_stop_follows_low(pm, monkeypatch):
    monkeypatch.setattr(config, 'TRAILING_STOP_ATR', 1)
    feed(pm, candle(signal=1, atr=10))               # enter, stop at 95, trailing distance 10
    c = feed(pm, candle(low=110, close=115))           # from the first candle in position
    assert c.stop_loss == 100                          # 110 - 10
    c = feed(pm, candle(low=108, close=112))
    assert c.stop_loss == 100                          # 98 would widen the stop
    c = feed(pm, candle(low=120, close=125))
    assert c.stop_loss == 110


def test_short_trailing_stop_follows_high(pm, monkeypatch):
    monkeypatch.setattr(config, 'TRAILING_STOP_ATR', 1)
    feed(pm, candle(signal=-1, atr=10))              # enter, stop at 115, trailing distance 10
    c = feed(pm, candle(high=100, close=95))
    assert c.stop_loss == 110                          # 100 + 10
    c = feed(pm, candle(high=102, close=98))
    assert c.stop_loss == 110                          # 112 would widen the stop
    c = feed(pm, candle(high=90, close=85))
    assert c.stop_loss == 100


def test_tighter_of_swing_and_trailing_stop_wins(pm, monkeypatch):
    monkeypatch.setattr(config, 'TRAILING_STOP_ATR', 1)
    feed(pm, candle(signal=1, atr=10))               # enter, stop at 95, trailing distance 10
    c = feed(pm, candle(low=120, close=125, swing_low=105))
    assert c.stop_loss == 110                          # trailing stop 110 is tighter than swing low 105


def test_long_stop_follows_swing_low_closer_than_trailing_distance(pm, monkeypatch):
    monkeypatch.setattr(config, 'TRAILING_STOP_ATR', 2)
    feed(pm, candle(signal=1, atr=10))             # enter, stop at 95, trailing distance 20
    c = feed(pm, candle(low=110, close=115, swing_low=105))
    assert c.stop_loss == 105                          # new swing low, only 5 below the low


def test_short_stop_follows_swing_high_closer_than_trailing_distance(pm, monkeypatch):
    monkeypatch.setattr(config, 'TRAILING_STOP_ATR', 2)
    feed(pm, candle(signal=-1, atr=10))            # enter, stop at 115, trailing distance 20
    c = feed(pm, candle(high=100, close=95, swing_high=105))
    assert c.stop_loss == 105                          # new swing high, only 5 above the high


def test_long_stop_is_placed_buffer_below_swing_low(pm, monkeypatch):
    monkeypatch.setattr(config, 'SWING_STOP_BUFFER_ATR', 0.25)
    feed(pm, candle(signal=1, atr=20))             # enter, stop at 95, buffer 5
    c = feed(pm, candle(low=110, close=115, swing_low=105))
    assert c.stop_loss == 100                          # 5 below the new swing low


def test_short_stop_is_placed_buffer_above_swing_high(pm, monkeypatch):
    monkeypatch.setattr(config, 'SWING_STOP_BUFFER_ATR', 0.25)
    feed(pm, candle(signal=-1, atr=20))            # enter, stop at 115, buffer 5
    c = feed(pm, candle(high=100, close=95, swing_high=105))
    assert c.stop_loss == 110                          # 5 above the new swing high


def test_buffer_never_widens_the_stop(pm, monkeypatch):
    monkeypatch.setattr(config, 'SWING_STOP_BUFFER_ATR', 0.25)
    feed(pm, candle(signal=1, atr=20))             # enter, stop at 95 (at the swing low), buffer 5
    c = feed(pm, candle(low=110, close=115, swing_low=95))
    assert c.stop_loss == 95                           # 95 - 5 would widen the stop


@pytest.mark.parametrize('index, locked', [
    (4599, False),     # last candle before the lock
    (4600, True),      # first candle of the lock
    (4650, True),      # Nasdaq open
    (4799, True),      # last candle of the lock
    (4800, False),     # first candle after the lock
])
def test_trading_lock_window(index, locked):
    assert PositionManager.is_trading_locked(candle(index=index)) == locked


def test_trading_locks_of_config_for_36s_candles():
    assert config.CANDLE_SIZE == 36
    assert CONFIG_TRADING_LOCKS == [(0, 100), (1533, 1700), (2175, 2300)]   # 17:00-18:00, 08:20-10:00, 14:45-16:00


def test_several_trading_locks(monkeypatch):
    monkeypatch.setattr(config, 'TRADING_LOCKS', [(0, 75), (6525, 6900)])
    locked = lambda index: PositionManager.is_trading_locked(candle(index=index))
    assert locked(0) and locked(74) and not locked(75)
    assert not locked(6524) and locked(6525) and locked(6899)


def test_no_entry_while_locked(pm):
    c = candle(signal=1, index=4675)
    pm.on_candle(c, [c])
    assert (c.contracts, c.entry, c.locked) == (0, False, True)


def test_open_position_goes_on_when_lock_starts(pm):
    feed(pm, candle(signal=1, index=4599))   # enter before lock, stop at 95
    c = feed(pm, candle(signal=1, index=4600))   # lock starts
    assert (c.contracts, c.stop_loss, c.exit, c.entry, c.locked) == (1, 95, False, False, True)


def test_stop_out_within_lock(pm):
    feed(pm, candle(signal=1, index=4599))   # enter before lock, stop at 95
    c = feed(pm, candle(low=90, index=4625))       # stopped out within the lock
    assert (c.contracts, c.exit) == (0, True)


def test_stop_is_trailed_within_lock(pm):
    feed(pm, candle(signal=1, index=4599))   # enter before lock, stop at 95
    c = feed(pm, candle(low=105, close=110, swing_low=101, index=4600))
    assert c.stop_loss == 101


def test_entry_possible_after_lock(pm):
    c = candle(signal=1, index=4800)
    pm.on_candle(c, [c])
    assert (c.contracts, c.entry, c.locked) == (1, True, False)


@pytest.fixture
def sized(monkeypatch):
    """ the real position size: max loss of 160 ticks including a fee of 4 ticks, at most 10 contracts """
    monkeypatch.setattr(config, 'MAX_LOSS', 160)
    monkeypatch.setattr(config, 'FEE', 4)
    monkeypatch.setattr(config, 'MAX_CONTRACTS', 10)
    monkeypatch.setattr(PositionManager, 'position_size', staticmethod(position_size))


@pytest.mark.parametrize('risk, contracts', [
    (1, 10), (12, 10),              # limited by MAX_CONTRACTS
    (13, 9), (28, 5), (76, 2),      # limited by MAX_LOSS
    (77, 1), (156, 1), (157, 0),    # 157 + fee is more than MAX_LOSS
])
def test_position_size(sized, risk, contracts):
    assert PositionManager.position_size(risk) == contracts


@pytest.mark.parametrize('signal, contracts, stop_loss', [(1, 6, 85), (-1, -6, 125)])
def test_entry_with_several_contracts(pm, sized, signal, contracts, stop_loss):
    c = feed(pm, candle(signal=signal, swing_low=85, swing_high=125))   # risk 20
    assert (c.contracts, c.stop_loss, c.entry) == (contracts, stop_loss, True)


@pytest.mark.parametrize('contracts, price, entry', [(1, 105.2, 106), (1, 105, 105), (-1, 105.8, 105), (-1, 105, 105)])
def test_entry_price_rounds_against_the_position(contracts, price, entry):
    """ a buy pays the next whole tick above the price, a sell gets the next whole tick below """
    assert PositionManager.entry_price(contracts, price) == entry
    assert isinstance(PositionManager.entry_price(contracts, price), int)


@pytest.mark.parametrize('signal, close, contracts, stop_loss', [(1, 98.5, 8, 85), (-1, 111.5, -8, 125)])
def test_entry_sizes_the_position_with_the_rounded_price(pm, sized, signal, close, contracts, stop_loss):
    """ a close between two ticks: the risk is 14 instead of 13.5 ticks, 8 instead of 9 contracts """
    c = feed(pm, candle(signal=signal, low=close - 2, high=close + 2, close=close, swing_low=85, swing_high=125))
    assert (c.contracts, c.stop_loss, c.entry) == (contracts, stop_loss, True)
    assert isinstance(c.contracts, int)


def test_no_entry_if_one_contract_loses_more_than_max_loss(pm, sized):
    c = feed(pm, candle(signal=1, low=250, high=260, close=252, swing_low=95, atr=100))   # risk 157
    assert (c.contracts, c.stop_loss, c.entry) == (0, None, False)


@pytest.mark.parametrize('contracts', [1, 5, -1, -5])
def test_initial_stop_loss_does_not_depend_on_the_number_of_contracts(contracts):
    c = candle()
    assert PositionManager.entry_stop_loss(contracts, c, [c]) == (95 if contracts > 0 else 115)


def test_stop_out_leaves_all_contracts(pm, sized):
    assert abs(feed(pm, candle(signal=1)).contracts) > 1
    c = feed(pm, candle(low=94))
    assert (c.contracts, c.stop_loss, c.exit) == (0, None, True)


@pytest.mark.parametrize('width, sideways', [(None, True), (0, True), (199, True), (200, False), (500, False)])
def test_no_entry_in_a_sideways_market(pm, width, sideways):
    c = feed(pm, candle(signal=1, value_area_width=width))
    assert (c.sideways, c.locked, c.entry) == (sideways, sideways, not sideways)


def test_open_position_goes_on_in_a_sideways_market(pm):
    feed(pm, candle(signal=1))
    c = feed(pm, candle(value_area_width=100))
    assert (c.contracts, c.exit, c.locked) == (1, False, True)


def test_time_lock_is_not_sideways(pm):
    c = feed(pm, candle(signal=1, index=4600))
    assert (c.sideways, c.locked, c.entry) == (False, True, False)


@pytest.mark.parametrize('swing_low_age, swing_high_age, contracts', [
    (2, 9,  1),     # only long is possible: the swing high is too old
    (9, 2, -1),     # only short is possible
    (2, 2,  0),     # both are possible: direction is not clear
    (9, 9,  0),     # none is possible
])
def test_both_signals(pm, swing_low_age, swing_high_age, contracts):
    c = feed(pm, candle(signal='both', swing_low_age=swing_low_age, swing_high_age=swing_high_age))
    assert (c.contracts, c.entry) == (contracts, contracts != 0)


def test_signal_for_the_impossible_side(pm):
    assert feed(pm, candle(signal=-1, swing_high_age=9)).contracts == 0    # long would be possible, but is not signalled
