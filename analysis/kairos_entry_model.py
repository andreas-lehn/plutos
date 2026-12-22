""" Kairos with the entry model on the test days (task 5 of the plan, notes N039, N040).

    The final model of train_entry.py rates every candidate of a test day (entry_dataset.py keeps all of them on
    test days: the candles with exactly one precondition). Kairos is played on the candles of each day as in
    operation: no sideways lock, the time locks, one position at a time, the position size of kairos/config.py.
    Variants on the same days:
      all           signal on both sides at every candle: Kairos without model
      top<share>    signal on the side of a candidate whose probability reaches the threshold of that share
                    (thresholds.csv of evaluate_entry.py, chosen on the eval days)
      random<share> signal on a random share of the candidates of each day, as many as top<share> has that day
      oracle        signal on the candidates with label 1: a check of the play, not a result
    For the variants all and top<share> the chart of each day is written for 'plutos estimate': OUT_DIR/<variant>/,
    candle columns index, open, low, high, close, atr and the decisions side, p, signal_long, signal_short, locked,
    contracts, stop_loss, entry, exit. The trades of every variant are estimated as by 'plutos estimate' and
    summarized per contract (gross: without fees, net: fee 4 per trade); net/day with a 90 % interval (days drawn
    with replacement). The probabilities of the test candidates go to RESULT_DIR/pred_final_test.csv.

    usage: kairos_entry_model.py BENTO_DIR DATA_DIR RESULT_DIR OUT_DIR CANDLE_SIZE [DAYS]
    e.g.   uv run python -I analysis/kairos_entry_model.py ../data/bento ../data/hephaistos/entry_3s \
               ../data/analysis/entry_3s ../data/analysis/entry_3s/kairos 3
"""
import torch                                    # first: xgboost before torch crashes (two libomp copies)

import pickle
import sys
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from train_entry import load_days, stack, build_model, predict           # noqa: E402
from kairos_labels import LOCK_SECONDS                                    # noqa: E402

from plutos import marketdata                                             # noqa: E402
from plutos.chart import Chart, MarketModel                               # noqa: E402
from plutos.estimate import estimate_trades                               # noqa: E402
from plutos.hephaistos.labeler import ChartView                           # noqa: E402
from plutos.kairos import config                                          # noqa: E402
from plutos.kairos.core import PositionManager                            # noqa: E402

FEE = config.FEE
CANDLE = ['index', 'size', 'open', 'low', 'high', 'close', 'swing_low', 'swing_high', 'swing_low_age', 'swing_high_age',
          'atr', 'value_area_width']
WRITTEN = ['index', 'open', 'low', 'high', 'close', 'atr', 'side', 'p', 'signal_long', 'signal_short',
           'contracts', 'stop_loss', 'entry', 'exit', 'locked']


def rate(data_dir: Path, result_dir: Path) -> pd.DataFrame:
    """ the probability of the final model for every candidate of the test days """
    with open(result_dir / 'entry_normalizer.pkl', 'rb') as f:
        norm = pickle.load(f)
    days = load_days(data_dir / 'test')
    model = build_model(stack(days[:1], norm)[0])
    model.load_state_dict(torch.load(result_dir / 'entry_model.pt'))
    frames = []
    for d in days:
        frames.append(pd.DataFrame({'day': d['day'], 'index': d['index'], 'side': d['side'], 'label': d['label'],
                                    'result': d['result'], 'risk': d['risk'], 'p': predict(model, stack([d], norm)[0])}))
    return pd.concat(frames, ignore_index=True)


def signals(cand: pd.DataFrame, thresholds: pd.DataFrame, seed: int) -> dict[str, pd.DataFrame]:
    """ per variant the candidates that carry a signal """
    rng = np.random.default_rng(seed)
    out = {'all': None, 'oracle': cand[cand.label == 1]}
    for t in thresholds.itertuples():
        selected = cand[cand.p >= t.threshold]
        out[f'top{t.share}'] = selected
        out[f'random{t.share}'] = cand.iloc[np.sort(rng.choice(len(cand), len(selected), replace=False))]
    return out


def play(candles: list[dict], selected: pd.DataFrame | None) -> pd.DataFrame:
    """ Kairos on copies of the candles; signal on the side of the selected candidates, on both sides if None """
    long = set(selected['index'][selected.side > 0]) if selected is not None else None
    short = set(selected['index'][selected.side < 0]) if selected is not None else None
    c = [SimpleNamespace(**x) for x in candles]
    pm = PositionManager()
    for n, x in enumerate(c):
        x.signal_long = long is None or x.index in long
        x.signal_short = short is None or x.index in short
        pm.on_candle(x, ChartView(c, n))
    return pd.DataFrame([vars(x) for x in c])


def play_day(args) -> list[pd.DataFrame]:
    file, size, cand, variants, out_dir = args
    config.CANDLE_SIZE = size
    config.TRADING_LOCKS = [(first // size, end // size) for first, end in LOCK_SECONDS]
    config.MIN_VALUE_AREA_WIDTH = 0     # no sideways lock: a value area that is not known yet still locks (first hour)
    chart = Chart(candle_size=size)
    market = MarketModel()
    market.add_chart(chart)
    market.feed_with_samples(marketdata.from_file(file))
    candles = [{k: getattr(c, k) for k in CANDLE} for c in chart]
    day = file.name[6:16]
    trades, signal_counts = [], []
    for name, selected in variants.items():
        df = play(candles, selected).merge(cand[['index', 'side', 'p']], on='index', how='left')
        if name == 'all' or name.startswith('top'):
            df[WRITTEN].to_csv(out_dir / name / f'{file.stem.removesuffix("_tbbo")}_chart.csv', index=False)
        trades.append(estimate_trades(df).assign(variant=name, day=day))
        signal_counts.append({'variant': name, 'day': day, 'signals': len(cand if selected is None else selected)})
    return trades, signal_counts


def summary(trades: pd.DataFrame, signal_counts: pd.DataFrame, days: list[str]) -> pd.DataFrame:
    trades = trades.assign(gross=(trades.close_price - trades.open_price) * np.sign(trades['size']))
    rows = []
    for name, t in trades.groupby('variant', sort=False):
        per_day = t.groupby('day').gross.agg(['sum', 'count']).reindex(days, fill_value=0)
        net_day = (per_day['sum'] - FEE * per_day['count']).to_numpy()
        draw = net_day[np.random.default_rng(0).integers(0, len(net_day), (1000, len(net_day)))].mean(axis=1)
        signals = signal_counts.signals[signal_counts.variant == name].sum()
        rows.append({'variant': name, 'signals/day': signals / len(days), 'trades/day': len(t) / len(days),
                     'win_rate': (t.gross > 0).mean(),
                     'win': t.gross[t.gross > 0].mean(), 'loss': t.gross[t.gross <= 0].mean(),
                     'gross/trade': t.gross.mean(), 'net/trade': t.gross.mean() - FEE,
                     'breakeven': (-t.gross[t.gross <= 0].mean() + FEE)
                     / (t.gross[t.gross > 0].mean() - t.gross[t.gross <= 0].mean()),
                     'net/day': net_day.mean(),
                     'net/day 5%': np.percentile(draw, 5), 'net/day 95%': np.percentile(draw, 95)})
    return pd.DataFrame(rows)


def main():
    bento, data_dir, result_dir, out_dir, size = (Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]),
                                                  Path(sys.argv[4]), int(sys.argv[5]))
    pd.set_option('display.width', 200)
    rated = rate(data_dir, result_dir)
    rated.to_csv(result_dir / 'pred_final_test.csv', index=False)
    thresholds = pd.read_csv(result_dir / 'thresholds.csv')
    print(thresholds.round(4).to_string(index=False))
    days = sorted(rated.day.unique())
    if len(sys.argv) > 6:
        days = days[:int(sys.argv[6])]
    files = {f.name[6:16]: f for f in bento.glob('*_tbbo.dbn')}
    todo = []
    for k, day in enumerate(days):
        cand = rated[rated.day == day].reset_index(drop=True)
        variants = signals(cand, thresholds, seed=k)
        todo.append((files[day], size, cand, variants, out_dir))
    for name in todo[0][3]:
        if name == 'all' or name.startswith('top'):
            (out_dir / name).mkdir(parents=True, exist_ok=True)
    with Pool(4) as pool:
        results = list(pool.imap_unordered(play_day, todo))
    trades = pd.concat([t for ts, _ in results for t in ts], ignore_index=True)
    signal_counts = pd.DataFrame([c for _, cs in results for c in cs])
    trades.to_csv(out_dir / 'trades.csv', index=False)
    print(f"\n{len(days)} test days, candidates per day {len(rated[rated.day.isin(days)]) / len(days):.0f}, "
          f"chosen on the eval days: top{thresholds.share[thresholds.chosen].iloc[0]}")
    print(summary(trades, signal_counts, days).round(3).to_string(index=False))


if __name__ == '__main__':
    main()
