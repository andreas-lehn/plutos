""" Train the entry model (notes N039, N040): the PyramidTCN separates profitable from unprofitable Kairos entries.

    Data: the directory 'train' of entry_dataset.py (training and eval days of datasetcategory; the test days are
    in 'test' and are not touched here). The side of the entry (+1 long, -1 short) is a third scalar input next to
    the two spans; the label is 1 if the trade earns more than its risk.

    Cross validation: folds of contiguous days; per fold the AUC on the held-out days and the predictions
    (pred_<tag>_fold<k>.csv) for the evaluation of the entries. --control: the same with the labels shuffled
    within each day, so only what is common to a whole day remains.
    --final: one model on the training days of datasetcategory, saved with its normalizer (for the test days),
    and its predictions on the eval days (pred_final_eval.csv), where the threshold of its signal is chosen.

    usage: train_entry.py DATA_DIR OUT_DIR [--n-folds 5] [--folds 0,1] [--epochs 8] [--control] [--final] [--epoch-auc]
    e.g.   uv run python -I analysis/train_entry.py ../data/hephaistos/entry_3s ../data/analysis/entry_3s --control
"""
import torch                                    # first: xgboost before torch crashes (two libomp copies)

import argparse
import pickle
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from plutos.hephaistos.datasetcategory import category_path
from plutos.hephaistos.normalize import Normalizer, LEVEL_PROFILES
from plutos.hephaistos.tcn import PyramidTCN

INFO = ['index', 'side', 'label', 'result', 'risk', 'atr']     # kept for the evaluation of the entries


def day_of(path: Path) -> str:
    return path.name.split('_')[1]


def load_days(directory: Path) -> list[dict]:
    days = []
    for path in sorted(directory.glob('*_pyramid.npz'), key=day_of):    # by date, not by contract
        d = dict(np.load(path))
        if len(d['label']):
            d['day'] = day_of(path)
            days.append(d)
    return days


def shuffle_labels(days: list[dict], seed: int) -> list[dict]:
    rng = np.random.default_rng(seed)
    return [{**d, 'label': rng.permutation(d['label'])} for d in days]


def features(day: dict, norm: Normalizer) -> dict[str, np.ndarray]:
    """ the normalized inputs in the order of PyramidTCN.forward(); the side joins the spans as a third scalar """
    x = norm.transform(day)
    x['spans'] = np.concatenate([x['spans'], day['side'][:, None].astype(np.float32)], axis=1)
    return x


def stack(days: list[dict], norm: Normalizer) -> tuple[dict, torch.Tensor]:
    parts = [features(d, norm) for d in days]
    x = {k: torch.from_numpy(np.concatenate([p[k] for p in parts])) for k in parts[0]}
    y = torch.from_numpy(np.concatenate([d['label'] for d in days]).astype(np.int64))
    return x, y


def build_model(x: dict) -> PyramidTCN:
    return PyramidTCN(short_features=x['short'].shape[2], long_features=x['long'].shape[2],
                      bins=x['profile'].shape[1], classes=2, scalars=x['spans'].shape[1],
                      level_bins=tuple(x[k].shape[1] for k in LEVEL_PROFILES if k in x))


def train(x: dict, y: torch.Tensor, epochs: int, seed: int, tag: str, batch: int = 512, held: tuple = None) -> PyramidTCN:
    """ held: (x, y) of the held-out days, to print their AUC after every epoch (a diagnosis of the training) """
    torch.manual_seed(seed)
    model = build_model(x)
    counts = torch.bincount(y, minlength=2).float()
    loss_fn = torch.nn.CrossEntropyLoss(weight=counts.sum() / (2 * counts))      # inverse frequency
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    for epoch in range(epochs):
        model.train()
        t0, total = time.time(), 0.0
        perm = torch.randperm(len(y))
        for i in range(0, len(perm), batch):
            idx = perm[i:i + batch]
            loss = loss_fn(model(*(x[k][idx] for k in x)), y[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
            total += loss.item() * len(idx)
        msg = f"[{tag}] epoch {epoch + 1}: train loss {total / len(y):.4f}, {time.time() - t0:.0f} s"
        if held is not None:
            msg += f", held-out auc {roc_auc_score(held[1].numpy(), predict(model, held[0])):.4f}"
        print(msg, flush=True)
    return model


def predict(model: PyramidTCN, x: dict, batch: int = 4096) -> np.ndarray:
    """ probability of a profitable entry """
    model.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(x['short']), batch):
            out.append(torch.softmax(model(*(x[k][i:i + batch] for k in x)), dim=1)[:, 1])
    return torch.cat(out).numpy()


def run_fold(days, fold, folds, epochs, seed, out_dir, tag, epoch_auc=False) -> dict:
    blocks = np.array_split(np.arange(len(days)), folds)
    held = set(blocks[fold])
    train_days = [d for i, d in enumerate(days) if i not in held]
    test_days = [d for i, d in enumerate(days) if i in held]
    norm = Normalizer().fit(train_days)
    xtr, ytr = stack(train_days, norm)
    xte, yte = stack(test_days, norm)
    print(f"[{tag}] fold {fold}: train {len(train_days)} days {len(ytr)} ex ({ytr.float().mean():.1%} positive), "
          f"held out {len(test_days)} days {test_days[0]['day']}..{test_days[-1]['day']} {len(yte)} ex", flush=True)
    model = train(xtr, ytr, epochs, seed, f'{tag} fold {fold}', held=(xte, yte) if epoch_auc else None)
    p = predict(model, xte)
    y = yte.numpy()
    sides = np.concatenate([d['side'] for d in test_days])
    row = {'tag': tag, 'fold': fold, 'first_day': test_days[0]['day'], 'last_day': test_days[-1]['day'],
           'auc': roc_auc_score(y, p), 'auc_long': roc_auc_score(y[sides > 0], p[sides > 0]),
           'auc_short': roc_auc_score(y[sides < 0], p[sides < 0])}
    print(f"[{tag}] fold {fold}: auc {row['auc']:.4f} (long {row['auc_long']:.4f}, short {row['auc_short']:.4f})", flush=True)
    pred = pd.DataFrame({'day': np.concatenate([[d['day']] * len(d['label']) for d in test_days])})
    for k in INFO:
        pred[k] = np.concatenate([d[k] for d in test_days])
    pred['label'] = y                                   # the label trained on (shuffled in the control)
    pred['p'] = p
    pred.to_csv(out_dir / f'pred_{tag}_fold{fold}.csv', index=False)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('data', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--folds', help='the folds to run, e.g. 0,1 (default: all)')
    ap.add_argument('--n-folds', type=int, default=5)
    ap.add_argument('--epochs', type=int, default=8)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--control', action='store_true')
    ap.add_argument('--final', action='store_true')
    ap.add_argument('--epoch-auc', action='store_true', help='print the AUC of the held-out days after every epoch')
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    days = load_days(a.data / 'train')
    print(f"{len(days)} training days, {sum(len(d['label']) for d in days)} examples, loaded in {time.time() - t0:.0f} s",
          flush=True)

    if a.final:
        category = {d['day']: category_path(date.fromisoformat(d['day'])) for d in days}
        fit_days = [d for d in days if category[d['day']] == 'training']
        eval_days = [d for d in days if category[d['day']] == 'eval']
        norm = Normalizer().fit(fit_days)
        x, y = stack(fit_days, norm)
        print(f"[final] {len(fit_days)} training days {len(y)} ex, eval days {len(eval_days)} for the threshold", flush=True)
        model = train(x, y, a.epochs, a.seed, 'final')
        torch.save(model.state_dict(), a.out / 'entry_model.pt')
        with open(a.out / 'entry_normalizer.pkl', 'wb') as f:
            pickle.dump(norm, f)
        xe, ye = stack(eval_days, norm)
        pred = pd.DataFrame({'day': np.concatenate([[d['day']] * len(d['label']) for d in eval_days])})
        for k in INFO:
            pred[k] = np.concatenate([d[k] for d in eval_days])
        pred['p'] = predict(model, xe)
        pred.to_csv(a.out / 'pred_final_eval.csv', index=False)
        print(f"[final] auc on the eval days {roc_auc_score(ye.numpy(), pred['p']):.4f}; "
              f"model, normalizer and eval predictions saved to {a.out}", flush=True)
        return

    rows = []
    runs = [('model', days)] + ([('control', shuffle_labels(days, a.seed))] if a.control else [])
    for fold in [int(f) for f in a.folds.split(',')] if a.folds else range(a.n_folds):
        for tag, ds in runs:            # model and control fold by fold: comparable early
            rows.append(run_fold(ds, fold, a.n_folds, a.epochs, a.seed, a.out, tag, a.epoch_auc))
            pd.DataFrame(rows).to_csv(a.out / 'folds.csv', index=False)
    print(pd.DataFrame(rows).groupby('tag')[['auc', 'auc_long', 'auc_short']].agg(['mean', 'min', 'max']).round(4))
    print(f"total {time.time() - t0:.0f} s")


if __name__ == '__main__':
    main()
