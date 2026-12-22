""" Quality of the entry model (task 4 of the plan): does it separate profitable from unprofitable Kairos entries?

    Reads the cross validation of train_entry.py (folds.csv, pred_<tag>_fold<k>.csv) and, if there,
    the predictions of the final model on the eval days (pred_final_eval.csv).
     1. AUC per fold: the model, the control (labels shuffled within days) and a simple model:
        gradient boosting on four numbers only (risk in ATR, ATR, time of day, side), on the same folds.
        Does the net find more than these?
     2. The entries selected in each fold (the top share by p) against all entries and against the same share
        selected by the control and by the simple model: win rate gross (result > 0), gross and net ticks per entry
        (one contract, fee 4), result in R. diff: 90 % interval of gross per entry minus that of all entries,
        bootstrap over days.
        Entries are the candidates of the data set, not trades: neighbouring candidates often share the same trade,
        and Kairos takes one position at a time (that is played on the test days).
     3. AUC per side and per phase of the session.
     4. Threshold for the test days: of the shares SHARES_THRESHOLD of the eval days, the one with the best
        net per entry. Written to thresholds.csv.

    usage: evaluate_entry.py RESULT_DIR CANDLE_SIZE
    e.g.   uv run python -I analysis/evaluate_entry.py ../data/analysis/entry_3s 3
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

FEE = 4
SHARES = [1.0, 0.5, 0.3, 0.2, 0.1]
SHARES_THRESHOLD = [0.5, 0.3, 0.2, 0.1]
# seconds since the session start (17:00 Chicago); the trading locks lie in between
PHASES = {'night 18-02': (3600, 32400), 'europe 02-08:20': (32400, 55200), 'us 10-14:45': (61200, 78300)}
SIMPLE = ['risk_atr', 'atr', 'index', 'side']


def load(result_dir: Path, tag: str) -> pd.DataFrame:
    frames = []
    for path in sorted(result_dir.glob(f'pred_{tag}_fold*.csv')):
        frames.append(pd.read_csv(path).assign(fold=int(path.stem.split('fold')[1])))
    df = pd.concat(frames, ignore_index=True)
    df['risk_atr'] = df.risk / df.atr
    return df


def simple_model(df: pd.DataFrame) -> np.ndarray:
    """ out-of-fold probability of the simple model, trained on the other folds as the net """
    p = np.zeros(len(df))
    for fold in df.fold.unique():
        held = (df.fold == fold).to_numpy()
        gb = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, random_state=0)
        gb.fit(df.loc[~held, SIMPLE], df.label[~held])
        p[held] = gb.predict_proba(df.loc[held, SIMPLE])[:, 1]
    return p


def top(df: pd.DataFrame, score: str, share: float) -> np.ndarray:
    """ the top share by score within each fold (the scores of different models are not comparable) """
    limit = df.groupby('fold')[score].transform(lambda s: s.quantile(1 - share))
    return (df[score] >= limit).to_numpy()


def entry_stats(df: pd.DataFrame) -> dict:
    return {'entries': len(df), 'win_rate': (df.result > 0).mean(), 'label': df.label.mean(),
            'gross': df.result.mean(), 'net': df.result.mean() - FEE, 'R': (df.result / df.risk).mean()}


def bootstrap(df: pd.DataFrame, selected: np.ndarray, n: int = 1000, seed: int = 0) -> tuple[float, float]:
    """ 90 % interval of gross per selected entry minus gross per entry of all, days drawn with replacement """
    g = df.assign(sr=df.result * selected, sn=selected.astype(int)).groupby('day')
    a = np.stack([g.sr.sum(), g.sn.sum(), g.result.sum(), g.result.count()], axis=1)
    draw = a[np.random.default_rng(seed).integers(0, len(a), (n, len(a)))].sum(axis=1)
    diff = draw[:, 0] / draw[:, 1] - draw[:, 2] / draw[:, 3]
    return tuple(np.percentile(diff, [5, 95]))


def auc(df: pd.DataFrame, score: str) -> float:
    return roc_auc_score(df.label, df[score]) if df.label.nunique() == 2 else np.nan


def main():
    result_dir, size = Path(sys.argv[1]), int(sys.argv[2])
    pd.set_option('display.width', 200)
    model = load(result_dir, 'model')
    model['p_simple'] = simple_model(model)
    print(f"{len(model)} entries on {model.day.nunique()} days, {model.label.mean():.1%} with result > risk, "
          f"win rate gross {(model.result > 0).mean():.1%}")

    print("\n1. AUC per fold")
    rows = []
    for fold, f in model.groupby('fold'):
        rows.append({'fold': fold, 'days': f'{f.day.min()}..{f.day.max()}', 'model': auc(f, 'p'),
                     'simple': auc(f, 'p_simple'), 'small_risk': roc_auc_score(f.label, -f.risk_atr)})
    folds = pd.DataFrame(rows)
    model['p_control'] = np.nan
    if any(result_dir.glob('pred_control_fold*.csv')):
        control = load(result_dir, 'control')
        folds['control'] = folds.fold.map(control.groupby('fold').apply(lambda f: auc(f, 'p')))
        p = control.set_index(['day', 'index', 'side']).p      # the same entries, with labels shuffled in training
        model['p_control'] = p.reindex(pd.MultiIndex.from_frame(model[['day', 'index', 'side']])).to_numpy()
    print(folds.round(4).to_string(index=False))
    print(folds.drop(columns=['fold', 'days']).agg(['mean', 'min', 'max']).round(4).to_string())

    print("\n2. selected entries per share (top by p within each fold); all = every candidate")
    model['score_risk'] = -model.risk_atr
    rows = []
    for share in SHARES:
        for name, score in [('model', 'p'), ('simple', 'p_simple'), ('control', 'p_control')]:
            if model[score].isna().all() or (share == 1.0 and name != 'model'):
                continue
            selected = top(model, score, share)
            low, high = bootstrap(model, selected)
            rows.append({'share': share, 'selector': 'all' if share == 1.0 else name,
                         **entry_stats(model[selected]), 'diff 5%': low, 'diff 95%': high})
    print(pd.DataFrame(rows).round(3).to_string(index=False))

    print("\n3. AUC of the model per side and phase")
    model['seconds'] = model['index'] * size
    rows = []
    for side, s in model.groupby('side'):
        rows.append({'part': 'long' if side > 0 else 'short', 'entries': len(s), 'label': s.label.mean(),
                     'auc': auc(s, 'p'), 'auc_simple': auc(s, 'p_simple')})
    for phase, (first, end) in PHASES.items():
        s = model[(model.seconds >= first) & (model.seconds < end)]
        rows.append({'part': phase, 'entries': len(s), 'label': s.label.mean(),
                     'auc': auc(s, 'p'), 'auc_simple': auc(s, 'p_simple')})
    print(pd.DataFrame(rows).round(4).to_string(index=False))

    final = result_dir / 'pred_final_eval.csv'
    if final.exists():
        print("\n4. threshold for the test days: final model on the eval days")
        ev = pd.read_csv(final)
        rows = []
        for share in SHARES_THRESHOLD:
            threshold = ev.p.quantile(1 - share)
            rows.append({'share': share, 'threshold': threshold, **entry_stats(ev[ev.p >= threshold]),
                         'auc_eval': roc_auc_score(ev.label, ev.p)})
        t = pd.DataFrame(rows)
        t['chosen'] = t.net == t.net.max()
        print('all entries:', pd.DataFrame([entry_stats(ev)]).round(4).to_string(index=False))
        print(t.round(4).to_string(index=False))
        t.to_csv(result_dir / 'thresholds.csv', index=False)


if __name__ == '__main__':
    main()
