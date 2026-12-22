import numpy as np
import pytest

from plutos.hephaistos.normalize import compress, inputs, Normalizer, KINDS, PRICE, LOG, SIGNED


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
    for key, kinds in KINDS.items():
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
    for key in KINDS:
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
