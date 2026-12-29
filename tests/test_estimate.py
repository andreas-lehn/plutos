#
# Test estimation of trades from a chart
#

import pandas as pd
import pytest

from plutos.estimate import estimate_trades


def chart(rows):
    """ build a chart from tuples (open, contracts, stop_loss, entry, exit, locked) """
    return pd.DataFrame(
        [dict(index=i, open=o, contracts=c, stop_loss=s, entry=e, exit=x, locked=l)
         for i, (o, c, s, e, x, l) in enumerate(rows)]
    )


def test_long_stopped_out():
    trades = estimate_trades(chart([
        (100,  0, None, False, False, False),
        (101,  1,   95, True,  False, False),   # entry signal
        (103,  1,   97, False, False, False),   # executed at open 103, stop trailed to 97
        (104,  0, None, False, True,  False),   # stopped out at 97
    ]))
    assert trades.to_dict('records') == [
        dict(open_time=2, open_price=103, close_time=3, close_price=97, size=1, exit_reason='stop')
    ]


def test_short_stopped_out():
    trades = estimate_trades(chart([
        (100, -1,  110, True,  False, False),
        ( 98, -1,  105, False, False, False),
        ( 99,  0, None, False, True,  False),
    ]))
    t = trades.iloc[0]
    assert (t.open_price, t.close_price, t['size']) == (98, 105, -1)


@pytest.mark.parametrize('contracts, stop_loss, open_price', [(1, 95, 104), (-1, 110, 103)])
def test_entry_between_two_ticks(contracts, stop_loss, open_price):
    """ the open is an average of trades: a buy pays the next whole tick above, a sell gets the next one below """
    trades = estimate_trades(chart([
        (100,   contracts, stop_loss, True,  False, False),   # entry signal
        (103.4, contracts, stop_loss, False, False, False),   # executed at an open between two ticks
        (104,   0,         None,      False, True,  False),   # stopped out
    ]))
    assert (trades.iloc[0].open_price, trades.iloc[0].close_price) == (open_price, stop_loss)
    assert trades['open_price'].dtype == 'int64'


def test_stopped_out_within_trading_lock_at_stop():
    trades = estimate_trades(chart([
        (100,  1,   95, True,  False, False),
        (101,  1,   97, False, False, True),    # lock: position goes on
        (102,  0, None, False, True,  True),    # stopped out at the stop of the previous candle
        (104,  0, None, False, False, True),
    ]))
    t = trades.iloc[0]
    assert (t.open_price, t.close_time, t.close_price, t.exit_reason) == (101, 2, 97, 'stop')


def test_open_position_at_end_is_not_counted():
    trades = estimate_trades(chart([
        (100,  1,   95, True,  False, False),
        (101,  1,   95, False, False, False),
    ]))
    assert len(trades) == 0


def test_entry_on_last_candle_is_ignored():
    trades = estimate_trades(chart([
        (100,  0, None, False, False, False),
        (101,  1,   95, True,  False, False),
    ]))
    assert len(trades) == 0


def test_two_trades():
    trades = estimate_trades(chart([
        (100,  1,   95, True,  False, False),
        (101,  1,   95, False, False, False),
        ( 94,  0, None, False, True,  False),
        ( 96, -1,  100, True,  False, False),
        ( 97, -1,  100, False, False, False),
        (101,  0, None, False, True,  False),
    ]))
    assert list(trades['size']) == [1, -1]
    assert list(trades['close_price']) == [95, 100]


def test_statistics_with_fee():
    """ fees are shown separately, ticks stay gross """
    from plutos.sim import statistics_row
    trades = estimate_trades(chart([
        (100,  1,   95, True,  False, False),
        (101,  1,  103, False, False, False),   # entry at open 101, stop trailed to 103
        (102,  0, None, False, True,  False),   # stopped out at 103: +2 gross per contract
    ]))
    gross = statistics_row(trades).split()
    net = statistics_row(trades, fee=4).split()
    assert (gross[1], gross[4], gross[6]) == ('1', '2', '0')    # 1 win, +2 ticks, no fee
    assert (net[1], net[4], net[6]) == ('1', '2', '4')         # same figures, fee 4
