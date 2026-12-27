from pathlib import Path
import pytest

from plutos.trade import Trade
from plutos.sample import VolumeProfile, Sample, OrderFlow
from plutos.chart import Candle, Chart, MarketModel, SwingFilter, RollingCandle, RollingChart
from plutos import marketdata


@pytest.fixture
def dbn_path():
    return Path(__file__).resolve().parent / "test_trades.dbn"


@pytest.fixture
def some_samples():
    return [
        marketdata.make_sample('2026-10-15', 16,  99, [1, 2, 3, 1]),
        marketdata.make_sample('2026-10-15', 17, 100, [2, 3, 2, 1]),
        marketdata.make_sample('2026-10-15', 18, 102, [1, 2, 4]),
        marketdata.make_sample('2026-10-15', 19,  99, [4, 3, 2, 1, 1, 2]),
    ]                                               # [5, 7, 8, 5, 4, 6]  


def test_candle(some_samples):
    s0 = some_samples[0]
    candle = Candle(size=12)
    candle.append(s0)
    assert candle.timestamp == s0.timestamp
    assert candle.index == 16 // 12

    s0 = s0.volumes
    assert candle.open == s0.average
    assert candle.high == s0.high
    assert candle.average == (99 + 2 * 100 + 3 * 101 + 102) / 7     # 100.57: exact, between two ticks
    assert candle.low  == s0.low
    assert candle.close == s0.average
    assert candle.volumes[101] == 3
    assert candle.volumes[102] == 1
    assert candle.volume == 7
    assert candle.range == s0.high - s0.low

    candle.append(some_samples[1])
    assert candle.close == (2 * 100 + 3 * 101 + 2 * 102 + 103) / 8     # 101.25: average of the latest sample
    assert candle.low  == 99
    assert candle.high == 103
    assert candle.volume == 15
    assert candle.volumes[99]  == 1
    assert candle.volumes[100] == 4
    assert candle.body == some_samples[1].volumes.average - s0.average
    assert candle.timestamp == some_samples[1].timestamp

    candle.append(some_samples[2])
    candle.append(some_samples[3])
    assert candle.open == (99 + 2 * 100 + 3 * 101 + 102) / 7       # average of the first sample
    assert candle.low  == 99
    assert candle.high == 104
    assert candle.close == (4 * 99 + 3 * 100 + 2 * 101 + 102 + 103 + 2 * 104) / 13     # 100.85: average of the latest sample
    assert candle.volumes[101] == 8
    assert candle.volumes[102] == 5

def test_cancle_invalid_size():
    with pytest.raises(ValueError):
        Candle(size=0)

    with pytest.raises(ValueError):
        Candle(size=-1)

    
def test_candle_range(some_samples):
    candle = Candle(2)
    candle.append(some_samples[0])
    assert candle.sample_index_range == range(16, 18)
    assert candle.last_sample_index == 17

    with pytest.raises(ValueError):
        candle.append(some_samples[2])

def test_candle_pivot_low(some_samples):
    candle = Candle()
    candle.append(some_samples[0])

    assert candle.pivot_low == 99
    assert candle.pivot_low_age == 0
    assert candle.pivot_low_dt == 0.0

    candle._index = 12
    candle.set_pivot_low(98, 2)
    assert candle.pivot_low == 98
    assert candle.pivot_low_age == 2
    assert candle.pivot_low_dt == 0.0

    candle._index = 24
    candle.set_pivot_low(106, 6)
    assert candle.pivot_low == 106
    assert candle.pivot_low_age == 6
    assert candle.pivot_low_dt == 1.0

    
def test_candle_pivot_high(some_samples):
    candle = Candle()
    candle.append(some_samples[0])

    assert candle.pivot_high == 102
    assert candle.pivot_high_age == 0
    assert candle.pivot_high_dt == 0.0

    candle._index = 12
    candle.set_pivot_high(106, 2)
    assert candle.pivot_high == 106
    assert candle.pivot_high_age == 2
    assert candle.pivot_high_dt == 0.0

    candle._index = 24
    candle.set_pivot_high(98, 6)
    assert candle.pivot_high == 98
    assert candle.pivot_high_age == 6
    assert candle.pivot_high_dt == -1.0

def test_pivot_filter():
    filter = SwingFilter(2)
    assert not filter.is_low

    for v in [10, 9, 8, 7]: filter.append(v)
    assert not filter.is_low

    filter.append(8)
    assert not filter.is_low

    filter.append(9)
    assert filter.is_low

    filter.append(10)
    assert not filter.is_low

    filter = SwingFilter(2)
    for v in [1, 2, 3, 4, 3]: filter.append(v)
    assert not filter.is_high

    filter.append(2)
    assert filter.is_high

    filter.append(1)
    assert not filter.is_high


def test_candle_delta_is_the_sum_of_its_samples():
    """ the order flow delta of a candle adds up the deltas of its samples """
    samples = []
    for index, trades in ((16, [(100, 5, 5), (101, 2, -2)]), (17, [(101, 4, -4), (102, 3, 0)])):
        sample = marketdata.make_sample('2026-10-15', index, 100, [])
        for price, volume, delta in trades:
            sample.volumes.add_trade(price, volume, delta)
        samples.append(sample)
    candle = Candle(size=4)
    for sample in samples:
        candle.append(sample)
    assert (candle.volume, candle.delta) == (14, -1)
    assert candle.to_filtered_dict(['volume', 'delta']) == {'volume': 14, 'delta': -1}


def test_candle_orders_are_the_sum_of_its_samples():
    """ the order flow of a candle adds up the order flows of its samples """
    orders = [(16, [('B', 3, 1), ('A', 7, 2)]), (17, [('B', 9, 4), ('A', 1, None)])]
    expected = OrderFlow()
    candle = Candle(size=4)
    for index, sample_orders in orders:
        sample = marketdata.make_sample('2026-10-15', index, 100, [1])
        for side, contracts, spread in sample_orders:
            sample.orders.add_order(side, contracts, spread)
            expected.add_order(side, contracts, spread)
        candle.append(sample)
    assert candle.orders == expected
    assert (candle.orders.orders_buy, candle.orders.max_order_buy, candle.orders.spread_max) == (2, 9, 4)
    assert candle.orders.spread_mean == pytest.approx(7 / 3)


def make_candle(index: int, trades: list[tuple[int, int, int]], size: int = 4) -> Candle:
    """ a candle with one sample per trade (price, volume, delta): open is the first price, close the last """
    candle = Candle(size=size)
    for i, (price, volume, delta) in enumerate(trades):
        sample = marketdata.make_sample('2026-10-15', index * size + i, price, [])
        sample.volumes.add_trade(price, volume, delta)
        candle.append(sample)
    return candle


def test_rolling_candle_pushes_out_the_oldest_candle_when_full():
    candles = [make_candle(i, [(100 + i, 1, 0)]) for i in range(4)]
    rolling = RollingCandle(3)
    assert [rolling.push(c) for c in candles] == [None, None, None, candles[0]]
    assert rolling.candles == candles[1:]
    assert rolling.is_full


def test_rolling_candle_is_not_full_before_n_candles():
    rolling = RollingCandle(3)
    rolling.push(make_candle(0, [(100, 1, 0)]))
    assert len(rolling) == 1
    assert not rolling.is_full


def test_rolling_candle_properties_come_from_its_candles():
    """ open of the oldest, close of the newest, extremes and sums over all candles """
    rolling = RollingCandle(3)
    rolling.push(make_candle(0, [(100, 1, 1), (103, 2, 0)]))   # dropped by the push of the 4th candle
    rolling.push(make_candle(1, [(102, 3, 3), (98, 4, -4)]))
    rolling.push(make_candle(2, [(97, 5, -5), (105, 6, 6)]))
    rolling.push(make_candle(3, [(101, 7, 7), (99, 8, -2)]))
    assert (rolling.open, rolling.high, rolling.low, rolling.close) == (102, 105, 97, 99)
    assert (rolling.volume, rolling.delta) == (33, 5)


def test_rolling_candle_average_is_the_vwap_of_all_trades_of_its_candles():
    """ volume weighted over all trades, not the mean of the candle averages (here 102 and 98.25: 100.125) """
    rolling = RollingCandle(2)
    rolling.push(make_candle(0, [(90, 9, 0)]))                  # dropped by the push of the 3rd candle
    rolling.push(make_candle(1, [(100, 1, 1), (103, 2, 0)]))
    rolling.push(make_candle(2, [(98, 3, 3), (99, 1, -1)]))
    assert rolling.average == (100 + 2 * 103 + 3 * 98 + 99) / 7    # 99.86: exact, between two ticks


def profile(volumes: VolumeProfile) -> list[tuple[int, int, int]]:
    """ (price, volume, delta) for every price of a volume profile, to compare profiles """
    if volumes.volume == 0:
        return []
    return [(p, volumes[p], volumes.delta_at(p)) for p in range(volumes.low, volumes.high + 1)]


def sum_of_profiles(candles: list[Candle]) -> VolumeProfile:
    total = VolumeProfile()
    for candle in candles:
        total += candle.volumes
    return total


def test_rolling_candle_volumes_are_the_profile_of_its_candles():
    candles = [make_candle(0, [(100, 1, 1), (103, 2, 0)]),     # dropped by the push of the 4th candle
               make_candle(1, [(102, 3, 3), (98, 4, -4)]),
               make_candle(2, [(97, 5, -5), (102, 6, 6)]),
               make_candle(3, [(101, 7, 7), (102, 8, -2)])]
    before = [profile(c.volumes) for c in candles]
    rolling = RollingCandle(3)
    for c in candles:
        rolling.push(c)
    assert profile(rolling.volumes) == profile(sum_of_profiles(candles[1:]))
    assert (rolling.volumes.volume, rolling.volumes[102]) == (33, 17)
    assert [profile(c.volumes) for c in candles] == before     # the profiles of the candles stay unchanged


def test_rolling_candle_without_candles_has_no_prices():
    rolling = RollingCandle(3)
    assert (rolling.open, rolling.high, rolling.low, rolling.close, rolling.volume, rolling.delta) == (None, None, None, None, 0, 0)
    assert rolling.average is None


def test_rolling_candle_needs_at_least_one_candle():
    with pytest.raises(ValueError):
        RollingCandle(0)


def test_rolling_chart_candle_k_holds_the_atomic_candles_t_minus_nk_minus_n_plus_1_to_t_minus_nk():
    """ after each push of atomic candle t, rolling candle k (0 = newest) holds t-n*k-n+1 .. t-n*k """
    n, length = 5, 4
    atomic = [make_candle(i, [(100, 1, 0)]) for i in range(n * length + 7)]
    chart = RollingChart(n, length)
    for t, candle in enumerate(atomic):
        chart.push(candle)
        for k, rolling in enumerate(reversed(chart.candles)):
            first, last = max(t - n * k - n + 1, 0), t - n * k
            expected = atomic[first:last + 1] if last >= 0 else []
            assert rolling.candles == expected, f"t={t}, k={k}"


def test_rolling_chart_is_full_after_n_times_length_candles():
    n, length = 5, 4
    chart = RollingChart(n, length)
    for i in range(n * length):
        assert not chart.is_full
        chart.push(make_candle(i, [(100, 1, 0)]))
    assert chart.is_full
    assert len(chart) == length


def test_rolling_chart_needs_at_least_one_candle():
    with pytest.raises(ValueError):
        RollingChart(5, 0)


def test_candle_to_dict(some_samples):
    candle = Candle(size=12)
    candle.append(some_samples[1])
    d = candle.to_dict()
    assert d['size'] == candle.size
    assert d['timestamp'] == candle.timestamp
    assert d['index'] == candle.index
    assert d['open'] == candle.open
    assert d['low'] == candle.low
    assert d['average'] == candle.average
    assert d['high'] == candle.high
    assert d['close'] == candle.close
    vol = 0
    for v in d['volumes']:
        vol += v
    assert d['volume'] == candle.volume


def test_candle_filtered_dict(some_samples):
    candle = Candle(size=4)
    candle.append(some_samples[0])
    d = candle.to_filtered_dict(['index', 'low', 'volume'])
    assert d == {'index': 4, 'low': 99, 'volume': 7}

    with pytest.raises(KeyError):
        d['high']

    candle.signal = 'sell'
    d = candle.to_filtered_dict(['index', 'signal'])
    assert d == {'index': 4, 'signal': 'sell'}


@pytest.fixture
def more_samples():
    return [
        marketdata.make_sample("2026-10-15", 14, 30500, [1]),
        marketdata.make_sample("2026-10-15", 15, 30520, [1]), # 20
        marketdata.make_sample("2026-10-15", 16, 30510, [1]),
        marketdata.make_sample("2026-10-15", 17, 30500, [1]), # 30
        marketdata.make_sample("2026-10-15", 18, 30500, [1]),
        marketdata.make_sample("2026-10-15", 19, 30530, [1]), # 6０
        marketdata.make_sample("2026-10-15", 20, 30504, [1]),
        marketdata.make_sample("2026-10-15", 21, 30500, [1]), # 64
        marketdata.make_sample("2026-10-15", 22, 30500, [1]),
        marketdata.make_sample("2026-10-15", 23, 30516, [1]), # 8０
        marketdata.make_sample("2026-10-15", 24, 30540, [1]),
        marketdata.make_sample("2026-10-15", 25, 30500, [1]), # 1００
        marketdata.make_sample("2026-10-15", 26, 30500, [1]),
    ]

def test_chart(more_samples):
    chart = Chart(candle_size=2, maxlen=5)

    chart.append(more_samples[0])
    assert len(chart) == 0

    chart.append(more_samples[1])
    assert len(chart) == 1
    assert chart.volumes[30500] == 1
    assert chart.volumes[30520] == 1

    candle_0 = chart[0]
    assert candle_0.ema_fast == candle_0.average
    assert candle_0.ema_slow == candle_0.average

    chart.append(more_samples[2])
    chart.append(more_samples[3])
    assert len(chart) == 2  

    candle_1 = chart[1]
    assert candle_1.ema_fast == Chart.EMA_FAST_FACTOR * candle_1.average + Chart.EMA_FAST_FACTOR * candle_0.average
    assert candle_1.ema_slow == Chart.EMA_SLOW_FACTOR * candle_1.average + (1 - Chart.EMA_SLOW_FACTOR) * candle_0.average

    chart.append(more_samples[4])
    chart.append(more_samples[5])
    assert len(chart) == 3  
    assert chart.volumes[30500] == 3
    assert chart.volumes[30510] == 1
    assert chart.volumes[30520] == 1
    assert chart.volumes[30530] == 1

    chart.append(more_samples[6])
    chart.append(more_samples[7])
    chart.append(more_samples[8])
    chart.append(more_samples[9])
    assert len(chart) == 5
    assert chart.volumes[30500] == 5
    assert chart.volumes[30504] == 1
    assert chart.volumes[30516] == 1

    chart.append(more_samples[10])
    chart.append(more_samples[11])
    assert len(chart) == 5

    # len(chart) == 5 => [0, 1, 2, 3, 4]
    assert chart.look_back(0) is chart[4]
    assert chart.look_back(1) is chart[3]
    assert chart.look_back(3) is chart[1]
    assert chart.look_back(4) is chart[0]
    assert chart.look_back(5) is chart[0]

    for i, candle in enumerate(chart):
        assert candle == chart[i]
    

def test_average_range(more_samples):
    chart = Chart(candle_size=2, maxlen=5)
    assert chart.average_range(5) == 0
    
    chart.append(more_samples[0])
    chart.append(more_samples[1])
    assert chart.average_range(5) == 20

    chart.append(more_samples[2])
    chart.append(more_samples[3])
    assert chart.average_range(5) == 15

    chart.append(more_samples[4])
    chart.append(more_samples[5])
    assert chart.average_range(5) == 20

    chart.append(more_samples[6])
    chart.append(more_samples[7])
    assert chart.average_range(5) == 16

    chart.append(more_samples[8])
    chart.append(more_samples[9])

    assert chart.average_range(5) == 16

    chart.append(more_samples[10])
    chart.append(more_samples[11])
    assert chart.average_range(5) == 20


def test_chart_callbacks(dbn_path):
    class Callee:
        called = False
        def cb(candle, chart):
            Callee.called = True
    
    chart = Chart(4)
    chart.register_callback(Callee.cb)
    for sample in marketdata.from_file(dbn_path, duration=10):
        chart.append(sample)
    assert Callee.called == True

    Callee.called = False
    chart.unregister_callback(Callee.cb)
    for sample in marketdata.from_file(dbn_path, duration=2):
        chart.append(sample)
    assert Callee.called == False


def test_rolling_chart_attached_to_a_chart_gets_its_finished_candles(dbn_path):
    """ the rolling chart holds the latest n * length finished candles of the chart, oldest first """
    chart = Chart(4)
    finished = []
    chart.register_callback(lambda candle, chart: finished.append(candle))
    rolling = RollingChart(3, 2)
    rolling.attach_to(chart)
    for sample in marketdata.from_file(dbn_path, duration=60):
        chart.append(sample)
    assert len(finished) > 6
    assert [c for r in rolling.candles for c in r.candles] == finished[-6:]


def test_rolling_chart_with_n_1_is_a_chart_of_the_latest_finished_candles(dbn_path):
    """ the base level of the pyramid: each rolling candle holds one finished candle and shows its values unchanged """
    chart = Chart(4)
    finished = []
    chart.register_callback(lambda candle, chart: finished.append(candle))
    rolling = RollingChart(1, 5)
    rolling.attach_to(chart)
    for sample in marketdata.from_file(dbn_path, duration=60):
        chart.append(sample)
    assert [r.candles for r in rolling.candles] == [[c] for c in finished[-5:]]
    for r, c in zip(rolling.candles, finished[-5:]):
        assert (r.open, r.high, r.low, r.average, r.close, r.volume, r.delta) == \
               (c.open, c.high, c.low, c.average, c.close, c.volume, c.delta)
    assert any(c.average % 1 for c in finished[-5:])      # real averages between two ticks are compared, too

    # the values the chart calculates into its candles are the same as without a rolling chart attached
    alone = Chart(4)
    for sample in marketdata.from_file(dbn_path, duration=60):
        alone.append(sample)
    keys = ['ema_fast', 'ema_slow', 'swing_low', 'swing_high', 'pivot_low', 'pivot_high', 'poc', 'value_area_low', 'value_area_high']
    assert [chart[i].to_filtered_dict(keys + ['atr']) for i in range(len(chart))] == \
           [alone[i].to_filtered_dict(keys + ['atr']) for i in range(len(alone))]


def test_rolling_chart_volumes_are_the_profile_of_all_its_candles(dbn_path):
    """ e.g. the volume profile of the last hour: RollingChart(1, 100) with 36 s candles """
    chart = Chart(4)
    finished = []
    chart.register_callback(lambda candle, chart: finished.append(candle))
    rolling = RollingChart(3, 2)
    rolling.attach_to(chart)
    for sample in marketdata.from_file(dbn_path, duration=60):
        chart.append(sample)
    assert profile(rolling.volumes) == profile(sum_of_profiles(finished[-6:]))
    assert profile(rolling.volumes) != profile(sum_of_profiles(finished[-7:]))   # the dropped candles do not count


def test_market_model(dbn_path):
    reader = marketdata.from_file(dbn_path, duration=60)
    model = MarketModel.default_model()
    model.feed_with_samples(reader)

    assert len(model.charts[0]) == 60 // 12
    assert len(model.charts[1]) == 60 // 36
    assert len(model.charts[2]) == 60 // 60
    assert len(model.charts[3]) == 60 // 720


def test_chart_swings_are_based_on_low_and_high():
    """ swings use low/high of the candles, pivots use the average """
    chart = Chart(candle_size=1)
    #          low  volumes per price (low, low+1, ...)  -> average is near the high
    samples = [(105, [1, 1, 1, 1, 9]),
               (103, [1, 1, 1, 1, 9]),
               (100, [1, 1, 1, 1, 9]),   # lowest low, swing low
               (102, [1, 1, 1, 1, 9]),
               (104, [1, 1, 1, 1, 9])]
    for i, (low, volumes) in enumerate(samples):
        chart.append(marketdata.make_sample('2026-10-15', i, low, volumes))

    candle = chart[-1]
    assert candle.swing_low == 100
    assert candle.swing_low_age == 2
    assert candle.pivot_low == chart[2].average
    assert candle.pivot_low != candle.swing_low


def test_chart_swing_high():
    chart = Chart(candle_size=1)
    for i, low in enumerate([100, 102, 106, 103, 101]):
        chart.append(marketdata.make_sample('2026-10-15', i, low, [9, 1, 1, 1, 1]))

    candle = chart[-1]
    assert candle.swing_high == 106 + 4
    assert candle.swing_high_age == 2
    assert candle.pivot_high == chart[2].average


def test_candle_accepts_no_sample_of_next_session():
    candle = Candle(size=100)
    candle.append(marketdata.make_sample('2026-10-15', 16, 99, [1, 2]))
    assert candle.accepts(marketdata.make_sample('2026-10-15', 16, 99, [1]))
    assert candle.accepts(marketdata.make_sample('2026-10-15', 17, 99, [1]))

    next_session = marketdata.make_sample('2026-10-16', 15, 99, [1])
    assert not candle.accepts(next_session)
    with pytest.raises(ValueError):
        candle.append(next_session)


def test_chart_with_one_candle_per_session():
    chart = Chart(candle_size=23 * 60 * 60)
    chart.append(marketdata.make_sample('2026-10-15', 0, 99, [1, 2]))
    chart.append(marketdata.make_sample('2026-10-15', 5000, 105, [3]))
    assert len(chart) == 0      # the session is still running

    chart.append(marketdata.make_sample('2026-10-16', 1, 200, [4]))
    assert len(chart) == 1
    assert (chart[-1].low, chart[-1].high, chart[-1].volume) == (99, 105, 6)


def test_market_model_poc_chart():
    """ the poc chart knows the last hour only and is up to date when the other charts get their candle """
    model = MarketModel()
    main_chart = Chart(candle_size=36)
    model.add_chart(main_chart)

    last_hour = []
    main_chart.register_callback(lambda candle, chart: last_hour.append((candle.index, model.poc_chart[-1].index, candle.poc)))

    # one sample at the end of each candle: high volume at 500 in candle 0, then low volume at 100
    model.feed_with_samples(
        marketdata.make_sample('2026-10-15', 36 * i + 35, 500 if i == 0 else 100, [1000 if i == 0 else 1])
        for i in range(102))

    assert len(main_chart) == 102
    assert len(model.poc_chart) == 100
    assert all(index == poc_index for index, poc_index, _ in last_hour)
    assert [poc for _, _, poc in last_hour] == [500] * 100 + [100] * 2    # candle 0 drops out after one hour
    assert (main_chart[-1].value_area_low, main_chart[-1].value_area_width) == (100, 0)
    assert main_chart.volumes.poc == 500                                  # the main chart still contains the whole session


def test_chart_smaller_than_the_candles_of_the_poc_chart():
    """ without a finished candle of the poc chart there is neither a poc nor a value area """
    model = MarketModel()
    chart = Chart(candle_size=12)
    model.add_chart(chart)
    model.feed_with_samples(marketdata.make_sample('2026-10-15', i, 100, [1]) for i in range(48))
    assert [candle.poc for candle in chart] == [None, None, 100, 100]
    assert [candle.value_area_width for candle in chart] == [None, None, 0, 0]


def test_candle_value_area_width():
    candle = Candle()
    assert candle.value_area_width is None
    candle.value_area_low, candle.value_area_high = 100, 130
    assert candle.value_area_width == 30


def test_chart_poc_and_value_area_of_the_session():
    """ each candle knows the volume profile of the session up to this candle """
    chart = Chart(candle_size=1)
    chart.append(marketdata.make_sample('2026-10-15', 0, 100, [1, 8, 1]))
    chart.append(marketdata.make_sample('2026-10-15', 1, 110, [5]))
    chart.append(marketdata.make_sample('2026-10-15', 2, 110, [95]))

    assert [candle.poc for candle in chart] == [101, 101, 110]
    assert [(candle.value_area_low, candle.value_area_high) for candle in chart] == [(101, 101), (100, 110), (110, 110)]


def test_chart_with_maxlen_has_the_volume_of_its_candles_only():
    chart = Chart(candle_size=1, maxlen=2)
    for i, low in enumerate([100, 100, 101, 110]):
        chart.append(marketdata.make_sample('2026-10-15', i, low, [5, 1]))

    assert len(chart) == 2
    assert list(chart.volumes) == [(101, 5), (102, 1), (110, 5), (111, 1)]
    assert chart.volumes.volume == 12
