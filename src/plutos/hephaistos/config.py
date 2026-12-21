#
# hephaistos/config.py
#

import os
from pathlib import Path
from . import models

START_OFFSET = 10 * 60 # don't begin trading bevor this offset in seconds since start of the session
MIN_PROFIT_RISK_RATIO = 1.0 # an entry is a target, if its trade earns more than this multiple of its initial risk

HEPHAISTOS_DIR = Path(os.environ.get('HEPHAISTOS_DIR', '.'))
TRAINING_DIR   = HEPHAISTOS_DIR/'training'
EVAL_DIR       = HEPHAISTOS_DIR/'eval'
TEST_DIR       = HEPHAISTOS_DIR/'test'
PYRAMID_DIR    = HEPHAISTOS_DIR/'pyramid'   # data set of the pattern recognition (N038)

MODEL_PATH = Path(models.__file__).resolve().parent

P_THRESHOLD_SHORT = 0.0 # 0: always a signal, kairos trades without the model
P_THRESHOLD_LONG  = 0.0 # 1: never a signal
