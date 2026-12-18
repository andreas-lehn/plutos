""" anteil >= 50 and mean result per quintile of the situation features """
import sys, glob, re
import pandas as pd
T = sys.argv[1]
e = pd.read_csv(T + '/all_entries.csv')
s = pd.concat([pd.read_csv(f).assign(day=re.search(r'(\d{4}-\d\d-\d\d)', f).group(1)) for f in glob.glob(T + '/sit/*_situation.csv')], ignore_index=True)
m = e.merge(s.drop(columns='atr'), on=['day', 'index', 'side']); m['risk_atr'] = m.risk / m.atr
print('einstiege', len(m), ' basis >=50 %.1f%%  mittel %+.2f' % ((m.result >= 50).mean() * 100, m.result.mean()))
rows = []
for col in ['mom5', 'mom15', 'mom50', 'mom100', 'ema_dist', 'ema_slope', 'swing_own', 'swing_other', 'range_pos',
            'breakout', 'squeeze', 'vol_rel', 'body', 'close_in_candle', 'risk_atr', 'age']:
    try:
        b = pd.qcut(m[col], 5, duplicates='drop')
    except ValueError:
        continue
    g = m.groupby(b, observed=True).result
    lab, mu = g.apply(lambda r: (r >= 50).mean() * 100).values, g.mean().values
    rows.append([col] + [f'{l:4.1f}% {x:+6.2f}' for l, x in zip(lab, mu)] + [''] * (5 - len(lab)))
print(pd.DataFrame(rows, columns=['merkmal', 'q1', 'q2', 'q3', 'q4', 'q5']).to_string(index=False))
