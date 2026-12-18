""" can a model, combining all characteristics, pick entries that pay more than the fee?

usage: model_test.py DIR   (DIR contains out/, sit/, flow/, prof/ and all_entries.csv)
"""
import sys, glob, re
import numpy as np, pandas as pd
import xgboost as xgb

FEE = 4
T = sys.argv[1]


def day_of(f):
    return re.search(r'(\d{4}-\d\d-\d\d)', f).group(1)


e = pd.read_csv(T + '/all_entries.csv')

sit = pd.concat([pd.read_csv(f).assign(day=day_of(f)) for f in glob.glob(T + '/sit/*_situation.csv')], ignore_index=True)
sit = sit.rename(columns={'atr': 'atr_sit', 'vol_rel': 'vol_rel_price'})

flow = []
for f in glob.glob(T + '/flow/*_flow.csv'):
    d = pd.read_csv(f)
    delta = d.buy - d.sell
    out = pd.DataFrame({'day': day_of(f), 'index': d['index']})
    for k in [1, 5, 15, 50]:
        out[f'cd{k}'] = delta.rolling(k).sum() / d.volume.rolling(k).sum().clip(lower=1)
    out['vol_rel'] = d.volume / d.volume.rolling(30).mean().shift(1).clip(lower=1)
    flow.append(out)
flow = pd.concat(flow, ignore_index=True)

prof = pd.concat([pd.read_csv(f).assign(day=day_of(f), contract=re.search(r'(MNQ\w\d)_', f).group(1))
                  for f in glob.glob(T + '/prof/*_profile.csv')], ignore_index=True)
# previous session from another contract (roll): prev_* unknown
contracts = prof[['day', 'contract']].drop_duplicates().sort_values('day')
contracts['prev_contract'] = contracts.contract.shift()
roll_days = set(contracts[contracts.contract != contracts.prev_contract].day)
prev_cols = [c for c in prof.columns if c.startswith('prev_')]
prof.loc[prof.day.isin(roll_days), prev_cols] = np.nan
prof = prof.drop(columns='contract')

m = e.merge(sit, on=['day', 'index', 'side']).merge(flow, on=['day', 'index']).merge(prof, on=['day', 'index', 'side'], how='left')
for k in [1, 5, 15, 50]:
    m[f'cd{k}'] = m[f'cd{k}'] * m.side
m['risk_atr'] = m.risk / m.atr
m['hour'] = (m.seconds / 3600 + 17) % 24

FEATURES = ['side', 'hour', 'atr', 'risk_atr', 'age',
            'mom5', 'mom15', 'mom50', 'mom100', 'ema_dist', 'ema_slope', 'swing_own', 'swing_other',
            'range_pos', 'breakout', 'squeeze', 'vol_rel_price', 'body', 'close_in_candle',
            'cd1', 'cd5', 'cd15', 'cd50', 'vol_rel'] + \
           [c for c in prof.columns if c.startswith(('sess_', 'prev_'))]

tr, ev, te = (m[m.cat == c] for c in ['training', 'eval', 'test'])
print(f'einstiege: training {len(tr)} ({tr.day.nunique()} tage), eval {len(ev)} ({ev.day.nunique()}), test {len(te)} ({te.day.nunique()})')
print(f'mittleres ergebnis brutto: training {tr.result.mean():+.2f}, eval {ev.result.mean():+.2f}, test {te.result.mean():+.2f}')
print()


def greedy(d, take):
    """ trade a day: when flat, enter at the best accepted entry of the candle """
    res, next_free = [], -1
    for n, g in d.groupby('index'):
        if n < next_free:
            continue
        g = g[take(g)]
        if len(g):
            t = g.loc[g.pred.idxmax()]
            res.append(t.result)
            next_free = t.exit_index + 1
    return res


def evaluate(name, model, kind):
    for d in (ev, te):
        d['pred'] = model.predict_proba(d[FEATURES])[:, 1] if kind == 'clf' else model.predict(d[FEATURES])
    print(f'===== {name}')
    imp = pd.Series(model.get_booster().get_score(importance_type='gain'))
    print('wichtigste features (gain %):', (imp / imp.sum() * 100).sort_values(ascending=False).head(8).round(1).to_dict())
    for label, d in [('eval', ev), ('test', te)]:
        s = d.sort_values('pred', ascending=False)
        parts = []
        for q in [0.01, 0.05, 0.10, 0.25]:
            top = s.head(max(1, int(len(s) * q)))
            parts.append(f'top {q*100:2.0f}%: {top.result.mean():+6.2f}')
        print(f'  {label}: mittleres ergebnis nach rang  ' + '  '.join(parts) + f'  | alle {d.result.mean():+.2f}')
    # thresholds from eval, applied to test
    print('  handel (schwelle aus eval-quantil, auf test angewandt):')
    for q in [0.90, 0.95, 0.98, 0.99, 0.995]:
        thr = ev.pred.quantile(q)
        line = f'    schwelle = eval-quantil {q:.3f}:'
        for label, d in [('eval', ev), ('test', te)]:
            trades = {day: greedy(g, lambda g: g.pred >= thr) for day, g in d.groupby('day')}
            n = sum(len(t) for t in trades.values())
            gross = sum(sum(t) for t in trades.values())
            days = d.day.nunique()
            net = (gross - FEE * n) / days
            line += f'   {label}: {n/days:5.1f} trades/tag, brutto/trade {gross/max(n,1):+6.1f}, netto/tag {net:+7.1f}'
        print(line)
    print()


params = dict(n_estimators=2000, learning_rate=0.03, max_depth=4, subsample=0.8, colsample_bytree=0.8,
              min_child_weight=50, early_stopping_rounds=100, random_state=42)

y_tr, y_ev = tr.result.clip(-150, 400), ev.result.clip(-150, 400)
reg = xgb.XGBRegressor(**params)
reg.fit(tr[FEATURES], y_tr, eval_set=[(ev[FEATURES], y_ev)], verbose=False)
print('regression: beste iteration', reg.best_iteration)
evaluate('regression auf ergebnis (ticks)', reg, 'reg')

clf = xgb.XGBClassifier(**params)
clf.fit(tr[FEATURES], (tr.result >= 50).astype(int), eval_set=[(ev[FEATURES], (ev.result >= 50).astype(int))], verbose=False)
print('klassifikator: beste iteration', clf.best_iteration)
evaluate('klassifikator ergebnis >= 50', clf, 'clf')
