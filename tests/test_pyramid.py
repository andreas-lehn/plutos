import shutil
import numpy as np
import pytest
from pathlib import Path

from plutos.sample import VolumeProfile
from plutos.chart import Candle, Chart, RollingChart
from plutos import marketdata
from types import SimpleNamespace
from plutos.hephaistos.pyramid import profile_bins, scaled_profile_bins, window_scale, sequence, scaled_sequence
from plutos.hephaistos.pyramid import SEQUENCE_COLUMNS, ORDER_COLUMNS, SCALED_SEQUENCE_COLUMNS, Pyramid
from plutos.hephaistos.pyramid import shape, forward_labels, LABELS, NO_LABEL
from plutos.hephaistos.pyramid import dataset_path, write_day, load_day


def make_profile(trades: list[tuple[int, int, int]]) -> VolumeProfile:
    """ a volume profile from trades (price, volume, delta) """
    profile = VolumeProfile()
    for price, volume, delta in trades:
        profile.add_trade(price, volume, delta)
    return profile


def test_profile_bins_sum_volume_and_delta_around_the_center():
    """ 5 bins of 3 ticks around 1000: 993-995, 996-998, 999-1001, 1002-1004, 1005-1007 """
    profile = make_profile([(999, 2, 2), (1001, 3, -3),      # middle bin
                            (993, 1, 1),                     # lowest price of the lowest bin
                            (1007, 4, -4),                   # highest price of the highest bin
                            (992, 7, 0), (1008, 5, 5)])      # outside: ignored
    bins = profile_bins(profile, center=1000, n=5, width=3)
    assert bins.shape == (5, 2)
    assert bins[:, 0].tolist() == [1, 0, 5, 0, 4]            # volume
    assert bins[:, 1].tolist() == [1, 0, -1, 0, -4]          # delta


def test_profile_bins_leave_the_profile_unchanged():
    profile = make_profile([(999, 2, 2), (1001, 3, -3)])
    profile_bins(profile, center=1000, n=5, width=3)
    assert (profile.volume, profile.delta, profile.low, profile.high) == (5, -1, 999, 1001)


def test_profile_bins_of_an_empty_profile_are_zero():
    assert not profile_bins(VolumeProfile(), center=1000, n=5, width=3).any()


def test_profile_bins_default_to_45_bins_of_9_ticks():
    """ N038: 45 bins of 9 ticks reach from center - 202 to center + 202 """
    profile = make_profile([(1000 - 202, 1, 0), (1000 + 202, 2, 0), (1000 - 203, 4, 0), (1000 + 203, 8, 0)])
    bins = profile_bins(profile, center=1000)
    assert bins.shape == (45, 2)
    assert (bins[0, 0], bins[-1, 0], bins[:, 0].sum()) == (1, 2, 3)


@pytest.mark.parametrize("center, tick", [(1000.4, 1000), (1000.6, 1001), (1000.5, 1000), (1001.5, 1002)])
def test_profile_bins_round_a_center_between_two_ticks_to_the_nearest_tick(center, tick):
    """ the bins lie on the tick grid; exactly between two ticks the center goes to the even one """
    profile = make_profile([(price, price - 990, 1) for price in range(993, 1009)])
    np.testing.assert_array_equal(profile_bins(profile, center=center, n=5, width=3),
                                  profile_bins(profile, center=tick, n=5, width=3))


@pytest.mark.parametrize("n, width", [(4, 3), (5, 2), (0, 3), (5, 0)])
def test_profile_bins_need_an_odd_number_of_bins_and_ticks(n, width):
    """ odd, so that the center bin is centered on the center price """
    with pytest.raises(ValueError):
        profile_bins(VolumeProfile(), center=1000, n=n, width=width)


def test_scaled_profile_bins_split_each_price_over_the_bins_it_overlaps():
    """ span 3 (999-1001): the bins reach from 997 to 1003, 2 ticks each: 997-999, 999-1001, 1001-1003;
        the ticks of 999 (998.5-999.5) and 1001 (1000.5-1001.5) lie half in the middle bin """
    profile = make_profile([(999, 2, 2), (1000, 4, -4), (1001, 2, 2)])
    bins = scaled_profile_bins(profile, center=1000, n=3)
    assert bins.shape == (3, 2)
    np.testing.assert_allclose(bins[:, 0], [1 / 8, 6 / 8, 1 / 8])     # volume
    np.testing.assert_allclose(bins[:, 1], [1 / 8, -2 / 8, 1 / 8])    # delta


@pytest.mark.parametrize("center", [999, 1000, 1001])
def test_scaled_profile_bins_look_the_same_on_every_scale(center):
    """ the same profile stretched over three times as many ticks: each price becomes three with a third of its volume """
    trades = [(999, 3, 3), (1000, 6, -6), (1001, 9, 0)]
    small = make_profile(trades)
    large = make_profile([(3 * price + i, volume // 3, delta // 3) for price, volume, delta in trades for i in (-1, 0, 1)])
    np.testing.assert_allclose(scaled_profile_bins(large, center=3 * center, n=7),
                               scaled_profile_bins(small, center=center, n=7))


def test_scaled_profile_bins_are_shares_of_the_volume():
    """ the volumes add up to 1, the deltas to the delta of the profile per volume; the volume level does not count """
    profile = make_profile([(990, 5, 5), (995, 10, -2), (1000, 5, 1)])
    bins = scaled_profile_bins(profile, center=995, n=9)
    assert bins[:, 0].sum() == pytest.approx(1)
    assert bins[:, 1].sum() == pytest.approx(4 / 20)
    tenfold = make_profile([(990, 50, 50), (995, 100, -20), (1000, 50, 10)])
    np.testing.assert_allclose(scaled_profile_bins(tenfold, center=995, n=9), bins)


@pytest.mark.parametrize("center, empty", [(990, slice(0, 2)), (1000, slice(3, 5))])
def test_scaled_profile_bins_hold_the_whole_profile_wherever_the_center_lies(center, empty):
    """ span 11 (990-1000), bins of 4.4 ticks: with the center at the low (high) of the profile
        the lowest (highest) two bins stay empty, the side the price did not come from """
    profile = make_profile([(price, 1, 0) for price in range(990, 1001)])
    bins = scaled_profile_bins(profile, center=center, n=5)
    assert bins[:, 0].sum() == pytest.approx(1)
    assert not bins[empty].any()


def test_scaled_profile_bins_of_a_single_price():
    """ span 1: the bins reach from 999 to 1001, 2/3 tick each; the tick of 1000 (999.5-1000.5) lies mostly in the middle """
    bins = scaled_profile_bins(make_profile([(1000, 4, 2)]), center=1000, n=3)
    np.testing.assert_allclose(bins[:, 0], [1 / 6, 2 / 3, 1 / 6])
    np.testing.assert_allclose(bins[:, 1], [1 / 12, 1 / 3, 1 / 12])


def test_scaled_profile_bins_of_a_center_between_two_ticks():
    """ span 2 (1000-1001), center 1000.5: the bins reach from 998.5 to 1002.5, 0.8 ticks each;
        the profile lies symmetric to the center, so do the bins """
    bins = scaled_profile_bins(make_profile([(1000, 1, 1), (1001, 1, -1)]), center=1000.5, n=5)
    np.testing.assert_allclose(bins[:, 0], [0, 0.3, 0.4, 0.3, 0], atol=1e-12)     # volume
    np.testing.assert_allclose(bins[:, 1], [0, 0.3, 0, -0.3, 0], atol=1e-12)      # delta


def test_scaled_profile_bins_leave_the_profile_unchanged():
    profile = make_profile([(999, 2, 2), (1001, 3, -3)])
    scaled_profile_bins(profile, center=1000, n=5)
    assert (profile.volume, profile.delta, profile.low, profile.high) == (5, -1, 999, 1001)


def test_scaled_profile_bins_of_an_empty_profile_are_zero():
    bins = scaled_profile_bins(VolumeProfile(), center=1000, n=5)
    assert bins.shape == (5, 2) and not bins.any()


@pytest.mark.parametrize("n", [4, 0, -1])
def test_scaled_profile_bins_need_an_odd_number_of_bins(n):
    """ odd, so that the middle bin is centered on the center price """
    with pytest.raises(ValueError):
        scaled_profile_bins(make_profile([(1000, 1, 0)]), center=1000, n=n)


def test_scaled_profile_bins_need_the_center_in_the_profile():
    with pytest.raises(ValueError):
        scaled_profile_bins(make_profile([(999, 1, 0), (1001, 1, 0)]), center=1002, n=5)


def make_candle(index: int, trades: list[tuple[int, int, int]], orders: list[tuple[str, int, int]] = (), size: int = 4) -> Candle:
    """ a candle with one sample per trade (price, volume, delta) and the orders (side, contracts, spread) in its first sample """
    candle = Candle(size=size)
    for i, (price, volume, delta) in enumerate(trades):
        sample = marketdata.make_sample('2026-10-15', index * size + i, price, [])
        sample.volumes.add_trade(price, volume, delta)
        if i == 0:
            for side, contracts, spread in orders:
                sample.orders.add_order(side, contracts, spread)
        candle.append(sample)
    return candle


def rolling_chart(n: int, candles: list[Candle]) -> RollingChart:
    chart = RollingChart(n, len(candles) // n)
    for candle in candles:
        chart.push(candle)
    return chart


def test_window_scale_maps_the_window_from_its_lowest_low_to_its_highest_high():
    """ lowest low 96, highest high 112: a span of 16 ticks """
    candles = [make_candle(0, [(100, 1, 1), (104, 2, -2)]),
               make_candle(1, [(102, 3, 3), (96, 4, 0)]),
               make_candle(2, [(98, 5, -5), (112, 6, 6)])]
    scale, span = window_scale(rolling_chart(1, candles).candles)
    assert span == 16
    assert [scale(96), scale(104), scale(112)] == [0, 0.5, 1]
    assert scale(100.5) == 4.5 / 16      # a price between two ticks, like an average


def test_sequence_scales_the_prices_to_the_span_of_the_window():
    """ 0 = lowest low, 1 = highest high of the window; volume and delta unscaled """
    candles = [make_candle(0, [(100, 1, 1), (104, 2, -2)]),    # open 100, high 104, low 100, close 104
               make_candle(1, [(102, 3, 3), (96, 4, 0)]),      # open 102, high 102, low 96, close 96
               make_candle(2, [(98, 5, -5), (112, 6, 6)])]     # open 98, high 112, low 98, close 112
    seq, span = sequence(rolling_chart(1, candles))
    assert span == 16
    assert SEQUENCE_COLUMNS == ['open', 'high', 'low', 'close', 'volume', 'delta']
    assert seq.tolist() == [[4/16, 8/16, 4/16, 8/16, 3, -1],
                            [6/16, 6/16, 0, 0, 7, 3],
                            [2/16, 1, 2/16, 1, 11, 1]]


def test_sequence_of_longer_rolling_candles():
    """ each row is a rolling candle: open of its oldest, close of its newest candle """
    candles = [make_candle(i, [(100 + i, 1, 1)]) for i in range(4)]
    seq, span = sequence(rolling_chart(2, candles))
    assert span == 3
    assert seq.tolist() == [[0, 1/3, 0, 1/3, 2, 2],
                            [2/3, 1, 2/3, 1, 2, 2]]


def test_sequence_with_the_order_flow_of_each_rolling_candle():
    candles = [make_candle(0, [(100, 1, 1)], [('B', 3, 1), ('A', 7, 2)]),
               make_candle(1, [(101, 1, 1)], [('B', 9, 4), ('A', 1, None)]),
               make_candle(2, [(102, 1, 1)], [])]                  # no orders: no mean spread
    seq, _ = sequence(rolling_chart(1, candles), orders=True)
    assert ORDER_COLUMNS == ['orders_buy', 'orders_sell', 'max_order_buy', 'max_order_sell', 'spread_mean', 'spread_max']
    assert seq.shape == (3, len(SEQUENCE_COLUMNS) + len(ORDER_COLUMNS))
    assert seq[:, len(SEQUENCE_COLUMNS):].tolist() == [[1, 1, 3, 7, 1.5, 2],
                                                       [1, 1, 9, 1, 4, 4],
                                                       [0, 0, 0, 0, 0, 0]]


def test_sequence_sums_the_order_flow_over_the_candles_of_a_rolling_candle():
    candles = [make_candle(0, [(100, 1, 1)], [('B', 3, 1)]), make_candle(1, [(101, 1, 1)], [('B', 9, 3)])]
    seq, _ = sequence(rolling_chart(2, candles), orders=True)
    assert seq[0, len(SEQUENCE_COLUMNS):].tolist() == [2, 0, 9, 0, 2, 3]


def test_sequence_without_span_puts_the_prices_in_the_middle():
    candles = [make_candle(i, [(100, 1, 0)]) for i in range(2)]
    seq, span = sequence(rolling_chart(1, candles))
    assert span == 0
    assert seq[:, :4].tolist() == [[0.5] * 4] * 2


def test_sequence_needs_a_full_rolling_chart():
    chart = RollingChart(1, 3)
    chart.push(make_candle(0, [(100, 1, 0)]))
    with pytest.raises(ValueError):
        sequence(chart)


SEQUENCE_TRADES = [[(100, 1, 1), (104, 2, -2)],      # the candles of test_sequence_scales_the_prices_to_the_span_of_the_window
                   [(102, 3, 3), (96, 4, 0)],
                   [(98, 5, -5), (112, 6, 6)]]


def test_scaled_sequence_scales_the_prices_to_the_window_and_the_volumes_to_shares():
    """ lowest low 96, highest high 112: a span of 16 ticks; a volume of 3 + 7 + 11 = 21 contracts """
    seq = scaled_sequence(rolling_chart(1, [make_candle(i, trades) for i, trades in enumerate(SEQUENCE_TRADES)]))
    assert SCALED_SEQUENCE_COLUMNS == ['open', 'high', 'low', 'close', 'average', 'volume', 'delta']
    assert seq.tolist() == [[4/16, 8/16, 4/16, 8/16, (308/3 - 96) / 16, 3/21, -1/21],       # average 102.67
                            [6/16, 6/16, 0, 0, (690/7 - 96) / 16, 7/21, 3/21],              # average 98.57
                            [2/16, 1, 2/16, 1, (1162/11 - 96) / 16, 11/21, 1/21]]           # average 105.64


def test_scaled_sequence_of_longer_rolling_candles():
    """ average, volume and delta of a rolling candle come from all trades of its candles:
    the average of the first rolling candle is (100 + 2 * 101) / 3, not the average of its last candle (101) """
    candles = [make_candle(i, [(100 + i, 1 + i, 1)]) for i in range(4)]
    seq = scaled_sequence(rolling_chart(2, candles))
    assert seq.tolist() == [[0, 1/3, 0, 1/3, (302/3 - 100) / 3, 3/10, 2/10],
                            [2/3, 1, 2/3, 1, (718/7 - 100) / 3, 7/10, 2/10]]


def test_scaled_sequence_looks_the_same_on_every_scale():
    """ the same candles 1000 ticks higher, with four times the price moves and ten times the volume """
    small = [make_candle(i, trades) for i, trades in enumerate(SEQUENCE_TRADES)]
    large = [make_candle(i, [(4 * price + 1000, 10 * volume, 10 * delta) for price, volume, delta in trades])
             for i, trades in enumerate(SEQUENCE_TRADES)]
    np.testing.assert_allclose(scaled_sequence(rolling_chart(1, large)), scaled_sequence(rolling_chart(1, small)))


def test_scaled_sequence_needs_a_full_rolling_chart():
    chart = RollingChart(1, 3)
    chart.push(make_candle(0, [(100, 1, 0)]))
    with pytest.raises(ValueError):
        scaled_sequence(chart)


@pytest.fixture
def tbbo_path():
    """ first 3000 trades of the session 2026-10-02 with the best bid and offer (TBBO) """
    return Path(__file__).resolve().parent / "test_tbbo.dbn"


def small_pyramid(tbbo_path, **profiles):
    """ a pyramid of 4 s candles small enough for the test file (78 candles): short 3 x 1, long 3 x 2, hour 10 """
    chart = Chart(4)
    pyramid = Pyramid(chart, short=(1, 3), long=(2, 3), hour=(1, 10), profile=(5, 3), **profiles)
    inputs = []
    chart.register_callback(lambda candle, _: inputs.append((candle, pyramid.input() if pyramid.is_ready else None)))
    for sample in marketdata.from_file(tbbo_path):
        chart.append(sample)
    return pyramid, inputs


def test_pyramid_is_ready_when_all_its_rolling_charts_are_full(tbbo_path):
    """ the longest part, the hour of 10 candles, decides """
    _, inputs = small_pyramid(tbbo_path)
    assert [x is not None for _, x in inputs] == [False] * 9 + [True] * (len(inputs) - 9)


def test_pyramid_input_is_the_input_of_the_latest_finished_candle(tbbo_path):
    pyramid, inputs = small_pyramid(tbbo_path)
    candle, x = inputs[-1]
    short, short_span = sequence(pyramid.short, orders=True)
    long, long_span = sequence(pyramid.long)
    assert x.index == candle.index
    assert (x.short.tolist(), x.short_span) == (short.tolist(), short_span)
    assert (x.long.tolist(), x.long_span) == (long.tolist(), long_span)
    assert x.profile.tolist() == profile_bins(pyramid.hour.volumes, candle.close, 5, 3).tolist()
    assert (x.short.shape, x.long.shape, x.profile.shape) == ((3, 12), (3, 6), (5, 2))
    assert x.short[-1, SEQUENCE_COLUMNS.index('close')] * x.short_span + min(c.low for c in pyramid.short.candles) == candle.close


def test_pyramid_has_no_level_profiles_unless_configured(tbbo_path):
    _, inputs = small_pyramid(tbbo_path)
    _, x = inputs[-1]
    assert x.short_profile is None and x.long_profile is None


def test_pyramid_level_profiles_are_the_profiles_of_the_candles_of_their_level(tbbo_path):
    """ short and long level have their own profile around the close, each with its own bins and width """
    pyramid, inputs = small_pyramid(tbbo_path, short_profile=(7, 1), long_profile=(9, 3))
    candle, x = inputs[-1]
    assert x.short_profile.tolist() == profile_bins(pyramid.short.volumes, candle.close, 7, 1).tolist()
    assert x.long_profile.tolist() == profile_bins(pyramid.long.volumes, candle.close, 9, 3).tolist()
    assert (x.short_profile.shape, x.long_profile.shape) == ((7, 2), (9, 2))
    assert x.short_profile[:, 0].sum() <= pyramid.short.volumes.volume  # only the volume of the level, cut at the edges
    assert x.short_profile[:, 0].sum() < x.profile[:, 0].sum()          # the short level is a part of the hour
    assert x.profile.tolist() == profile_bins(pyramid.hour.volumes, candle.close, 5, 3).tolist()   # unchanged


T = np.linspace(0, 2 * np.pi, 21)


@pytest.mark.parametrize("closes, move, dev", [
    (T, 1.0, 0.0),                          # straight line up
    (-T, -1.0, 0.0),                        # straight line down
    (np.sin(T / 4), 1.04, 0.07),            # quarter sine: a curved, but clear trend
    (np.sin(T), -0.82, 0.24),               # full sine: the line slopes down, but the deviation is big
])
def test_shape_of_closes_relative_to_their_span(closes, move, dev):
    m, d, span = shape(closes, closes, closes)
    assert (m, d) == (pytest.approx(move, abs=0.01), pytest.approx(dev, abs=0.01))
    assert span == pytest.approx(closes.max() - closes.min())


def test_shape_uses_highs_and_lows_for_the_span():
    m, d, span = shape(np.array([0, 1, 2]), np.array([1, 2, 6]), np.array([-2, 0, 1]))
    assert span == 8
    assert (m, d) == (pytest.approx(2 / 8), pytest.approx(0))


def test_shape_without_span_is_flat():
    assert shape(np.array([5, 5, 5]), np.array([5, 5, 5]), np.array([5, 5, 5])) == (0.0, 0.0, 0)


def candles_from_closes(closes: list[int]) -> list:
    """ candles with high = low = close: the label only needs index, high, low and close """
    return [SimpleNamespace(index=i, high=c, low=c, close=c) for i, c in enumerate(closes)]


def test_forward_labels_look_at_the_next_candles():
    """ horizon 2: candle t is labelled by the closes t, t+1, t+2 and compared with the span of t-1, t """
    closes = [100, 100,  100, 110, 118,  120, 121, 120,  120, 140, 100,  100, 90, 80,  80]
    labels = forward_labels(candles_from_closes(closes), horizon=2)
    assert LABELS == ['none', 'up', 'down', 'side']
    assert labels.columns.tolist() == ['index', 'move', 'dev', 'span', 'past_span', 'ratio', 'label']
    by_index = dict(zip(labels['index'], labels.label))
    assert by_index[0] == NO_LABEL                  # no past
    assert by_index[2] == LABELS.index('up')        # 100 110 118
    assert by_index[5] == LABELS.index('side')      # 120 121 120, not wider than 118 120 before
    assert by_index[8] == LABELS.index('none')      # 120 140 100: big deviation
    assert by_index[11] == LABELS.index('down')     # 100 90 80
    assert by_index[13] == NO_LABEL and by_index[14] == NO_LABEL     # no future


def test_forward_labels_side_needs_a_future_not_wider_than_the_past():
    closes = [100, 100, 100, 104, 100, 100]          # 100 104 100: flat, but wider than the 100 100 before
    labels = forward_labels(candles_from_closes(closes), horizon=2)
    assert labels.set_index('index').label[2] == LABELS.index('none')
    assert labels.set_index('index').ratio[2] == np.inf


SMALL = dict(candle_size=4, short=(1, 3), long=(2, 3), hour=(1, 10), profile=(5, 3), horizon=2)


def test_dataset_path_follows_the_naming_convention(tmp_path):
    assert dataset_path(Path('/data/MNQZ6_2026-10-02_tbbo.dbn'), tmp_path) == tmp_path / 'MNQZ6_2026-10-02_pyramid.npz'


def test_write_day_stores_input_and_label_of_every_labelled_candle(tbbo_path, tmp_path):
    source = tmp_path / 'MNQZ6_2026-10-02_tbbo.dbn'
    shutil.copy(tbbo_path, source)
    path = write_day(source, tmp_path, **SMALL)
    assert path == tmp_path / 'MNQZ6_2026-10-02_pyramid.npz'
    day = load_day(path)

    # reference: the same pyramid and label computed directly
    pyramid, inputs = small_pyramid(tbbo_path)
    labels = forward_labels([candle for candle, _ in inputs], horizon=2).set_index('index')
    expected = [(c.index, x) for c, x in inputs if x is not None and labels.label[c.index] != NO_LABEL]

    assert day['index'].tolist() == [i for i, _ in expected]
    assert (day['short'].shape, day['long'].shape, day['profile'].shape) == \
           ((len(expected), 3, 12), (len(expected), 3, 6), (len(expected), 5, 2))
    for k, (i, x) in enumerate(expected):
        assert day['short'][k].tolist() == x.short.tolist()
        assert (day['short_span'][k], day['long_span'][k]) == (x.short_span, x.long_span)
        assert day['long'][k].tolist() == x.long.tolist()
        assert day['profile'][k].tolist() == x.profile.tolist()
        assert day['label'][k] == labels.label[i]
        assert day['move'][k] == labels.move[i]
