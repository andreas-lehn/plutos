#
# hephaistos/config.py
#

import os
from pathlib import Path
from . import models

START_OFFSET = 10 * 60 # don't begin trading bevor this offset in seconds since start of the session
CANDLE_SIZE  = 12 # size of a candle
TREND_LENGTH = 5 # length of trend (in candles) to be labeled
RISK         = 48 # maximum risk to be taken (in ticks)
PROFIT       = 12 # profit to be achieved (in ticks)
WINDOW_SIZE  = 5 # size of window in candles. Used by tripple barrier labeler and trade labeler
MIN_SWING_DISTANCE = 0.4 * RISK # min distance to swing low/high
MAX_SWING_AGE = 5 # max age of swing low/high
LOOK_BACK    = 2
LOOK_AHEAD   = 2 # amount of candles to look ahead
TREND_FACTOR = 0.00004 #
WIN_FACTOR   = 1.2 * TREND_FACTOR

STOP_LOSS_ADAPTION_FACTOR = 0.5 # stop loss adaption factor
STOP_LOSS_ADAPTION_DELAY  = 3   # delay befor stop loss is adapted
TRAIL_MIN_DISTANCE_ATR    = 1.5 # trailed stop loss keeps this distance (in ATR at entry) to high (short) / low (long)

# no trading around the start of the Nasdaq session: too volatile and unpredictable
# all values in seconds since start of the CME session (17:00 Chicago time)
NASDAQ_OPEN        = (15 * 60 + 30) * 60  # Nasdaq opens 8:30 Chicago time (9:30 New York)
LOCK_BEFORE_NASDAQ = 10 * 60              # trading lock starts this time before Nasdaq open
LOCK_AFTER_NASDAQ  = 90 * 60              # trading lock ends this time after Nasdaq open (10:00 Chicago time)


DATABENTO_DIR  = Path(os.environ.get('DATABENTO_DIR', '.'))

HEPHAISTOS_DIR = Path(os.environ.get('HEPHAISTOS_DIR', '.'))
TRAINING_DIR   = HEPHAISTOS_DIR/'training'
EVAL_DIR       = HEPHAISTOS_DIR/'eval'
TEST_DIR       = HEPHAISTOS_DIR/'test'

MODEL_PATH = Path(models.__file__).resolve().parent

PROBABILITY_THRESHOLD = 0.30 # threshold probability for trades
P_THRESHOLD_SHORT = 0.40
P_THRESHOLD_LONG  = 0.40
