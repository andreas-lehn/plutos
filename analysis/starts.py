""" what characterizes the start of a profitable trend? """
import sys, glob, re
import pandas as pd
O = sys.argv[1]
e = pd.read_csv(O + '/all_entries.csv')
s = []
for f in glob.glob(O + '/sit/*_situation.csv'):
    d = pd.read_csv(f); d['day'] = re.search(r'(\d{4}-\d\d-\d\d)', f).group(1); s.append(d)
s = pd.concat(s, ignore_index=True)
m = e.merge(s.drop(columns='atr'), on=['day', 'index', 'side'])
m['risk_atr'] = m.risk / m.atr
print('einstiege mit merkmalen:', len(m), 'von', len(e))

# trends: clusters of entries with result >= 100, same side, gap <= 3 candles
w = m[m.result >= 100].sort_values(['day', 'side', 'index']).copy()
w['new'] = (w.day != w.day.shift()) | (w.side != w.side.shift()) | (w['index'] - w['index'].shift() > 3)
w['trend'] = w.new.cumsum()
starts = w[w.new]
tr = w.groupby('trend').agg(n=('index', 'size'), best=('result', 'max'), first=('result', 'first'))
days = m.day.nunique()
print(f'lohnende trends (einstieg >= 100 ticks): {len(tr)} = {len(tr)/days:.1f} pro tag; '
      f'lohnende einstiege pro trend median {tr.n.median():.0f}, bestes ergebnis median {tr.best.median():.0f}')
print()

feats = ['mom5', 'mom15', 'mom50', 'mom100', 'ema_dist', 'ema_slope', 'swing_own', 'swing_other',
         'range_pos', 'breakout', 'squeeze', 'vol_rel', 'body', 'close_in_candle', 'risk_atr', 'age']
loser = m[m.result < 0]
tab = pd.DataFrame({'trendstart': starts[feats].median(), 'alle': m[feats].median(), 'verlierer': loser[feats].median()})
print('median der merkmale (positiv = in handelsrichtung):')
print(tab.round(2).to_string())
print()

print('anteil ergebnis >= 50 je fünftel des merkmals (basisrate %.1f%%):' % ((m.result >= 50).mean() * 100))
rows = []
for f in feats:
    try:
        b = pd.qcut(m[f], 5, duplicates='drop')
    except ValueError:
        continue
    r = m.groupby(b, observed=True).result.apply(lambda x: (x >= 50).mean() * 100)
    rows.append([f] + [round(x, 1) for x in r.values] + [None] * (5 - len(r)) + [round(r.max() / max(r.min(), .1), 2)])
print(pd.DataFrame(rows, columns=['merkmal', 'q1 (niedrig)', 'q2', 'q3', 'q4', 'q5 (hoch)', 'max/min']).to_string(index=False))
