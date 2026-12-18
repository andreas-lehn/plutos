""" analyze all possible entries: label distribution and the upper bound of a perfect model """
import sys, glob, re, datetime
import pandas as pd
from plutos.hephaistos.datasetcategory import category_path

FEE = 4
DIR = sys.argv[1]

frames = []
for f in sorted(glob.glob(DIR + '/*_entries.csv')):
    d = pd.read_csv(f)
    day = re.search(r'(\d{4}-\d\d-\d\d)', f).group(1)
    d['day'] = day
    d['cat'] = category_path(datetime.date.fromisoformat(day))
    frames.append(d)
e = pd.concat(frames, ignore_index=True)
e['hour'] = (e.seconds // 3600 + 17) % 24
days = e.day.nunique()


def greedy(d: pd.DataFrame, take) -> pd.DataFrame:
    """ walk through a day: when flat, take the best entry at this candle that 'take' accepts """
    trades, next_free = [], -1
    for n, g in d.groupby('index'):
        if n < next_free:
            continue
        g = g[take(g)]
        if len(g):
            t = g.loc[g.result.idxmax()]
            trades.append(t)
            next_free = t.exit_index + 1
    return pd.DataFrame(trades)


def best(d: pd.DataFrame) -> float:
    """ absolute maximum net ticks of a day (no overlapping trades) """
    by_start = {n: g for n, g in d.groupby('index')}
    idx = sorted(by_start)
    memo = {}
    import bisect
    for k in range(len(idx) - 1, -1, -1):
        n = idx[k]
        skip = memo[idx[k + 1]] if k + 1 < len(idx) else 0
        val = skip
        for t in by_start[n].itertuples():
            j = bisect.bisect_left(idx, t.exit_index + 1)
            val = max(val, t.result - FEE + (memo[idx[j]] if j < len(idx) else 0))
        memo[n] = val
    return memo[idx[0]] if idx else 0


print(f'tage: {days}   mögliche einstiege: {len(e)}  ({len(e)/days:.0f} pro tag)   '
      f'long {(e.side>0).sum()}  short {(e.side<0).sum()}')
print()
print('verteilung der ergebnisse (brutto ticks):')
print(e.result.describe(percentiles=[.1, .25, .5, .75, .9, .95, .99]).round(1).to_string())
print()
for thr in [FEE, 20, 50, 100]:
    print(f'anteil ergebnis >= {thr:3d}: {(e.result >= thr).mean()*100:5.1f}%')
print(f'anteil ergebnis >= risiko + fee (1R): {(e.result >= e.risk + FEE).mean()*100:5.1f}%')
print(f'ausstieg durch stop nach <= 2 kerzen: {((e.reason=="stop") & (e.duration<=2)).mean()*100:5.1f}%')
print()

print('hellseher: einstieg nur bei label 1, dann position manager. netto ticks pro tag:')
rows = []
for name, take in [('immer einsteigen (ohne modell)', lambda g: g.result > -10**9),
                   ('label: ergebnis >= 4', lambda g: g.result >= FEE),
                   ('label: ergebnis >= 20', lambda g: g.result >= 20),
                   ('label: ergebnis >= 50', lambda g: g.result >= 50),
                   ('label: ergebnis >= 100', lambda g: g.result >= 100),
                   ('label: ergebnis >= 1R', lambda g: g.result >= g.risk + FEE)]:
    per_cat = {}
    tr_all = []
    for day, d in e.groupby('day'):
        t = greedy(d, take)
        t['day'] = day
        t['cat'] = d.cat.iloc[0]
        tr_all.append(t)
    t = pd.concat(tr_all, ignore_index=True)
    net_day = t.groupby('day').result.sum() - FEE * t.groupby('day').size()
    net_day = net_day.reindex(e.day.unique(), fill_value=0)
    row = {'variante': name, 'trades/tag': round(len(t) / days, 1),
           'netto/tag': round(net_day.mean(), 0), 'min tag': net_day.min(), 'median tag': net_day.median()}
    for cat in ['training', 'eval', 'test']:
        dd = e[e.cat == cat].day.unique()
        row[cat] = round(net_day[dd].mean(), 0)
    rows.append(row)
print(pd.DataFrame(rows).to_string(index=False))
print()
mx = pd.Series({day: best(d) for day, d in e.groupby('day')})
print(f'absolutes maximum (beste kombination ohne überlappung): {mx.mean():.0f} netto ticks pro tag (min {mx.min():.0f}, median {mx.median():.0f})')
print()

print('anteil label (ergebnis >= 20) nach stunde (chicago):')
h = e.groupby('hour').agg(einstiege=('result', 'size'), label20=('result', lambda r: (r >= 20).mean() * 100),
                         median=('result', 'median'))
print(h.round(1).to_string())
print()
e['atr_bin'] = pd.qcut(e.atr, 5)
print('anteil label (ergebnis >= 20) nach atr (quintile):')
print(e.groupby('atr_bin', observed=True).agg(einstiege=('result', 'size'),
      label20=('result', lambda r: (r >= 20).mean() * 100), median=('result', 'median'),
      mittel=('result', 'mean')).round(1).to_string())
print()
print('nach seite:')
print(e.groupby('side').agg(einstiege=('result', 'size'), label20=('result', lambda r: (r >= 20).mean() * 100),
                            mittel=('result', 'mean')).round(1).to_string())
e.to_csv(DIR + '/../all_entries.csv', index=False)
