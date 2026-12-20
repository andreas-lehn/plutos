""" classifier (profit/risk > ratio) against regressors, that estimate the profit/risk ratio itself
    usage: regressor.py DBN_DIR

    Every possible entry is a sample, features and results are those of 'hephaistos prepare'.
    5-fold over the days: each entry is rated by a model that has not seen its day.
    Compared is the net result of the best rated entries, with a 90 % interval (bootstrap over the days). """
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.stats import spearmanr
from sklearn.model_selection import GroupKFold
from plutos import marketdata
from plutos.chart import Chart, MarketModel
from plutos.estimate import FEE
from plutos.hephaistos import config, labeler
from plutos.hephaistos.core import FeatureGenerator
from plutos.kairos import config as kairos_config

FEATURES = FeatureGenerator.FEATURE_FIELDNAMES
PARAMS = dict(n_estimators=400, learning_rate=0.01, max_depth=3, colsample_bytree=0.8, random_state=42)
SHARES = (0.02, 0.05, 0.10)     # share of the best rated entries

# name: (target value of the profit/risk ratio, objective of the regressor or None for the classifier)
MODELS = {
    f'classifier > {config.MIN_PROFIT_RISK_RATIO}': (lambda r: (r > config.MIN_PROFIT_RISK_RATIO).astype(int), None),
    'regressor':              (lambda r: r, 'reg:squarederror'),
    'regressor, capped at 5': (lambda r: r.clip(-2, 5), 'reg:squarederror'),
    'regressor, capped at 3': (lambda r: r.clip(-2, 3), 'reg:squarederror'),
    'regressor, abs. error':  (lambda r: r, 'reg:absoluteerror'),
}


def possible_entries(file: Path) -> list:
    """ one row per possible entry and side of a day: features, risk and result """
    chart = Chart(candle_size=kairos_config.CANDLE_SIZE)
    features = FeatureGenerator()
    chart.register_callback(features.on_candle)
    model = MarketModel()
    model.charts.append(chart)
    model.simulate_file(file)
    labeler.label(chart)
    day = str(marketdata.parse_path(file)['date'])
    rows = []
    for candle, feature_set in features.feature_sets:
        for side in ('long', 'short'):
            result, risk = getattr(candle, f'result_{side}'), getattr(candle, f'risk_{side}')
            if result is not None:
                rows.append(dict(feature_set, day=day, side=side, risk=risk, result=result))
    return rows


def ratings(x: pd.DataFrame, y: pd.Series, objective: str | None) -> np.ndarray:
    """ rating of each entry by a model that has not seen the day of the entry """
    rating = np.zeros(len(x))
    for train, unseen in GroupKFold(5).split(x, y, x.day):
        model = xgb.XGBRegressor(objective=objective, **PARAMS) if objective else xgb.XGBClassifier(**PARAMS)
        model.fit(x[FEATURES].iloc[train], y.iloc[train])
        x_unseen = x[FEATURES].iloc[unseen]
        rating[unseen] = model.predict(x_unseen) if objective else model.predict_proba(x_unseen)[:, 1]
    return rating


def interval(entries: pd.DataFrame, days: np.ndarray, samples: np.ndarray) -> np.ndarray:
    """ 90 % interval of the mean net result, bootstrap over the days """
    per_day = entries.groupby('day').net.agg(['sum', 'size']).reindex(days).fillna(0).values
    total = per_day[samples].sum(axis=1)
    return np.percentile(total[:, 0] / np.maximum(total[:, 1], 1), [5, 95])


files = sorted(Path(sys.argv[1]).glob('*.dbn'), key=lambda f: marketdata.parse_path(f)['date'])
df = pd.DataFrame([row for file in files for row in possible_entries(file)])
df['ratio'] = df.result / df.risk
df['net'] = df.result - FEE
days = df.day.unique()
samples = np.random.default_rng(0).integers(0, len(days), (1000, len(days)))

print(f"{len(df)} possible entries on {len(days)} days")
print(f"{'':24s} {'side':5s} rank corr" + ''.join(f" | best {100 * share:2.0f}%: net ticks per entry" for share in SHARES))
for side, x in df.groupby('side'):
    print(f"{'all entries, no model':24s} {side:5s} {'':9s} | net {x.net.mean():5.1f}")
for name, (target, objective) in MODELS.items():
    for side, x in df.groupby('side'):
        x = x.assign(rating=ratings(x, target(x.ratio), objective))
        line = f"{name:24s} {side:5s} {spearmanr(x.rating, x.ratio)[0]:9.3f}"
        for share in SHARES:
            best = x.nlargest(int(share * len(x)), 'rating')
            low, high = interval(best, days, samples)
            line += f" | {best.net.mean():5.1f} [{low:5.1f}, {high:5.1f}]{'':12s}"
        print(line)
