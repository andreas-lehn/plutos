""" does the aggressor volume separate profitable entries from the others? """
import sys, glob, re
import numpy as np, pandas as pd
O = sys.argv[1]
e = pd.read_csv(O + '/all_entries.csv')
feat = []
for f in glob.glob(O + '/flow/*_flow.csv'):
    d = pd.read_csv(f)
    day = re.search(r'(\d{4}-\d\d-\d\d)', f).group(1)
    delta = d.buy - d.sell
    out = pd.DataFrame({'day': day, 'index': d['index']})
    for k in [1, 5, 15, 50]:
        out[f'cd{k}'] = delta.rolling(k).sum() / d.volume.rolling(k).sum().clip(lower=1)
    out['vol_rel'] = d.volume / d.volume.rolling(30).mean().shift(1).clip(lower=1)
    feat.append(out)
feat = pd.concat(feat, ignore_index=True)
s = pd.concat([pd.read_csv(f, usecols=['index', 'side', 'mom5', 'mom15']).assign(day=re.search(r'(\d{4}-\d\d-\d\d)', f).group(1))
               for f in glob.glob(O + '/sit/*_situation.csv')], ignore_index=True)
m = e.merge(feat, on=['day', 'index']).merge(s, on=['day', 'index', 'side'])
for k in [1, 5, 15, 50]:
    m[f'cd{k}'] = m[f'cd{k}'] * m.side          # > 0: aggressors push in trading direction
print('einstiege:', len(m), '  basisrate >=50: %.1f%%   mittel %.2f' % ((m.result >= 50).mean() * 100, m.result.mean()))
print()

def table(col, q=5):
    b = pd.qcut(m[col], q, duplicates='drop')
    return m.groupby(b, observed=True).agg(einstiege=('result', 'size'),
        label50=('result', lambda r: (r >= 50).mean() * 100), mittel=('result', 'mean'),
        schnell_raus=('duration', lambda d: (d <= 2).mean() * 100)).round(2)

for col in ['cd1', 'cd5', 'cd15', 'cd50']:
    print(f'== {col}: kumuliertes delta der letzten {col[2:]} kerzen / volumen, in handelsrichtung')
    print(table(col).to_string()); print()

print('== divergenz und bestätigung (15 kerzen):')
for name, cond in [('kurs gegen richtung, delta in richtung (divergenz)', (m.mom15 < -0.5) & (m.cd15 > 0.05)),
                   ('kurs in richtung, delta in richtung (bestätigung)', (m.mom15 > 0.5) & (m.cd15 > 0.05)),
                   ('kurs in richtung, delta gegen richtung', (m.mom15 > 0.5) & (m.cd15 < -0.05)),
                   ('kurs gegen richtung, delta gegen richtung', (m.mom15 < -0.5) & (m.cd15 < -0.05))]:
    g = m[cond]
    print(f'{name:52s} {len(g):6d}  label50 {(g.result >= 50).mean()*100:5.1f}%  mittel {g.result.mean():6.2f}')
print()
top = m[m.cd5 >= m.cd5.quantile(.95)]
print(f'oberste 5% cd5: {len(top)} einstiege  label50 {(top.result >= 50).mean()*100:.1f}%  mittel {top.result.mean():.2f}')
top = m[m.cd1 >= m.cd1.quantile(.95)]
print(f'oberste 5% cd1: {len(top)} einstiege  label50 {(top.result >= 50).mean()*100:.1f}%  mittel {top.result.mean():.2f}')
