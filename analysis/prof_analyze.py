""" does the volume profile separate profitable entries from the others? """
import sys, glob, re
import pandas as pd
O = sys.argv[1]
e = pd.read_csv(O + '/all_entries.csv')
p = pd.concat([pd.read_csv(f).assign(day=re.search(r'(\d{4}-\d\d-\d\d)', f).group(1)) for f in glob.glob(O + '/prof/*_profile.csv')], ignore_index=True)
m = e.merge(p, on=['day', 'index', 'side'])
print('einstiege:', len(m), '  basisrate >=50: %.1f%%   mittel %.2f' % ((m.result >= 50).mean() * 100, m.result.mean()))
print()
rows = []
for col in [c for c in p.columns if c.startswith(('sess_', 'prev_'))]:
    d = m.dropna(subset=[col])
    b = pd.qcut(d[col], 5, duplicates='drop')
    g = d.groupby(b, observed=True).result
    lab = g.apply(lambda r: (r >= 50).mean() * 100).values
    mean = g.mean().values
    edges = [f'{iv.left:.2f}..{iv.right:.2f}' for iv in g.mean().index]
    rows.append([col] + [f'{l:4.1f}% {mu:+5.2f}' for l, mu in zip(lab, mean)] + [''] * (5 - len(lab)))
print('anteil >=50 und mittleres ergebnis je fünftel (niedrig -> hoch):')
print(pd.DataFrame(rows, columns=['merkmal', 'q1', 'q2', 'q3', 'q4', 'q5']).to_string(index=False))
print()
print('klassische situationen:')
for name, cond in [
    ('lücke (dichte < 0.3), nächster knoten > 2 atr voraus', (m.sess_density < .3) & (m.sess_room > 2)),
    ('abprall: knoten < 0.5 atr hinter uns, > 2 atr platz', (m.sess_support < .5) & (m.sess_room > 2)),
    ('vor wand: knoten < 0.5 atr voraus', m.sess_room < .5),
    ('vorsession: abprall an knoten, > 2 atr platz', (m.prev_support < .5) & (m.prev_room > 2)),
    ('vorsession: vor wand', m.prev_room < .5),
    ('kein knoten voraus (neues terrain, sess)', m.sess_room >= 50),
    ('kein knoten voraus (neues terrain, prev)', m.prev_room >= 50),
]:
    g = m[cond]
    print(f'{name:55s} {len(g):6d}  label50 {(g.result >= 50).mean()*100:5.1f}%  mittel {g.result.mean():+6.2f}  schnell raus {(g.duration<=2).mean()*100:4.0f}%')
