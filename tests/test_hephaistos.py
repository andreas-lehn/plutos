#
# Test Hephaistos
#

import pandas as pd
from plutos.hephaistos import config
from plutos.hephaistos import core
from plutos.hephaistos.core import FeatureGenerator, Hephaistos
from plutos.chart import Chart
from plutos import marketdata
from pathlib import Path
import pytest


def test_data_path():
    dir =  Path('another/path')
    correct = Path('my_path/SYM_1968-05-08_trades.dbn')
    assert FeatureGenerator.data_path(correct, dir) == dir/Path('training/SYM_1968-05-08_features.csv')

    incorrect = Path('my_path/SYM_2005-04-10.dbn')
    with pytest.raises(ValueError):
        FeatureGenerator.data_path(incorrect, dir)


@pytest.mark.parametrize('p_long, p_short, signal', [
    (0.0,  0.0,   0),
    (0.4,  0.0,   1),     # threshold reached
    (0.39, 0.0,   0),
    (0.0,  0.4,  -1),
    (0.5,  0.5,   0),     # conflict: no signal at all
    (0.41, 0.46,  0),     # candle 4676 on 2026-10-01
])
def test_signal(monkeypatch, p_long, p_short, signal):
    monkeypatch.setattr(config, 'P_THRESHOLD_LONG', 0.4)
    monkeypatch.setattr(config, 'P_THRESHOLD_SHORT', 0.4)
    assert Hephaistos.signal(p_long, p_short) == signal


def test_models_are_assigned_to_their_side(monkeypatch):
    """ the long model must deliver p_long and the short model p_short """
    monkeypatch.setattr(core, 'load_model', lambda model, target_name: setattr(model, 'target_name', target_name))
    hephaistos = Hephaistos()
    assert hephaistos.model_short.target_name == 'short'
    assert hephaistos.model_long.target_name == 'long'


def collect_features(lows: list, volumes: list) -> list:
    """ the feature sets collected while a chart with one candle per low is built up """
    chart = Chart(candle_size=1)
    features = FeatureGenerator()
    chart.register_callback(features.on_candle)
    for i, (low, volume) in enumerate(zip(lows, volumes)):
        chart.append(marketdata.make_sample('2026-10-15', i, low, [volume, volume, volume]))
    return [feature_set for _, feature_set in features.feature_sets]


def test_features_do_not_look_into_the_future(monkeypatch):
    """ the features of a candle are the same, whatever happens after it """
    monkeypatch.setattr(config, 'START_OFFSET', 9)     # feature sets start with candle 10
    lows    = [100, 101, 103, 102, 104, 106, 105, 107, 108, 106, 109, 111, 110]
    volumes = [  1,   2,   1,   3,   2,   1,   2,   4,   1,   2,   3,   6,   3]

    past        = collect_features(lows, volumes)
    with_future = collect_features(lows + [150, 170, 190], volumes + [50, 70, 90])

    assert [f['index'] for f in past] == [10, 11, 12]
    assert with_future[:3] == past


def test_features_are_relative_to_the_previous_candle(monkeypatch):
    monkeypatch.setattr(config, 'START_OFFSET', 9)
    lows    = [100, 101, 103, 102, 104, 106, 105, 107, 108, 106, 109, 111, 110]
    volumes = [  1,   2,   1,   3,   2,   1,   2,   4,   1,   2,   3,   6,   3]
    candle_11 = collect_features(lows, volumes)[1]
    assert candle_11['volume_1']  == pytest.approx((6 - 3) / 3)
    assert candle_11['average_1'] == pytest.approx((112 - 110) / 110)
