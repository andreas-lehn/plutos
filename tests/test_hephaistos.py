#
# Test Hephaistos
#

import pandas as pd
from plutos.hephaistos import config
from plutos.hephaistos import core
from plutos.hephaistos.core import FeatureGenerator, Hephaistos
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
