import pickle

import numpy as np
import pytest

from plutos.hephaistos.normalize import compress, inputs, Normalizer, KINDS, LEVEL_PROFILES, PRICE, LOG, SIGNED
from plutos.hephaistos.normalize import SHARE, FOOTPRINT, footprint_inputs, FootprintNormalizer
from plutos.hephaistos.normalize import ATR_FREE, ATR_FREE_KINDS, atr_free_inputs, AtrFreeNormalizer
from plutos.hephaistos.pyramid import SCALED_SEQUENCE_COLUMNS


def make_day(n: int, seed: int, scale: float = 1.0) -> dict[str, np.ndarray]:
    """ a day of the data set with random values of the right shapes and signs """
    rng = np.random.default_rng(seed)

    def level(features):
        x = rng.exponential(100 * scale, (n, 9, features))
        x[..., :4] = rng.random((n, 9, 4))                     # prices 0..1
        x[..., 5] = rng.normal(0, 50 * scale, (n, 9))          # delta can be negative
        return x

    profile = rng.exponential(200 * scale, (n, 45, 2))
    profile[..., 1] = rng.normal(0, 80 * scale, (n, 45))
    return {'short': level(12), 'long': level(6), 'profile': profile,
            'short_span': rng.integers(5, 60, n), 'long_span': rng.integers(20, 200, n)}


def with_level_profiles(day: dict[str, np.ndarray], seed: int) -> dict[str, np.ndarray]:
    """ the day with volume profiles of the short (77 bins) and the long level (105 bins): less volume than the hour """
    rng = np.random.default_rng(seed)
    n = len(day['short'])
    for key, bins in zip(LEVEL_PROFILES, (77, 105)):
        p = rng.exponential(5, (n, bins, 2))
        p[..., 1] = rng.normal(0, 3, (n, bins))
        day[key] = p
    return day


def test_compress_kinds():
    x = np.array([[0.3, np.e - 1, -(np.e - 1)], [0.7, 0.0, np.e - 1]])
    y = compress(x, [PRICE, LOG, SIGNED])
    assert y == pytest.approx(np.array([[0.3, 1.0, -1.0], [0.7, 0.0, 1.0]]))


def test_compress_keeps_input():
    x = np.array([[1.0, 2.0]])
    compress(x, [LOG, LOG])
    assert x.tolist() == [[1.0, 2.0]]


def test_compress_wrong_columns():
    with pytest.raises(ValueError):
        compress(np.zeros((3, 2)), [LOG])


def test_kinds_match_the_data_set():
    day = make_day(3, 0)
    for key, x in inputs(day).items():
        assert x.shape[-1] == len(KINDS[key])
    assert KINDS['short'][:6] == [PRICE, PRICE, PRICE, PRICE, LOG, SIGNED]
    assert KINDS['short'][6:] == [LOG] * 6


def test_inputs_spans():
    day = make_day(4, 1)
    spans = inputs(day)['spans']
    assert spans.shape == (4, 2)
    assert spans[:, 0].tolist() == day['short_span'].tolist()
    assert spans[:, 1].tolist() == day['long_span'].tolist()


def test_shapes_and_type():
    days = [make_day(50, 2), make_day(30, 3)]
    out = Normalizer().fit(days).transform(days[1])
    assert out['short'].shape == (30, 9, 12)
    assert out['long'].shape == (30, 9, 6)
    assert out['profile'].shape == (30, 45, 2)
    assert out['spans'].shape == (30, 2)
    assert all(x.dtype == np.float32 for x in out.values())


def test_training_days_mean_0_std_1():
    days = [make_day(200, 4), make_day(100, 5)]
    norm = Normalizer().fit(days)
    out = [norm.transform(day) for day in days]
    for key in out[0]:                                          # the inputs of the days (no level profiles here)
        kinds = KINDS[key]
        y = np.concatenate([o[key].reshape(-1, len(kinds)) for o in out]).astype(float)
        for i, kind in enumerate(kinds):
            if kind != PRICE:
                assert y[:, i].mean() == pytest.approx(0.0, abs=1e-5)
                assert y[:, i].std() == pytest.approx(1.0, abs=1e-5)


def test_prices_unchanged():
    day = make_day(20, 6)
    out = Normalizer().fit([day]).transform(day)
    assert out['short'][..., :4] == pytest.approx(day['short'][..., :4].astype(np.float32))
    assert out['long'][..., :4] == pytest.approx(day['long'][..., :4].astype(np.float32))


def test_test_days_do_not_change_the_statistics():
    train = [make_day(100, 7)]
    test = make_day(40, 8)
    other = make_day(40, 9, scale=50.0)                         # a very different day
    a = Normalizer().fit(train)
    b = Normalizer().fit(train)
    b.transform(other)                                          # transforming does not fit
    for key in a.mean:
        assert a.transform(test)[key] == pytest.approx(b.transform(test)[key])
    c = Normalizer().fit(train + [other])                       # fitting on it would change them
    assert not np.allclose(a.transform(test)['short'], c.transform(test)['short'])


def test_sign_of_delta_survives():
    day = make_day(50, 10)
    norm = Normalizer().fit([day])
    norm.mean['short'][5] = 0.0                                 # without the shift only the scaling remains
    out = norm.transform(day)
    assert (np.sign(out['short'][..., 5]) == np.sign(day['short'][..., 5])).all()


def test_constant_column_no_nan():
    day = make_day(20, 11)
    day['short'][..., 6] = 3.0                                  # e.g. no orders at all
    out = Normalizer().fit([day]).transform(day)
    assert not np.isnan(out['short']).any()
    assert out['short'][..., 6] == pytest.approx(0.0)


def test_transform_before_fit():
    with pytest.raises(ValueError):
        Normalizer().transform(make_day(2, 12))


def test_fit_without_examples():
    with pytest.raises(ValueError):
        Normalizer().fit([])


def test_inputs_without_level_profiles_are_unchanged():
    assert list(inputs(make_day(3, 20))) == ['short', 'long', 'profile', 'spans']


def test_inputs_with_level_profiles_in_the_order_of_the_network():
    day = with_level_profiles(make_day(3, 21), 22)
    x = inputs(day)
    assert list(x) == ['short', 'long', 'profile', 'spans', 'short_profile', 'long_profile']
    assert x['short_profile'] is day['short_profile'] and x['long_profile'] is day['long_profile']
    assert all(x[key].shape[-1] == len(KINDS[key]) for key in x)


def test_level_profiles_mean_0_std_1_on_the_training_days():
    days = [with_level_profiles(make_day(200, 23), 24), with_level_profiles(make_day(100, 25), 26)]
    norm = Normalizer().fit(days)
    out = [norm.transform(day) for day in days]
    for key in LEVEL_PROFILES:
        y = np.concatenate([o[key].reshape(-1, 2) for o in out]).astype(float)
        assert y.mean(axis=0) == pytest.approx([0.0, 0.0], abs=1e-5)
        assert y.std(axis=0) == pytest.approx([1.0, 1.0], abs=1e-5)


def test_level_profiles_have_their_own_statistics():
    """ the profile of a level has less volume per bin than the hour: its own mean, not the one of the hour """
    norm = Normalizer().fit([with_level_profiles(make_day(100, 27), 28)])
    assert norm.mean['short_profile'][0] < norm.mean['profile'][0]
    assert norm.mean['long_profile'][0] < norm.mean['profile'][0]


def test_fit_needs_the_same_inputs_on_all_days():
    with pytest.raises(ValueError):
        Normalizer().fit([with_level_profiles(make_day(10, 29), 30), make_day(10, 31)])


def test_transform_needs_the_fitted_inputs():
    plain, levels = make_day(10, 32), with_level_profiles(make_day(10, 33), 34)
    with pytest.raises(ValueError):
        Normalizer().fit([plain]).transform(levels)
    with pytest.raises(ValueError):
        Normalizer().fit([levels]).transform(plain)


def test_a_saved_normalizer_loads_and_transforms_the_same():
    """ pickle keeps only mean and std: inputs and kinds come from the class, so normalizers saved before still load """
    day = with_level_profiles(make_day(30, 35), 36)
    norm = Normalizer().fit([day])
    loaded = pickle.loads(pickle.dumps(norm))
    assert set(vars(loaded)) == {'mean', 'std'}
    expected, got = norm.transform(day), loaded.transform(day)
    assert list(got) == list(expected)
    assert all(np.array_equal(got[key], expected[key]) for key in expected)



def make_footprint_day(n: int, seed: int, spread: tuple = (0.2, 1.0, 0.6)) -> dict[str, np.ndarray]:
    """ a day of the footprint data set: three profiles (n, 31, 2), volume shares with sum 1, delta shares
    between -volume and +volume, spread by profile; label, atr and thr are no inputs """
    rng = np.random.default_rng(seed)
    day = {'index': np.arange(n), 'label': rng.integers(0, 3, n), 'atr': rng.exponential(5, n), 'thr': rng.random(n)}
    for key, s in zip(FOOTPRINT, spread):
        volume = rng.exponential(1.0, (n, 31))
        volume /= volume.sum(axis=1, keepdims=True)
        delta = volume * rng.uniform(-s, s, (n, 31))
        day[key] = np.stack([volume, delta], axis=2).astype(np.float32)
    return day


def test_compress_keeps_shares():
    x = np.array([[0.25, -0.1], [0.75, 0.3]])
    assert compress(x, [SHARE, SHARE]).tolist() == x.tolist()


def test_footprint_inputs_in_the_order_of_the_network():
    """ only the three profiles: label, atr and thr of the data set are no inputs """
    day = make_footprint_day(3, 40)
    x = footprint_inputs(day)
    assert list(x) == ['hour', 'short', 'long']
    assert all(x[key] is day[key] for key in x)


def test_footprint_normalizer_mean_0_std_1_on_the_training_days():
    days = [make_footprint_day(200, 41), make_footprint_day(100, 42)]
    norm = FootprintNormalizer().fit(days)
    out = [norm.transform(day) for day in days]
    assert list(out[0]) == FOOTPRINT
    for key in FOOTPRINT:
        y = np.concatenate([o[key].reshape(-1, 2) for o in out]).astype(float)
        assert y.mean(axis=0) == pytest.approx([0.0, 0.0], abs=1e-5)
        assert y.std(axis=0) == pytest.approx([1.0, 1.0], abs=1e-5)
        assert out[0][key].shape == (200, 31, 2) and out[0][key].dtype == np.float32


def test_footprint_normalizer_only_shifts_and_scales_the_shares():
    """ no log: (share - mean) / std with the mean and std of the column over all examples and bins """
    day = make_footprint_day(100, 43)
    out = FootprintNormalizer().fit([day]).transform(day)
    for key in FOOTPRINT:
        x = day[key].reshape(-1, 2).astype(float)
        expected = (day[key] - x.mean(axis=0)) / x.std(axis=0)
        assert out[key] == pytest.approx(expected, abs=1e-4)


def test_footprint_normalizer_keeps_the_shape_of_the_profile():
    """ the same shift and scale for every bin: the bin with the most volume stays the same """
    day = make_footprint_day(100, 44)
    out = FootprintNormalizer().fit([day]).transform(day)
    for key in FOOTPRINT:
        assert (out[key][..., 0].argmax(axis=1) == day[key][..., 0].argmax(axis=1)).all()


def test_footprint_normalizer_statistics_per_profile():
    """ the delta of the hour spreads less than the delta of the levels: each profile has its own std """
    norm = FootprintNormalizer().fit([make_footprint_day(200, 45, spread=(0.1, 1.0, 0.5))])
    assert norm.std['hour'][1] < norm.std['long'][1] < norm.std['short'][1]


def test_footprint_normalizer_needs_a_day_of_the_footprint_data_set():
    """ short and long are candles in the data set of the pyramid: a day of it has no hour profile """
    with pytest.raises(KeyError):
        FootprintNormalizer().fit([make_day(10, 46)])
    with pytest.raises(KeyError):
        Normalizer().fit([make_footprint_day(10, 47)])


def test_a_saved_footprint_normalizer_loads_and_transforms_the_same():
    day = make_footprint_day(30, 48)
    norm = FootprintNormalizer().fit([day])
    loaded = pickle.loads(pickle.dumps(norm))
    assert isinstance(loaded, FootprintNormalizer) and set(vars(loaded)) == {'mean', 'std'}
    expected, got = norm.transform(day), loaded.transform(day)
    assert all(np.array_equal(got[key], expected[key]) for key in FOOTPRINT)


PRICES = 5                                      # open, high, low, close and average come first in scaled_sequence()


def make_atr_free_day(n: int, seed: int, spread: tuple = (1.0, 0.6)) -> dict[str, np.ndarray]:
    """ a day of the data set of the candles without scale: short and long level (n, 29, 7) with the prices
    between 0 and 1, volume shares with sum 1 and delta shares between -volume and +volume, spread by level,
    and the three profiles of the footprint; index, label, phase, atr and thr are no inputs """
    rng = np.random.default_rng(seed)
    day = {'index': np.arange(n), 'label': rng.integers(0, 3, n), 'phase': rng.integers(1, 6, n),
           'atr': rng.exponential(5, n), 'thr': rng.random(n)}
    for key, s in zip(('short', 'long'), spread):
        volume = rng.exponential(1.0, (n, 29))
        volume /= volume.sum(axis=1, keepdims=True)
        delta = volume * rng.uniform(-s, s, (n, 29))
        day[key] = np.concatenate([rng.random((n, 29, PRICES)), volume[..., None], delta[..., None]],
                                  axis=2).astype(np.float32)
    footprint = make_footprint_day(n, seed + 1)
    day.update(profile=footprint['hour'], short_profile=footprint['short'], long_profile=footprint['long'])
    return day


def test_atr_free_kinds_follow_the_columns_of_scaled_sequence():
    assert SCALED_SEQUENCE_COLUMNS == ['open', 'high', 'low', 'close', 'average', 'volume', 'delta']
    assert ATR_FREE_KINDS['short'] == ATR_FREE_KINDS['long'] == [PRICE] * PRICES + [SHARE, SHARE]
    assert all(ATR_FREE_KINDS[key] == [SHARE, SHARE] for key in ['profile', 'short_profile', 'long_profile'])


def test_atr_free_inputs_in_the_order_of_the_network():
    """ the two levels and the three profiles, no spans; index, label, phase, atr and thr are no inputs """
    day = make_atr_free_day(3, 50)
    x = atr_free_inputs(day)
    assert list(x) == ATR_FREE == ['short', 'long', 'profile', 'short_profile', 'long_profile']
    assert all(x[key] is day[key] for key in x)


def test_atr_free_normalizer_keeps_the_prices():
    day = make_atr_free_day(50, 51)
    out = AtrFreeNormalizer().fit([day]).transform(day)
    for key in ('short', 'long'):
        assert np.array_equal(out[key][..., :PRICES], day[key][..., :PRICES])


def test_atr_free_normalizer_only_shifts_and_scales_the_shares():
    """ no log: (share - mean) / std, with the mean and std of each input over all examples, candles and bins """
    days = [make_atr_free_day(200, 52), make_atr_free_day(100, 53)]
    norm = AtrFreeNormalizer().fit(days)
    out = [norm.transform(day) for day in days]
    for key in ATR_FREE:
        shares = slice(PRICES, None) if key in ('short', 'long') else slice(None)
        x = np.concatenate([day[key][..., shares].reshape(-1, 2) for day in days]).astype(float)
        y = np.concatenate([o[key][..., shares].reshape(-1, 2) for o in out]).astype(float)
        assert y == pytest.approx((x - x.mean(axis=0)) / x.std(axis=0), abs=1e-4)
        assert out[0][key].shape == days[0][key].shape and out[0][key].dtype == np.float32


def test_atr_free_normalizer_statistics_per_level():
    """ the delta shares of the long level spread less than those of the short level: each level has its own std """
    norm = AtrFreeNormalizer().fit([make_atr_free_day(200, 54, spread=(1.0, 0.3))])
    assert norm.std['long'][-1] < norm.std['short'][-1]


def test_atr_free_normalizer_needs_a_day_of_its_data_set():
    """ the footprint data set calls the hour profile hour; the levels of run 4 have 12 and 6 columns """
    with pytest.raises(KeyError):
        AtrFreeNormalizer().fit([make_footprint_day(10, 55)])
    with pytest.raises(ValueError):
        AtrFreeNormalizer().fit([with_level_profiles(make_day(10, 56), 57)])


def test_a_saved_atr_free_normalizer_loads_and_transforms_the_same():
    day = make_atr_free_day(30, 58)
    norm = AtrFreeNormalizer().fit([day])
    loaded = pickle.loads(pickle.dumps(norm))
    assert isinstance(loaded, AtrFreeNormalizer) and set(vars(loaded)) == {'mean', 'std'}
    expected, got = norm.transform(day), loaded.transform(day)
    assert all(np.array_equal(got[key], expected[key]) for key in ATR_FREE)
