#
# hephaistos/config.py
#

import os
from pathlib import Path
from . import models

START_OFFSET = 10 * 60 # don't begin trading bevor this offset in seconds since start of the session
CANDLE_SIZE  = 12 # size of a candle
TREND_LENGTH = 5 # length of trend (in candles) to be labeled
PROFIT       = 12 # profit to be achieved (in ticks)
WINDOW_SIZE  = 5 # size of window in candles. Used by tripple barrier labeler and trade labeler
MAX_SWING_AGE = 5 # max age of swing low/high
MIN_SWING_DISTANCE_ATR = 0.5 # close must already be this far (in ATR) away from the swing: trend continuation, not trend start
MAX_RISK_ATR = 2.0 # max distance (in ATR) of close to the initial stop loss: beyond, the trend has mostly run
LOOK_BACK    = 2
LOOK_AHEAD   = 2 # amount of candles to look ahead
TREND_FACTOR = 0.00004 #
WIN_FACTOR   = 1.2 * TREND_FACTOR

STOP_LOSS_ADAPTION_FACTOR = 0.5 # stop loss adaption factor
STOP_LOSS_ADAPTION_DELAY  = 3   # delay befor stop loss is adapted
TRAIL_MIN_DISTANCE_ATR    = 1.5 # trailed stop loss keeps this distance (in ATR at entry) to high (short) / low (long)
SWING_STOP_BUFFER_ATR     = 0.25 # trailed stop loss is placed this distance (in ATR at entry) beyond a new swing

# no new trades in volatile or illiquid phases (analysis of 12s candle ranges, 44 days, Dec 2026)
# (first, last + 1) candle index; computed from (hours * 60 + minutes) * 60 seconds since session start (17:00 Chicago)
TRADING_LOCKS = [
    (                    0,            15  * 60 // CANDLE_SIZE),  # 17:00 - 17:15  session open: 2.4x range at 17:00, calm from 17:07
    ((15 * 60 + 20) * 60 // CANDLE_SIZE, (17 * 60) * 60 // CANDLE_SIZE),  # 08:20 - 10:00  Nasdaq open 8:30 (9:30 New York)
    ((21 * 60 + 45) * 60 // CANDLE_SIZE, (23 * 60) * 60 // CANDLE_SIZE),  # 14:45 - 16:00  New York close 15:00 (closing auction
                                                                          #                from 14:50), afterwards thin market
]


DATABENTO_DIR  = Path(os.environ.get('DATABENTO_DIR', '.'))

HEPHAISTOS_DIR = Path(os.environ.get('HEPHAISTOS_DIR', '.'))
TRAINING_DIR   = HEPHAISTOS_DIR/'training'
EVAL_DIR       = HEPHAISTOS_DIR/'eval'
TEST_DIR       = HEPHAISTOS_DIR/'test'

MODEL_PATH = Path(models.__file__).resolve().parent

PROBABILITY_THRESHOLD = 0.30 # threshold probability for trades
P_THRESHOLD_SHORT = 0.40
P_THRESHOLD_LONG  = 0.40
