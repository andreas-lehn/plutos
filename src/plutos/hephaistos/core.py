#
# Hephaistos is the AI Trader of Plutos
#

import os
import csv
import click
from pathlib import Path
import pandas as pd
import numpy as np
import xgboost as xgb
import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_curve,  average_precision_score, confusion_matrix

from .. import marketdata
from ..chart import Candle, Chart, MarketModel

from . import datasetcategory
from . import labeler
from . import config


class PositionManager:
    """ manages an imagined position based on the candles of a chart

    The position manager decides at the end of each candle
    whether to enter, to stay in or to leave a position.
    It writes its decisions into the candle, so they can be visualized:

     * `contracts`  number of contracts at the end of the candle: > 0 (long), < 0 (short), 0 (flat)
     * `stop_loss`  absolute stop loss price in ticks, None if flat
     * `entry`      True if a position is entered at the end of this candle
     * `exit`       True if the position was stopped out within this candle
     * `locked`     True if trading is locked (see config.TRADING_LOCKS): no new position is entered

    The position is imagined: it is not known what the broker really executes.
    An entry is assumed to be executed at the beginning of the next candle.
    A stop out is assumed if the low (long) or high (short) of a candle crosses the stop loss.
    While trading is locked, no new position is entered. An open position goes on as usual.
    """

    FIELDNAMES = ['contracts', 'stop_loss', 'entry', 'exit', 'locked']

    def __init__(self):
        self.contracts: int = 0         # > 0 = long, < 0 = short, 0 = flat (today always 1 contract)
        self.stop_loss: int = None      # absolute stop loss price in ticks
        self.candles_in_position = 0    # number of candles since entry
        self.min_distance: int = 0      # min distance of a trailed stop loss to low (long) / high (short)
        self.swing_buffer: int = 0      # distance of a trailed stop loss beyond a new swing

    @property
    def is_flat(self) -> bool:
        return self.contracts == 0

    def on_candle(self, candle: Candle, chart: Chart):
        """ process a candle and update the position """
        candle.entry, candle.exit = False, False
        candle.locked = PositionManager.is_trading_locked(candle)

        if not self.is_flat:
            self.candles_in_position += 1
            if self.is_stopped_out(candle):
                self.leave()
                candle.exit = True
            else:
                self.trail_stop_loss(candle)

        if self.is_flat and not candle.exit and not candle.locked:
            self.try_entry(candle, chart)
            candle.entry = not self.is_flat

        candle.contracts = self.contracts
        candle.stop_loss = self.stop_loss

    @staticmethod
    def is_trading_locked(candle: Candle) -> bool:
        """ True if the candle lies within one of the trading locks (config.TRADING_LOCKS, candle indices) """
        return any(first <= candle.index < end for first, end in config.TRADING_LOCKS)

    def is_stopped_out(self, candle: Candle) -> bool:
        """ True if the price crossed the stop loss within the candle """
        if self.contracts > 0:
            return candle.low < self.stop_loss
        return candle.high > self.stop_loss

    def leave(self):
        self.contracts = 0
        self.stop_loss = None
        self.candles_in_position = 0
        self.min_distance = 0
        self.swing_buffer = 0

    def enter(self, contracts: int, stop_loss: int, atr: float):
        """ enter a position; distances for trailing the stop loss are fixed with the ATR at entry """
        self.contracts, self.stop_loss = contracts, stop_loss
        self.min_distance = round(config.TRAIL_MIN_DISTANCE_ATR * atr)
        self.swing_buffer = round(config.SWING_STOP_BUFFER_ATR * atr)

    def try_entry(self, candle: Candle, chart: Chart):
        """ enter a position if the model gives a signal and an entry is possible (see entry_stop_loss)

        No entry at all if the model signals long and short at the same time,
        regardless of whether an entry would be possible on either side.
        """
        signal_long  = candle.p_long  >= config.P_THRESHOLD_LONG
        signal_short = candle.p_short >= config.P_THRESHOLD_SHORT
        if signal_long and signal_short:
            return

        side = 1 if signal_long else -1 if signal_short else 0
        if side:
            stop_loss = PositionManager.entry_stop_loss(side, candle, chart)
            if stop_loss is not None:
                self.enter(side, stop_loss, candle.atr)

    @staticmethod
    def entry_stop_loss(contracts: int, candle: Candle, chart: Chart) -> int | None:
        """ the initial stop loss if an entry long (contracts > 0) or short is possible, else None

        Ignores the model signal and trading locks. An entry is possible if
          - the swing is young (MAX_SWING_AGE): the trend has just started, we want to join it early,
          - the close is already MIN_SWING_DISTANCE_ATR times the ATR away from the swing:
            we join a trend continuation, not a trend start,
          - the risk to the initial stop loss (see initial_stop_loss) is positive and at most
            MAX_RISK_ATR times the ATR: beyond, the trend has mostly run.
        """
        if contracts > 0:
            age, distance = candle.swing_low_age, candle.close - candle.swing_low
        else:
            age, distance = candle.swing_high_age, candle.swing_high - candle.close
        if age > config.MAX_SWING_AGE or distance < config.MIN_SWING_DISTANCE_ATR * candle.atr:
            return None
        stop_loss = PositionManager.initial_stop_loss(contracts, candle, chart)
        if not 0 < (candle.close - stop_loss) * contracts <= config.MAX_RISK_ATR * candle.atr:
            return None
        return stop_loss

    @staticmethod
    def initial_stop_loss(contracts: int, candle: Candle, chart: Chart) -> int:
        """ the lowest low (long) or highest high (short) since the last swing

        Usually this is the swing itself. But candles after the swing may already have
        gone beyond it (e.g. a wick of the signal candle), before a new swing is detected.
        chart[-1] is the current candle, chart[-age] the first candle after the swing.
        """
        if contracts > 0:
            recent = [chart[-1 - i].low for i in range(min(candle.swing_low_age, len(chart)))]
            return min([candle.swing_low] + recent)
        else:
            recent = [chart[-1 - i].high for i in range(min(candle.swing_high_age, len(chart)))]
            return max([candle.swing_high] + recent)

    def trail_stop_loss(self, candle: Candle):
        """ trail the stop loss (see N032)

         1. The stop loss follows the latest swing low (long) or swing high (short),
            placed SWING_STOP_BUFFER_ATR times the ATR at entry beyond the swing.
         2. After STOP_LOSS_ADAPTION_DELAY candles in position, the stop loss
            additionally follows the low (long) or high (short) of the candle,
            filtered with STOP_LOSS_ADAPTION_FACTOR.

        The stop loss is only moved in the direction of profit, never widened,
        and it always stays on the safe side of the close of the candle.
        The adaption to the low/high (2.) keeps a min distance to the low (long) or high (short)
        of the candle: TRAIL_MIN_DISTANCE_ATR times the ATR at entry. Typical counter moves
        within a trend shall not stop us out. A new swing (1.) is followed without min distance.
        """
        if self.contracts > 0:
            swing = candle.swing_low - self.swing_buffer
        else:
            swing = candle.swing_high + self.swing_buffer
        self.move_stop_loss(swing, candle, min_distance=0)

        if self.candles_in_position >= config.STOP_LOSS_ADAPTION_DELAY:
            extreme = candle.low if self.contracts > 0 else candle.high
            f = config.STOP_LOSS_ADAPTION_FACTOR
            self.move_stop_loss(round(f * extreme + (1 - f) * self.stop_loss), candle, self.min_distance)

    def move_stop_loss(self, candidate: int, candle: Candle, min_distance: int):
        """ move the stop loss to candidate if it is in the direction of profit, on the safe side
            of the close and at least min_distance away from the low (long) or high (short) of the candle """
        if self.contracts > 0 and self.stop_loss < candidate < candle.close \
                and candidate <= candle.low - min_distance:
            self.stop_loss = candidate
        elif self.contracts < 0 and candle.close < candidate < self.stop_loss \
                and candidate >= candle.high + min_distance:
            self.stop_loss = candidate


class Hephaistos:

    FIELDNAMES = ['p_short', 'p_long']

    def __init__(self):
        self.model_long, self.model_short = load_models()

 
    def on_candle(self, candle: Candle, chart: Chart):
        """ predict probalities for long, neutral, short """
        p_long, p_short = 0.0, 0.0
        if candle.index > config.START_OFFSET // candle.size:
            feature_set = FeatureGenerator.feature_set(candle, chart)
            df = pd.DataFrame([feature_set])
            p_short = self.model_short.predict_proba(df)[0][1]
            p_long  = self.model_long.predict_proba(df)[0][1]

        candle.p_short = p_short
        candle.p_long  = p_long

    def simulate(file, num_candles: int = None): # pragma: no cover
        main_chart = Chart(config.CANDLE_SIZE)
        model = MarketModel()
        model.charts.append(main_chart)
        hephaistos = Hephaistos()
        main_chart.register_callback(hephaistos.on_candle)
        pos_man = PositionManager()
        main_chart.register_callback(pos_man.on_candle)
        model.simulate_file(file, num_candles * config.CANDLE_SIZE if num_candles else marketdata.SECONDS_OF_DAY)
        return main_chart


def relative_change(value, base):
    """ calculates the relative change of value to base """
    return (value - base) / base if base != 0 else 0


def delta_change(v_0, v_1, v_2):
    """ calculates the acceleration a value """
    return relative_change(v_0, v_1) - relative_change(v_1, v_2)


class FeatureGenerator:
    """ delivers a feature set for each candle in a chart """

    def __init__(self, chart: Chart):
        self.chart = chart

    def feature_set(candle: Candle, chart: Chart):
        """ creates feature set of a candle """
        if candle.index <= config.START_OFFSET // candle.size:
            """ no feature set will be calculated before START_OFFSET in seconds """
            return None

        data = dict()
        low = candle.low
        average = candle.average
        high = candle.high
        ema_fast = candle.ema_fast
        ema_slow = candle.ema_slow
        ema_spread = candle.ema_spread
        volume = candle.volume
        data['index'] = candle.index
        #data['open']  = relative_change(candle.open, average)
        #data['low']   = relative_change(candle.low, average)
        #data['high']  = relative_change(candle.high, average)
        data['close'] = relative_change(candle.close, average)

        data['atr']   = candle.atr / average
        #data['range'] = candle.range / candle.atr
        #data['delta'] = candle.delta / candle.atr
        
        #data['ema_fast']   = relative_change(ema_fast, average)
        data['ema_slow']   = relative_change(ema_slow, average)
        #data['ema_spread'] = candle.ema_spread / candle.ema_slow
        
        data['swing_low']     = relative_change(candle.pivot_low, average)   # feature name kept for compatibility with trained models
        #data['swing_low_age'] = candle.swing_low_age
        #data['swing_low_dt']  = candle.swing_low_dt
        
        data['swing_high']     = relative_change(candle.pivot_high, average)  # feature name kept for compatibility with trained models
        #data['swing_high_age'] = candle.swing_high_age
        #data['swing_high_dt']  = candle.swing_high_dt

        #data['close_to_swing_low']  = relative_change(candle.swing_low, candle.close)
        #data['close_to_swing_high'] = relative_change(candle.swing_high, candle.close)
        #data['high_to_swing_high']  = relative_change(candle.swing_high, high)
        #data['low_to_swing_low']    = relative_change(candle.swing_low, low)

        candle_1 = chart[-2]
        low_1 = candle_1.low
        average_1 = candle_1.average
        high_1 = candle_1.high
        ema_fast_1 = candle_1.ema_fast
        ema_slow_1 = candle_1.ema_slow
        ema_spread_1 = candle_1.ema_spread
        volume_1 = candle_1.volume
        #data['open_1']       = relative_change(candle.open, candle_1.open) 
        #data['low_1']        = relative_change(low, low_1)
        data['average_1']    = relative_change(average, average_1)
        #data['high_1']       = relative_change(high, high_1)
        #data['close_1']      = relative_change(candle.close, candle_1.close)
        #data['ema_fast_1']   = relative_change(ema_fast, ema_fast_1)
        data['ema_slow_1']   = relative_change(ema_slow, ema_slow_1)
        #data['ema_spread_1'] = relative_change(ema_spread, ema_spread_1)
        data['volume_1']     = relative_change(volume, volume_1)
        data['impulse']      = abs(average - average_1) / candle.atr
  
        candle_2 = chart[-3]
        low_2 = candle_2.low
        average_2 = candle_2.average
        high_2 = candle_2.high
        ema_fast_2 = candle_2.ema_fast
        ema_slow_2 = candle_2.ema_slow
        ema_spread_2 =candle_2.ema_spread
        volume_2 = candle_2.volume
        #data['low_2']        = relative_change(low, low_2)
        #data['average_2']    = relative_change(average, average_2)
        #data['high_2']       = relative_change(high, high_2)
        #data['ema_fast_2']   = relative_change(ema_fast, ema_fast_2)
        #data['ema_slow_2']   = relative_change(ema_slow, ema_slow_2)
        #data['ema_spread_2'] = relative_change(ema_spread, ema_spread_2)
        #data['volume_2']     = relative_change(volume, volume_2)

        #data['a_low']        = delta_change(low, low_1, low_2)
        data['a_average']    = delta_change(average, average_1, average_2)
        #data['a_high']       = delta_change(high, high_1, high_2)
        #data['a_ema_fast']   = delta_change(ema_fast, ema_fast_1, ema_fast_2)
        data['a_ema_slow']   = delta_change(ema_slow, ema_slow_1, ema_slow_2)
        #data['a_ema_spread'] = delta_change(ema_spread, ema_spread_1, ema_spread_2)
        data['a_volume']     = delta_change(volume, volume_1, volume_2)

        candle_3 = chart[-4]
        average_3 = candle_3.average
        ema_fast_3 = candle_3.ema_fast
        ema_slow_3 = candle_3.ema_slow
        ema_spread_3 = candle_3.ema_spread
        #data['average_3']    = relative_change(average, average_3)
        #data['ema_fast_3']   = relative_change(ema_fast, ema_fast_3) 
        #data['ema_slow_3']   = relative_change(ema_slow, ema_slow_3) 
        #data['ema_spread_3'] = relative_change(ema_spread, ema_spread_3) 

        candle_5 = chart[-6]
        average_5 = candle_5.average
        ema_fast_5 = candle_5.ema_fast
        ema_slow_5 = candle_5.ema_slow
        ema_spread_5 = candle_5.ema_spread
        #data['average_5']    = relative_change(average, average_5)
        #data['ema_fast_5']   = relative_change(ema_fast, ema_fast_5) 
        #data['ema_slow_5']   = relative_change(ema_slow, ema_slow_5) 
        #data['ema_spread_5'] = relative_change(ema_spread, ema_spread_5) 

        candle_9 = chart[-10]
        average_9 = candle_9.average
        ema_fast_9 = candle_9.ema_fast
        ema_slow_9 = candle_9.ema_slow
        ema_spread_9 = candle_9.ema_spread
        #data['average_9']    = relative_change(average, average_9)
        #data['ema_fast_9']   = relative_change(ema_fast, ema_fast_9) 
        #data['ema_slow_9']   = relative_change(ema_slow, ema_slow_9) 
        #data['ema_spread_9'] = relative_change(ema_spread, ema_spread_9) 

        return data

    FEATURE_FIELDNAMES = [
       'index',
       #'open', 'low', 'high',
       'close',
       'atr', #'range', 'delta',
       'ema_slow', #'ema_spread',
       'swing_low', #'swing_low_age', 'swing_low_dt',
       'swing_high', #'swing_high_age', 'swing_high_dt',
       #'close_to_swing_low', 'close_to_swing_high', 'high_to_swing_high', 'low_to_swing_low',
       'average_1', #'high_1', 'close_1', 'ema_fast_1',
       'ema_slow_1', #'ema_spread_1', 
       'volume_1', 'impulse',
       #'low_2', 'average_2', 'high_2', 'ema_fast_2', 'ema_slow_2', 'ema_spread_2', 'volume_2',
       #'a_low', 
       'a_average', #'a_high', 'a_ema_fast', 
       'a_ema_slow', #'a_ema_spread', 
       'a_volume',
       #'average_3', 'ema_fast_3', 'ema_slow_3', 'ema_spread_3',
       #'average_5', 'ema_fast_5', 'ema_slow_5', 'ema_spread_5',
       #'average_9', 'ema_fast_9', 'ema_slow_9', 'ema_spread_9',
    ]

    def append_targets(feature_set: dict, candle: Candle):
        """ append target values to feature set """
        feature_set['pre_short'] = candle.pre_short
        feature_set['pre_long']  = candle.pre_long
        feature_set['target_short'] = candle.target_short
        feature_set['target_long']  = candle.target_long

    TARGET_FIELDNAMES = ['pre_short', 'target_short', 'pre_long', 'target_long']

    def __iter__(self):
        """ iterate through the chart and yield features sets """
        for candle in self.chart:
            feature_set = FeatureGenerator.feature_set(candle, self.chart)
            if not feature_set:
                continue
            FeatureGenerator.append_targets(feature_set, candle)
            yield feature_set


    def data_path(file: Path, dir: Path) -> Path:
        """ generates the path for feature data file from a source file path

        Home directory of file ist 'dir'/[training | eval | test] 
        File name content will be changed to 'features' and suffix to '.csv'
        """
        parts = marketdata.parse_path(file)
        parts['parent'] = dir / datasetcategory.category_path(parts['date'])
        parts['content'] = 'features'
        parts['suffix'] = '.csv'
        return marketdata.assemble_path(parts)


def drop_special_phases(df: pd.DataFrame, candle_size: int = 36):
    # der beginn und das ende einer CME session
    # sowie der beginn der nasdaq session sind spezielle momente,
    # die das training verfälschen.
    # deshalb werden die zeiten hier herausgefiltert.
    # 
    # CME session start:    17:00 h
    # Nasdaq session start:  8:30 h Chicago Time (9:30 h New York time)
    # CME session end:      16:00 h
    # 
    # Filter offset:
    #   00:00 - 00:20   Startphase der CME session
    #   15:20 - 16:00   Startphase der Nasdaq
    #   22:40 - 23:00   Endphase der CME session
    #
    # Das entsprichet den folgenden offsets in anzahl candles:

    CME_START    =            20  * 60 // candle_size + 1
    NASDAQ_START = (15 * 60 + 20) * 60 // candle_size
    NASDAQ_END   = (15 * 60 + 50) * 60 // candle_size + 1
    CME_END      = (22 * 60 + 40) * 60 // candle_size

    drop_rows = np.r_[0:CME_START, NASDAQ_START:NASDAQ_END, CME_END:len(df)]
    df.drop(df.index[drop_rows], inplace=True)


def load_feature_files(files) -> pd.DataFrame: # pragma: no cover
    frames = []
    for file in files:
        df = pd.read_csv(file)
        #drop_special_phases(df)
        frames.append(df)
    return pd.concat(frames, axis=0)


def split_target(df: pd.DataFrame): # pragma: no cover
    """ split target columns from feature values """
    x = df[FeatureGenerator.FEATURE_FIELDNAMES]
    y_short = (df['target_short']).astype(int)
    y_long  = (df['target_long']).astype(int)
    return x, y_short, y_long


def save_model(model: xgb.XGBClassifier, target_name: str) -> Path:
    """ saves a model in models package with target_name as name """
    file_name = config.MODEL_PATH/(target_name + '.json')
    model.save_model(file_name)
    return file_name


def load_model(model: xgb.XGBClassifier, target_name: str) -> Path:
    """ loads a model from models package with target_name as name """
    file_name = config.MODEL_PATH/(target_name + '.json')
    model.load_model(file_name)
    return file_name


def fit_target(target_name: str, X_train, y_train, X_eval, y_eval):
    click.echo(f"fitting model for target '{target_name}'...")
    model = xgb.XGBClassifier(
        early_stopping_rounds=25,
        n_estimators = 1500,
        learning_rate = 0.01,
        max_depth = 3,
        colsample_bytree = 0.8,
        min_child_samples=100,
        random_state = 42,
    )
    model.fit(X_train, y_train, eval_set=[(X_eval, y_eval)], verbose=True)
    file_name = save_model(model, target_name)
    click.echo(f"model written to '{file_name}'\n")
    return model


@click.command('fit')
@click.option(
    '-t', '--training-dir',
    type=click.Path(file_okay=False, dir_okay=True, exists=True, path_type=Path),
    help="directory with training files (*_hephaistos.csv), default='training'",
)
@click.option(
    '-e', '--eval-dir',
    type=click.Path(file_okay=False, dir_okay=True, exists=True, path_type=Path),
    help="directory with evaluation files (*_hephaistos.csv), default='eval'",
)
def fit_cmd(training_dir: Path, eval_dir: Path): #pragma: no cover
    """ fit the model to training data """
    print('Fitting a model to training data...')

    if not training_dir:
        training_dir = config.TRAINING_DIR
    click.echo(f"training dir: {training_dir}")

    training_files = [f for f in training_dir.glob("*_features.csv") if f.is_file()]
    df_training = load_feature_files(training_files)

    if not eval_dir:
        eval_dir = config.EVAL_DIR
    click.echo(f"eval dir: {eval_dir}")

    eval_files = [f for f in eval_dir.glob("*_features.csv") if f.is_file()]
    df_eval = load_feature_files(eval_files)

    # fit short
    X_train, y_short, _ = split_target(df_training[df_training['pre_short']])
    X_eval, y_eval_short, _ = split_target(df_eval[df_eval['pre_short']])
    model_short = fit_target('short', X_train, y_short, X_eval, y_eval_short)

    # fit long
    X_train, _, y_long = split_target(df_training[df_training['pre_long']])
    X_eval, _, y_eval_long = split_target(df_eval[df_eval['pre_long']])
    model_long  = fit_target('long',  X_train, y_long,  X_eval, y_eval_long)

    df_features = pd.DataFrame({
        "feature": X_train.columns, 
        "short [%]": model_short.feature_importances_ * 100,
        "long [%]":  model_long.feature_importances_ * 100,
    })
    df_features['max [%]'] = df_features[['short [%]', 'long [%]']].max(axis=1)
    df_features = df_features.sort_values(by="max [%]", ascending=False).reset_index(
        drop=True
    )
    click.secho("Feature importance:", bold=True)
    click.echo(df_features.to_string(index=False, float_format="{:.2f}%".format))
    click.echo()

def load_models():
    model_short, model_long, model_trade = xgb.XGBClassifier(), xgb.XGBClassifier(), xgb.XGBClassifier()
    load_model(model_short, 'short')
    load_model(model_long, 'long')
    return model_short, model_long

@click.command()
@click.option(
    '-t', '--test-dir',
    type=click.Path(dir_okay=True, file_okay=False, exists=True, path_type=Path),
    help='directory with files to compute precision recall'
)
def prec_recall(test_dir: Path):
    """ calculate precision reacall for long signals """
    if not test_dir:
        test_dir = config.TEST_DIR

    click.echo(f"Precision recall based on models in '{config.MODEL_PATH}' for files in '{test_dir}'")

    model_short, model_long = load_models()
    df = load_feature_files(test_dir.glob('*_features.csv'))

    X, y_short, _ = split_target(df[df['pre_short']])
    proba_short = model_short.predict_proba(X)[:,1]

    X, _, y_long = split_target(df[df['pre_long']])
    proba_long = model_long.predict_proba(X)[:,1]

    # Precision und Recall für alle möglichen Schwellenwerte berechnen
    prec_short, _, thres_short = precision_recall_curve(y_short, proba_short)
    prec_long, _, thres_long = precision_recall_curve(y_long, proba_long)
    ap_short = average_precision_score(y_short, proba_short)
    ap_long = average_precision_score(y_long, proba_long)

    plt.figure(figsize=(9, 6))
    plt.plot(thres_short, prec_short[:-1], label=f'short precision', color='red', linewidth=2)
    plt.plot(thres_long,  prec_long[:-1],  label=f'long precision',  color='green', linewidth=2)

    # Optional: Zufalls-Baselines (Anteil der positiven Labels im Testset)
    plt.axhline(y_short.mean(), color='red', linestyle='--', alpha=0.4, label=f'Short Baseline ({y_short.mean():.2%})')
    plt.axhline(y_long.mean(), color='green', linestyle='--', alpha=0.4, label=f'Long Baseline ({y_long.mean():.2%})')

    plt.title('precision recall curve')
    plt.xlabel('recall')
    plt.ylabel('precision')
    plt.xlim([0.0, 1.0])
    plt.ylim([0.0, 1.05])
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()


@click.command('prepare')
@click.option('-s', '--source-dir', type=click.Path(exists=True, path_type=Path), help='dir with historical data in Databento native file (.dbn)')
@click.option('-o', '--out-dir', type=click.Path(), help="directory where to put the output files")
def prepare_cmd(source_dir: Path, out_dir: Path):  #pragma: no cover
    """ prepare training data from historical data """
    click.echo(f'Generating training data...')

    if not source_dir:
        source_dir = config.DATABENTO_DIR
    click.echo(f'Source directory: {source_dir}')

    if not out_dir:
        out_dir = config.HEPHAISTOS_DIR
    click.echo(f'Output directory: {out_dir}')

    for path in datasetcategory.CATEGORY:
        (out_dir/path).mkdir(parents=True, exist_ok=True)

    for path in source_dir.glob("*.dbn"):
        main_chart = Chart(candle_size=config.CANDLE_SIZE)
        model = MarketModel()
        model.charts.append(main_chart)
        model.simulate_file(path)
        labeler.label(main_chart)
        features = FeatureGenerator(main_chart)
        with open(FeatureGenerator.data_path(path, out_dir), "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FeatureGenerator.FEATURE_FIELDNAMES + FeatureGenerator.TARGET_FIELDNAMES)
            writer.writeheader()
            for feature_set in features:
                writer.writerow(feature_set)


@click.command('predict')
@click.option(
    '-t', '--test-dir',
    type=click.Path(dir_okay=True, file_okay=False, exists=True, path_type=Path),
    help='directory with files to compute precision recall'
)
def predict_cmd(test_dir: Path): # pragma: no cover
    """ predict based on a given model """

    if not test_dir:
        test_dir = config.TEST_DIR
    click.echo(f"Precision recall based on models in '{config.MODEL_PATH}' for files in '{test_dir}'")

    df = load_feature_files(test_dir.glob('*_features.csv'))
    X_short, y_short, _ = split_target(df[df['pre_short']])
    X_long,  _,  y_long = split_target(df[df['pre_long']])

    model_short, model_long = load_models()
    proba_short = model_short.predict_proba(X_short)[:,1]
    proba_long  = model_long.predict_proba(X_long)[:,1]
    #proba_flat  = 1 - (proba_long + proba_short)

    df_proba_short = pd.DataFrame({'short': proba_short})
    df_proba_long  = pd.DataFrame({'long':  proba_long})
    click.secho("distribution of short probabilities:", bold=True)
    click.echo(df_proba_short.describe(percentiles=[0.5, 0.75, 0.90, 0.95, 0.99]))
    click.secho("distribution of long probabilities:", bold=True)
    click.echo(df_proba_long.describe(percentiles=[0.5, 0.75, 0.90, 0.95, 0.99]))
    
    # using probability as threshold
    final_short = (proba_short >= config.P_THRESHOLD_SHORT).astype(int)
    final_long  = (proba_long >= config.P_THRESHOLD_LONG).astype(int)

    print_trading_cm(y_short, final_short, threshold=config.P_THRESHOLD_SHORT, label_name="short")
    print_trading_cm(y_long,  final_long,  threshold=config.P_THRESHOLD_LONG,  label_name="long")


def print_trading_cm(y_true: np.ndarray, y_probs: np.ndarray, threshold: float, label_name: str):
    y_pred = (y_probs >= threshold).astype(int)
    
    # Matrix-Werte extrahieren: TN, FP, FN, TP
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    
    total_samples = tn + fp + fn + tp
    total_actual_pos = tp + fn
    total_actual_neg = tn + fp
    total_pred_pos = tp + fp
    total_pred_neg = tn + fn
    
    # Kennzahlen berechnen (mit Schutz vor Division durch 0)
    base_rate = (total_actual_pos / total_samples) * 100 if total_samples > 0 else 0.0
    precision = (tp / total_pred_pos) * 100 if total_pred_pos > 0 else 0.0
    recall = (tp / total_actual_pos) * 100 if total_actual_pos > 0 else 0.0
    filter_rate = (tn / total_actual_neg) * 100 if total_actual_neg > 0 else 0.0
    lift_abs = precision - base_rate
    lift_rel = ((precision / base_rate) - 1) * 100 if base_rate > 0 else 0.0

    # Matrix mit Summen-Spalte/Zeile aufbauen
    cm_df = pd.DataFrame(
        [
            [tn, fp, total_actual_neg],
            [fn, tp, total_actual_pos],
            [total_pred_neg, total_pred_pos, total_samples]
        ],
        index=["neutral", f"{label_name}", "total"],
        columns=["neutral", f"{label_name}", "total"]
    )
    cm_df.index.name = "reality"

    print(f"{label_name} probability threshold: {threshold:.2f}")
    print(cm_df)
    print()
    print(f"base rate:   {base_rate:6.2f}%  ({total_actual_pos}/{total_samples})")
    print(f"precision:   {precision:6.2f}%  ({tp}/{total_pred_pos})")
    print(f"edge/lift:   {lift_abs:+6.2f}PP ({lift_rel:+.1f}%)")
    print(f"recall:      {recall:6.2f}%  ({tp}/{total_actual_pos})")
    print(f"filter rate: {filter_rate:6.2f}%  ({tn}/{total_actual_neg})")
    print()


@click.command()
@click.argument('file', type=str, required=True, help="file to be simulated (.dbn)")
@click.option('-n', '--num-candles', type=int, help='number of candles to simulate')
@click.option('-l', '--label', is_flag=True, help="add labels to the output chart")
@click.option('-o', '--out-file', type=click.Path(writable=True, path_type=Path), help="output file name")
def sim(file: Path, num_candles: int, label: bool, out_file: Path): # pragma; no cover
    """ evaluate a trades file with Hephaistos """

    chart = Hephaistos.simulate(file, num_candles)
    fieldnames = Candle.FIELDNAMES + Hephaistos.FIELDNAMES + PositionManager.FIELDNAMES
    if label:
        labeler.label(chart)
        fieldnames += FeatureGenerator.TARGET_FIELDNAMES + labeler.RESULT_FIELDNAMES

    if not out_file:
        file_parts = marketdata.parse_path(file)
        file_parts['parent'] = '.'
        file_parts['suffix'] = '.csv'
        file_parts['content'] = 'hephaistos-sim'
        out_file = marketdata.assemble_path(file_parts)
    chart.to_file(out_file, fieldnames)
    click.echo(f"candles written to '{out_file}'")
