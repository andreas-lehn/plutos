#
# hephaistos/config.py
#

import os
from pathlib import Path
from . import models

START_OFFSET = 10 * 60 # don't begin trading bevor this offset in seconds since start of the session
TREND_LENGTH = 5 # length of trend (in candles) to be labeled
PROFIT       = 12 # profit to be achieved (in ticks)
WINDOW_SIZE  = 5 # size of window in candles. Used by tripple barrier labeler and trade labeler
LOOK_BACK    = 2
LOOK_AHEAD   = 2 # amount of candles to look ahead
MIN_PROFIT_RISK_RATIO = 1.0 # an entry is a target, if its trade earns more than this multiple of its initial risk

HEPHAISTOS_DIR = Path(os.environ.get('HEPHAISTOS_DIR', '.'))
TRAINING_DIR   = HEPHAISTOS_DIR/'training'
EVAL_DIR       = HEPHAISTOS_DIR/'eval'
TEST_DIR       = HEPHAISTOS_DIR/'test'

MODEL_PATH = Path(models.__file__).resolve().parent

PROBABILITY_THRESHOLD = 0.30 # threshold probability for trades
P_THRESHOLD_SHORT = 0.0 # 0: always a signal, kairos trades without the model
P_THRESHOLD_LONG  = 0.0 # 1: never a signal
