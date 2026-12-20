#
# Hephaistos is the AI Trader of Plutos
#

import csv
import click
from pathlib import Path
import pandas as pd
import numpy as np
import xgboost as xgb
import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_curve, confusion_matrix

from .. import marketdata
from ..chart import Candle, Chart, MarketModel

from . import datasetcategory
from . import labeler
from . import config
from ..kairos import config as kairos_config
from ..kairos.core import PositionManager


class Hephaistos:

    FIELDNAMES = ['p_short', 'p_long', 'signal']

    def __init__(self):
        self.model_short, self.model_long = load_models()

 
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
        candle.signal  = Hephaistos.signal(p_long, p_short)

    @staticmethod
    def signal(p_long: float, p_short: float) -> int:
        """ the signal for the position manager: 1 = long, -1 = short, 0 = none

        No signal at all if long and short are both above their thresholds:
        the model contradicts itself.
        """
        signal_long  = p_long  >= config.P_THRESHOLD_LONG
        signal_short = p_short >= config.P_THRESHOLD_SHORT
        if signal_long == signal_short:
            return 0
        return 1 if signal_long else -1

    def simulate(file, num_candles: int = None): # pragma: no cover
        main_chart = Chart(kairos_config.CANDLE_SIZE)
        model = MarketModel()
        model.charts.append(main_chart)
        hephaistos = Hephaistos()
        main_chart.register_callback(hephaistos.on_candle)
        pos_man = PositionManager()
        main_chart.register_callback(pos_man.on_candle)
        model.simulate_file(file, num_candles * kairos_config.CANDLE_SIZE if num_candles else marketdata.SECONDS_OF_DAY)
        return main_chart


def relative_change(value, base):
    """ calculates the relative change of value to base """
    return (value - base) / base if base != 0 else 0


class FeatureGenerator:
    """ collects a feature set for each candle and delivers them together with the target values

    Features and targets are created in two separate steps:
      1. on_candle creates the features of a candle. Features must never look into the future.
      2. The labeler sets the targets. It works on the complete chart and may look into the future.
    Iterate over the generator after both steps.
    """

    def __init__(self):
        self.feature_sets = []  # pairs of candle and feature set

    def on_candle(self, candle: Candle, chart: Chart):
        """ create and collect the feature set of a candle """
        feature_set = FeatureGenerator.feature_set(candle, chart)
        if feature_set:
            self.feature_sets.append((candle, feature_set))

    def feature_set(candle: Candle, chart: Chart):
        """ creates feature set of a candle

        All price distances are in units of the ATR of the current candle,
        also the movements of earlier candles: they must not change only because the ATR changes.
        """
        if candle.index <= config.START_OFFSET // candle.size:
            """ no feature set will be calculated before START_OFFSET in seconds """
            return None

        atr = candle.atr
        average = candle.average
        average_1 = chart[-2].average
        average_2 = chart[-3].average

        data = dict()
        data['index']      = candle.index
        data['close']      = (candle.close - average) / atr
        data['atr']        = atr / average
        data['ema_slow']   = (candle.ema_slow - average) / atr
        data['pivot_low']  = (candle.pivot_low - average) / atr    # pivot (average) instead of swing (low): less noise
        data['pivot_high'] = (candle.pivot_high - average) / atr   # pivot (average) instead of swing (high): less noise
        data['average_1']  = (average - average_1) / atr
        data['volume_1']   = relative_change(candle.volume, chart[-2].volume)
        data['a_average']  = ((average - average_1) - (average_1 - average_2)) / atr
        return data

    FEATURE_FIELDNAMES = [
        'index', 'close', 'atr', 'ema_slow', 'pivot_low', 'pivot_high', 'average_1', 'volume_1', 'a_average',
    ]

    def append_targets(feature_set: dict, candle: Candle):
        """ append target values to feature set """
        feature_set['pre_short'] = candle.pre_short
        feature_set['pre_long']  = candle.pre_long
        feature_set['target_short'] = candle.target_short
        feature_set['target_long']  = candle.target_long

    TARGET_FIELDNAMES = ['pre_short', 'target_short', 'pre_long', 'target_long']

    def __iter__(self):
        """ yield the collected feature sets including the targets of the labeled candles """
        for candle, feature_set in self.feature_sets:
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


def load_feature_files(files) -> pd.DataFrame: # pragma: no cover
    frames = []
    for file in files:
        frames.append(pd.read_csv(file))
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
    model_short, model_long = xgb.XGBClassifier(), xgb.XGBClassifier()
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
        source_dir = marketdata.DATABENTO_DIR
    click.echo(f'Source directory: {source_dir}')

    if not out_dir:
        out_dir = config.HEPHAISTOS_DIR
    click.echo(f'Output directory: {out_dir}')

    for path in datasetcategory.CATEGORY:
        (out_dir/path).mkdir(parents=True, exist_ok=True)

    for path in source_dir.glob("*.dbn"):
        main_chart = Chart(candle_size=kairos_config.CANDLE_SIZE)
        model = MarketModel()
        model.charts.append(main_chart)
        features = FeatureGenerator()
        main_chart.register_callback(features.on_candle)
        model.simulate_file(path)
        labeler.label(main_chart)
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
