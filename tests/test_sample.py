from pathlib import Path
import sys
import pytest
import numpy as np

from plutos.trade import Trade
from plutos.sample import VolumeProfile, Sample, SampleReader, OrderFlow

@pytest.fixture
def csv_path():
    return Path(__file__).resolve().parent / "test_samples.csv"

@pytest.fixture
def csv_out_in_path(tmp_path):
    return tmp_path / "test_out_in_samples.csv"

@pytest.fixture
def dbn_path():
    return Path(__file__).resolve().parent / "test_trades.dbn"

@pytest.fixture
def trade_list_40():
    trades = []
    timestamp_offset = 1790632800000000000
    price_offset = 122243
    for i in range(0, 40):
        trades.append(Trade(
            timestamp=timestamp_offset + i * 200 * 10**6, # increment by 200 ms => 5 trades per sample
            price = price_offset + i, # price in sample
            volume = 1 + i % 5,
        ))
    return trades


def test_VolumeProfile():
    sample = VolumeProfile()
    sample[30712] = 2
    assert sample.low  == 30712
    assert sample.high == 30712
    assert sample.average == 30712
    assert sample[30712] == 2
    assert sample.volume == 2

    sample[30714] = 3
    assert sample.low == 30712
    assert sample.high == 30714
    assert sample.average == (2 * 30712 + 3 * 30714) / 5      # 30713.2: exact, between two ticks
    assert sample.volume == 5
    assert sample[30712] == 2
    assert sample[30713] == 0
    assert sample[30714] == 3

    sample[30713] = 5
    assert sample.low == 30712
    assert sample.high == 30714
    assert sample.average == (2 * 30712 + 5 * 30713 + 3 * 30714) / 10     # 30713.1
    assert sample.volume == 10
    assert sample[30713] == 5

    sample[30715] += 3
    assert sample.volume == 13
    assert sample[30715] == 3
    assert sample.high == 30715

    sample[30715] += 2
    assert sample.volume == 15
    assert sample[30715] == 5

    sample[30713] = -1
    assert sample.low == 30712
    assert sample[30713] == -1

    sample[30711] = -2
    assert sample.low == 30711

    sample[30716] = -3
    assert sample.high == 30716

    sample[30716] = 0
    assert sample.high == 30715
        
def test_VolumeProfile_resize():
    sample = VolumeProfile()

    price = 1234
    sample[price] = 1
    assert sample[price] == 1

    base_price = sample._base_price
    price_below = base_price - 2 * VolumeProfile.VOLUMES_BLOCK_SIZE - 1
    sample[price_below] = 2
    assert sample[price] == 1
    assert sample[price_below] == 2

    max_price = sample._max_price
    price_above = max_price + 2 * VolumeProfile.VOLUMES_BLOCK_SIZE + 1
    sample[price_above] = 3

    assert sample[price] == 1
    assert sample[price_below] == 2
    assert sample[price_above] == 3 

def test_VolumeProfile_add():
    s0 = VolumeProfile()
    s0[100] = 1
    s0[102] = 2
    s0[103] = 3

    s1 = VolumeProfile()
    s1[101] = 2
    s1[102] = 3
    s1[103] = 1

    s0 += s1
    assert s0[100] == 1
    assert s0[101] == 2
    assert s0[102] == 5
    assert s0[103] == 4

    # check that s1 is unchanged
    assert s1[101] == 2
    assert s1[102] == 3
    assert s1[103] == 1

def test_VolumeProfile_sub():
    s0 = VolumeProfile()
    s0[100] = 1
    s0[101] = 1
    s0[102] = 2
    s0[103] = 3

    s1 = VolumeProfile()
    s1[102] = 2
    s1[103] = 1

    s0 -= s1
    assert s0[100] == 1
    assert s0[101] == 1
    assert s0[102] == 0
    assert s0[103] == 2
    assert s0.volume == 4

    # check that s1 is unchanged
    assert s1[102] == 2
    assert s1[103] == 1

    # delete low
    s2 = VolumeProfile()
    s2[100] = 1
    s0 -= s2
    assert s0[100] == 0
    assert s0[101] == 1
    assert s0[102] == 0
    assert s0[103] == 2
    assert s0.volume == 3
    assert s0.low == 101

    # delete high
    s3 = VolumeProfile()
    s3[103] = 2
    s0 -= s3
    assert s0[101] == 1
    assert s0[102] == 0
    assert s0[103] == 0
    assert s0.volume == 1
    assert s0.high == 101

    # delete all
    s4 = VolumeProfile()
    s4[101] = 1
    s0 -= s4
    assert s0[101] == 0
    assert s0.volume == 0
    assert s0.high == 0
    assert s0.low == sys.maxsize

    # check ValueError
    s0 -= s4
    assert s0[101] == -1

    # add after emptiness
    s0 += s1
    assert s0[101] == -1
    assert s0[102] == 2
    assert s0[103] == 1
    assert s0.volume == 2
    assert s0.low == 101
    assert s0.high == 103


@pytest.fixture
def sample_square():
    """ 
        price:   100 101 102 103 104 105 106 107 108 109 110
        sample:    0   1   4   9  16  25  16   9   4   1   0
    """
    sample = VolumeProfile()
    price = 101
    for i in range(1, 6):
        sample[price] = i*i
        price += 1
    for i in range(4, 0, -1):
        sample[price] = i*i
        price += 1
    return sample

def test_VolumeProfile_convolute(sample_square):
    sample = sample_square
    # price:   100 101 102 103 104 105 106 107 108 109 110
    # sample:    0   1   4   9  16  25  16   9   4   1   0
    # conv_1:    0   5  14  29  50  57  50  29  14   5   0 
    # conv_2:    0  14  27  55  70  75  70  55  27  14   0

    conv_1 = sample.convolute(1)
    assert conv_1.low  == 101
    assert conv_1.high == 109
    assert [conv_1[p] for p in range(conv_1.low, conv_1.high + 1)] == [2, 5, 10, 17, 19, 17, 10, 5, 2]

    conv_2 = sample.convolute(2)
    assert [conv_2[p] for p in range(conv_2.low, conv_2.high + 1)] == [3, 6, 11, 14, 15, 14, 11, 6, 3]


def test_VolumeProfile_tangent(sample_square):
    sample = sample_square
    # price:   100 101 102 103 104 105 106 107 108 109 110
    # sample:    0   1   4   9  16  25  16   9   4   1   0
    assert sample.tangent(101, 1) == 2
    assert sample.tangent(102, 2) == 4
    assert sample.tangent(105, 3) == 0
    assert sample.tangent(106, 2) == -3


def test_VolumeProfile_range(sample_square):
    assert sample_square.range() == 8


def test_VolumeProfile_type_errors():
    s = VolumeProfile()
    s[102] = 2
    s[103] = 1

    with pytest.raises(TypeError):
        s += 5

    with pytest.raises(TypeError):
        s -= "bla"


def test_sample_reader(csv_path):
    reader = SampleReader.from_file(csv_path)
    samples = [sample.volumes for sample in reader]
    assert len(samples) == 9
    assert samples[1].high == 122667
    assert samples[2].low == 122659
    assert samples[5].low == 122654
    for i, p in enumerate([19, 10, 8, 6, 4, 26, 10]):
        assert samples[6][samples[6].low + i] == p
    assert samples[7].high == 122667


def test_sample_reader_timestamp(csv_path):
    reader = SampleReader.from_file(csv_path)
    FIRST_TIMESTAMP_IN_FILE = 17100000000
    TIME_INCREMENT = 100000000
    timestamp = FIRST_TIMESTAMP_IN_FILE
    for sample in reader:
        assert timestamp == timestamp
        timestamp += TIME_INCREMENT


@pytest.fixture
def some_samples():
    return [
        Sample(17100000000, VolumeProfile.from_dict({'low': 99,  'high': 102, 'volumes': [1, 2, 3, 1]})),
        Sample(17600000000, VolumeProfile.from_dict({'low': 100, 'high': 103, 'volumes': [   2, 3, 2, 1]})),
        Sample(18200000000, VolumeProfile.from_dict({'low': 102, 'high': 104, 'volumes': [         1, 2, 4]})),
        Sample(18700000000, VolumeProfile.from_dict({'low': 99,  'high': 104, 'volumes': [4, 3, 2, 1, 1, 2]})),
    ]                                                       # [4, 7, 8, 5, 4, 6]  

def test_sample():
    s = Sample(17100000000, VolumeProfile.from_dict({'low': 99, 'volumes': [1, 2, 3, 1]}))
    assert s.timestamp == 17100000000
    assert s.low == 99
    assert s.high == 102
    assert s.average == s.volumes.average
    assert s.volume == 7

    d = s.to_dict()
    assert d['timestamp'] == 17100000000
    assert d['low'] == 99
    assert d['high'] == 102


def test_volume_profile_copy(some_samples):
    s1 = some_samples[1].volumes
    c  = s1.copy()
    assert c.low  == s1.low
    assert c.high == s1.high
    assert c.average == s1.average
    assert c.volume == s1.volume
    for vc, vs in zip(c, s1):
        assert vc == vs

    # ckeck that volumes are independant
    c[c.low] += 5
    assert c[c.low] != s1[c.low]


def test_VolumeProfile_poc():
    assert VolumeProfile.make(100, [1, 5, 9, 5, 1]).poc == 102
    assert VolumeProfile().poc is None


def test_VolumeProfile_poc_is_closest_to_average_if_volumes_are_equal():
    assert VolumeProfile.make(100, [9, 1, 1, 9, 5]).poc == 103   # average is 102


def test_VolumeProfile_value_area_grows_to_the_side_with_more_volume():
    # price:                      100 101 102 103 104 105 106
    profile = VolumeProfile.make(100, [5, 10, 30, 20, 15, 12, 8])   # volume 100
    assert profile.value_area(0.3) == (102, 102)    # 30: only the poc
    assert profile.value_area(0.5) == (102, 103)    # 50
    assert profile.value_area()    == (102, 105)    # 77 (65 are not enough)
    assert profile.value_area(1.0) == (100, 106)


def test_VolumeProfile_value_area_grows_to_both_sides_if_volumes_are_equal():
    assert VolumeProfile.make(100, [1, 5, 9, 5, 1]).value_area(0.5) == (101, 103)


def test_VolumeProfile_value_area_bridges_prices_without_volume():
    assert VolumeProfile.make(100, [4, 0, 0, 10]).value_area(1.0) == (100, 103)


def test_VolumeProfile_value_area_of_empty_profile():
    assert VolumeProfile().value_area() is None


def test_add_profile_to_itself():
    profile = VolumeProfile.make(100, [1, 2, 3])
    profile += profile
    assert list(profile) == [(100, 2), (101, 4), (102, 6)]
    assert profile.volume == 12
    assert profile.average == VolumeProfile.make(100, [1, 2, 3]).average


def test_VolumeProfile_add_trade():
    profile = VolumeProfile()
    profile.add_trade(100, 5, 5)
    profile.add_trade(100, 3, -3)
    profile.add_trade(102, 4, 0)
    assert (profile.low, profile.high, profile.volume, profile.delta) == (100, 102, 12, 2)
    assert [profile.delta_at(p) for p in (99, 100, 101, 102)] == [0, 2, 0, 0]
    assert profile[100] == 8


def test_VolumeProfile_delta_is_never_bigger_than_the_volume():
    """ adding and subtracting profiles keeps |delta| <= volume at each price and the sums consistent """
    rng = np.random.default_rng(1)
    parts = []
    for _ in range(20):
        part = VolumeProfile()
        for _ in range(30):
            volume = int(rng.integers(1, 10))
            part.add_trade(int(rng.integers(90, 200)), volume, int(rng.choice([-1, 0, 1])) * volume)
        parts.append(part)
    total = VolumeProfile()
    for part in parts:
        total += part
    for part in parts[:7]:
        total -= part
    rest = parts[7:]
    assert total.volume == sum(p.volume for p in rest)
    assert total.delta == sum(p.delta for p in rest)
    for price in range(80, 210):
        assert abs(total.delta_at(price)) <= total[price]
        assert total.delta_at(price) == sum(p.delta_at(price) for p in rest)


def test_VolumeProfile_copy_keeps_the_deltas():
    profile = VolumeProfile()
    profile.add_trade(100, 5, -5)
    copy = profile.copy()
    assert (copy.volume, copy.delta, copy.delta_at(100)) == (5, -5, -5)


def test_OrderFlow_add_order():
    orders = OrderFlow()
    orders.add_order('B', 3, 1)
    orders.add_order('B', 5, 2)
    orders.add_order('A', 2, None)      # spread unknown
    orders.add_order('N', 10, 7)        # no aggressor: ignored, also its spread
    assert (orders.orders_buy, orders.max_order_buy) == (2, 5)
    assert (orders.orders_sell, orders.max_order_sell) == (1, 2)
    assert (orders.spread_mean, orders.spread_max) == (1.5, 2)    # mean of the two known spreads 1 and 2


def test_OrderFlow_spread_mean_is_None_without_spreads():
    assert OrderFlow().spread_mean is None


def test_OrderFlow_adds_up():
    """ the order flow of two parts is the order flow of all their orders """
    a, b, all_orders = OrderFlow(), OrderFlow(), OrderFlow()
    for part, side, contracts, spread in [(a, 'B', 4, 1), (a, 'A', 1, 3), (b, 'B', 7, 2), (b, 'A', 2, None), (b, 'A', 9, 1)]:
        part.add_order(side, contracts, spread)
        all_orders.add_order(side, contracts, spread)
    a += b
    assert a == all_orders


def test_Sample_has_an_empty_order_flow_by_default():
    assert Sample(0, VolumeProfile()).orders == OrderFlow()
