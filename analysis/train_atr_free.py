""" Train the model of the candles without scale: do the candles tell anything about the coming price movement,
    once their scale, and with it the ATR, is taken out?

    Data: the directory of atr_free_dataset.py: the examples and the mid price label of run 4 (N041), side, up
    or down; as inputs the short and the long level of scaled_sequence() (prices 0..1 in the window, volume and
    delta as shares of the volume of the window) and the three volume profiles without scale of the footprint (N044).
    No spans and no order flow.

    Network and training as in run 4 (PyramidTCN, AdamW, inverse frequency weights, batch 512): only the inputs
    differ. Cross validation, control and predictions as in train_footprint.py, so that its evaluation applies:
    folds of contiguous days; per fold the AUC of each class on the held-out days, the AUC of the direction
    (up against down by p_up - p_down, on the moves only), and the predictions, model and normalizer
    (pred_<tag>_fold<k>.csv in the format of run 4).
    --control: the same with the labels shuffled within each day, so only what is common to a whole day remains.
    --epoch-auc: the AUCs of the held-out days after every epoch, a diagnosis of the training.

    usage: train_atr_free.py DATA_DIR OUT_DIR [--n-folds 5] [--folds 0,1] [--epochs 8] [--control] [--epoch-auc]
    e.g.   uv run python -I analysis/train_atr_free.py ../data/hephaistos/atr_free_1s ../data/analysis/atr_free/folds \
               --control
"""
import torch                                    # first: xgboost before torch crashes (two libomp copies)

import argparse
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, log_loss

from plutos.hephaistos.normalize import AtrFreeNormalizer, ATR_FREE
from plutos.hephaistos.tcn import PyramidTCN

NAMES = ['side', 'up', 'down']                  # the label of the data set is the index in this list
INFO = ['index', 'phase', 'atr', 'thr']         # kept for the evaluation, no input


def day_of(path: Path) -> str:
    return path.name.split('_')[1]


def load_days(directory: Path) -> list[dict]:
    """ the days of the data set by date, not by contract """
    days = []
    for path in sorted(directory.glob('*_atrfree.npz'), key=day_of):
        d = dict(np.load(path))
        if not np.isin(d['label'], range(len(NAMES))).all():
            raise ValueError(f"{path.name}: labels other than {NAMES}")
        if len(d['label']):
            d['day'] = day_of(path)
            days.append(d)
    return days


def shuffle_labels(days: list[dict], seed: int) -> list[dict]:
    rng = np.random.default_rng(seed)
    return [{**d, 'label': rng.permutation(d['label'])} for d in days]


def stack(days: list[dict], norm: AtrFreeNormalizer) -> tuple[dict, torch.Tensor]:
    """ the normalized inputs of the days and their labels """
    parts = [norm.transform(d) for d in days]
    x = {k: torch.from_numpy(np.concatenate([p[k] for p in parts])) for k in ATR_FREE}
    y = torch.from_numpy(np.concatenate([d['label'] for d in days]).astype(np.int64))
    return x, y


def new_model(x: dict) -> PyramidTCN:
    """ the PyramidTCN of run 4, its sizes from the inputs; no spans, so no scalars """
    return PyramidTCN(short_features=x['short'].shape[2], long_features=x['long'].shape[2],
                      profile_features=x['profile'].shape[2], bins=x['profile'].shape[1],
                      level_bins=(x['short_profile'].shape[1], x['long_profile'].shape[1]),
                      scalars=0, classes=len(NAMES))


def logits(model: PyramidTCN, x: dict, idx) -> torch.Tensor:
    """ the network on the examples idx (a slice or indices): an empty tensor in the place of the scalars """
    short, long, profile, *levels = (x[k][idx] for k in ATR_FREE)
    return model(short, long, profile, torch.empty(len(short), 0), *levels)


def predict(model: PyramidTCN, x: dict, batch: int = 4096) -> np.ndarray:
    """ the probabilities of side, up and down """
    model.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(x[ATR_FREE[0]]), batch):
            out.append(torch.softmax(logits(model, x, slice(i, i + batch)), dim=1))
    return torch.cat(out).numpy()


def aucs(y: np.ndarray, p: np.ndarray) -> dict:
    """ each class against the others, and the direction: up against down by p_up - p_down, on the moves only """
    row = {f'auc_{name}': roc_auc_score(y == c, p[:, c]) for c, name in enumerate(NAMES)}
    up, down = NAMES.index('up'), NAMES.index('down')
    moved = (y == up) | (y == down)
    row['auc_direction'] = roc_auc_score(y[moved] == up, (p[:, up] - p[:, down])[moved])
    return row


def train(x: dict, y: torch.Tensor, epochs: int, seed: int, tag: str, batch: int = 512,
          held: tuple = None) -> PyramidTCN:
    """ held: (x, y) of the held-out days, to print their AUCs after every epoch """
    torch.manual_seed(seed)
    model = new_model(x)
    print(f"[{tag}] model: {sum(q.numel() for q in model.parameters())} parameters, inputs "
          + ", ".join(f"{k} {tuple(v.shape[1:])}" for k, v in x.items()), flush=True)
    counts = torch.bincount(y, minlength=len(NAMES)).float()
    loss_fn = torch.nn.CrossEntropyLoss(weight=counts.sum() / (len(NAMES) * counts))      # inverse frequency
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    for epoch in range(epochs):
        model.train()
        t0, total = time.time(), 0.0
        perm = torch.randperm(len(y))
        for i in range(0, len(perm), batch):
            idx = perm[i:i + batch]
            loss = loss_fn(logits(model, x, idx), y[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
            total += loss.item() * len(idx)
        msg = f"[{tag}] epoch {epoch + 1}: train loss {total / len(y):.4f}, {time.time() - t0:.0f} s"
        if held is not None:
            msg += ", held out " + ", ".join(f"{k[4:]} {v:.4f}" for k, v in aucs(held[1].numpy(),
                                                                              predict(model, held[0])).items())
        print(msg, flush=True)
    return model


def run_fold(days, fold, folds, epochs, seed, out_dir, tag, epoch_auc=False, batch=512) -> dict:
    blocks = np.array_split(np.arange(len(days)), folds)
    held = set(blocks[fold])
    train_days = [d for i, d in enumerate(days) if i not in held]
    test_days = [d for i, d in enumerate(days) if i in held]
    norm = AtrFreeNormalizer().fit(train_days)
    xtr, ytr = stack(train_days, norm)
    xte, yte = stack(test_days, norm)
    print(f"[{tag}] fold {fold}: train {len(train_days)} days {len(ytr)} ex, held out {len(test_days)} days "
          f"{test_days[0]['day']}..{test_days[-1]['day']} {len(yte)} ex", flush=True)
    model = train(xtr, ytr, epochs, seed, f'{tag} fold {fold}', batch, held=(xte, yte) if epoch_auc else None)
    p = predict(model, xte)
    y = yte.numpy()
    row = {'tag': tag, 'fold': fold, 'first_day': test_days[0]['day'], 'last_day': test_days[-1]['day'],
           **aucs(y, p), 'log_loss': log_loss(y, p, labels=list(range(len(NAMES))))}
    print(f"[{tag}] fold {fold}: " + ", ".join(f"{k} {v:.4f}" for k, v in row.items() if k.startswith(('auc', 'log'))),
          flush=True)
    pred = pd.DataFrame({'day': np.concatenate([[d['day']] * len(d['label']) for d in test_days])})
    for k in INFO:
        pred[k] = np.concatenate([d[k] for d in test_days])
    pred['label'] = [NAMES[i] for i in y]           # the label trained on (shuffled in the control)
    for c, name in enumerate(NAMES):
        pred[f'p_{name}'] = p[:, c]
    pred.to_csv(out_dir / f'pred_{tag}_fold{fold}.csv', index=False)
    torch.save(model.state_dict(), out_dir / f'model_{tag}_fold{fold}.pt')
    with open(out_dir / f'norm_{tag}_fold{fold}.pkl', 'wb') as f:
        pickle.dump(norm, f)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('data', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--folds', help='the folds to run, e.g. 0,1 (default: all)')
    ap.add_argument('--n-folds', type=int, default=5)
    ap.add_argument('--epochs', type=int, default=8)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--batch', type=int, default=512)
    ap.add_argument('--control', action='store_true', help='also with the labels shuffled within each day')
    ap.add_argument('--epoch-auc', action='store_true', help='print the AUCs of the held-out days after every epoch')
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    days = load_days(a.data)
    print(f"{len(days)} days, {sum(len(d['label']) for d in days)} examples, loaded in {time.time() - t0:.0f} s",
          flush=True)
    rows = []
    runs = [('real', days)] + ([('control', shuffle_labels(days, a.seed))] if a.control else [])
    for fold in [int(f) for f in a.folds.split(',')] if a.folds else range(a.n_folds):
        for tag, ds in runs:            # model and control fold by fold: comparable early
            rows.append(run_fold(ds, fold, a.n_folds, a.epochs, a.seed, a.out, tag, a.epoch_auc, a.batch))
            pd.DataFrame(rows).to_csv(a.out / 'folds.csv', index=False)
    result = pd.DataFrame(rows)
    print(result.round(4).to_string(index=False))
    print(result.groupby('tag')[[c for c in result.columns if c.startswith('auc')]].agg(['mean', 'min', 'max']).round(4).T)
    print(f"total {time.time() - t0:.0f} s")


if __name__ == '__main__':
    main()
