"""
Challenger models for the business-quality grade: does a different kind of model get closer to FF's grade than our
gates rule (quality.Rule)?  Run inside the weekly re-check (quality_validate.run → res["models"]).

Same stocks, same 75 / 25 split, same numbers (quality_validate.ours). Each model's settings are picked by 5-fold
cross-validation inside the fitting 75 % only, and the challenger to report is the one with the best cross-validated
score — the held-out 25 % is only used to report, never to choose, so a lucky model on 49 stocks can't win by chance.

  gates     the rule in use: Poor on any red flag, Good on all the good marks (thresholds fitted)
  logistic  multinomial logistic regression on the figures (L2 strength by CV)
  tree      a small decision tree (depth 2–4, by CV) — readable as a few if/else lines
  knn       the k most similar stocks' FF grades (k by CV)
  vote      majority of the four above (a tie goes to the gates rule)

Plain numpy: the env has no scikit-learn. The gates rule stays the one that grades stocks; a challenger that does
better is reported so a session can look at switching (never switched automatically).
"""
from __future__ import annotations

import hashlib
from collections import Counter

import numpy as np

GRADES = ("good", "moderate", "poor")
FEATURES = ("roce_med5", "roce_last", "rev_cagr3", "rev_cagr5", "pat_cagr5", "cfo_pat5", "fcf_pos5",
            "loss_years5", "de", "promoter", "promoter_chg", "opm_sd", "is_bank")
CLIP = {"rev_cagr3": (-50, 100), "rev_cagr5": (-50, 100), "pat_cagr5": (-60, 150), "cfo_pat5": (-200, 300),
        "de": (0, 5), "roce_med5": (-30, 80), "roce_last": (-30, 80), "opm_sd": (0, 30), "promoter_chg": (-20, 20)}


def _raw(items):
    X = np.full((len(items), len(FEATURES)), np.nan)
    for i, (m, _) in enumerate(items):
        for j, f in enumerate(FEATURES):
            v = m.get(f)
            if v is not None:
                v = float(v)
                lo, hi = CLIP.get(f, (-1e9, 1e9))
                X[i, j] = min(max(v, lo), hi)
    y = np.array([GRADES.index(g) for _, g in items])
    return X, y


class Prep:
    """Median fill + missing flags + scaling, learnt on the training rows only."""
    def fit(self, X):
        self.med = np.nanmedian(np.where(np.isnan(X).all(0), 0, X), axis=0)
        self.med = np.where(np.isnan(self.med), 0, self.med)
        Z = self._fill(X)
        self.mu, self.sd = Z.mean(0), Z.std(0) + 1e-9
        return self

    def _fill(self, X):
        miss = np.isnan(X)
        return np.hstack([np.where(miss, self.med, X), miss[:, [FEATURES.index("pat_cagr5"), FEATURES.index("cfo_pat5")]]])

    def __call__(self, X):
        return (self._fill(X) - self.mu) / self.sd


# ---------- models ----------

class Logistic:
    def __init__(self, l2=1.0):
        self.l2 = l2

    def fit(self, X, y):
        self.p = Prep().fit(X)
        Z = self.p(X)
        n, d = Z.shape
        W, b = np.zeros((d, 3)), np.zeros(3)
        Y = np.eye(3)[y]
        for _ in range(800):
            P = _softmax(Z @ W + b)
            G = P - Y
            W -= 0.1 * (Z.T @ G / n + self.l2 * W / n)
            b -= 0.1 * G.mean(0)
        self.W, self.b = W, b
        return self

    def predict(self, X):
        return (self.p(X) @ self.W + self.b).argmax(1)


def _softmax(A):
    A = A - A.max(1, keepdims=True)
    E = np.exp(A)
    return E / E.sum(1, keepdims=True)


class Tree:
    def __init__(self, depth=3, min_leaf=5):
        self.depth, self.min_leaf = depth, min_leaf

    def fit(self, X, y):
        self.p = Prep().fit(X)
        self.root = self._grow(self.p._fill(X), y, self.depth)
        return self

    def _grow(self, X, y, depth):
        counts = np.bincount(y, minlength=3)
        node = {"leaf": int(counts.argmax()), "n": counts.tolist()}
        if depth == 0 or len(y) < 2 * self.min_leaf or counts.max() == len(y):
            return node
        best = None
        gini = lambda c: 1 - ((c / c.sum()) ** 2).sum() if c.sum() else 0
        for j in range(X.shape[1]):
            for t in np.unique(np.quantile(X[:, j], np.linspace(0.05, 0.95, 19))):
                left = X[:, j] <= t
                nl = left.sum()
                if nl < self.min_leaf or len(y) - nl < self.min_leaf:
                    continue
                g = (nl * gini(np.bincount(y[left], minlength=3)) +
                     (len(y) - nl) * gini(np.bincount(y[~left], minlength=3))) / len(y)
                if best is None or g < best[0]:
                    best = (g, j, t, left)
        if best is None or best[0] >= gini(counts) - 1e-9:
            return node
        _, j, t, left = best
        return {"f": j, "t": float(t), "l": self._grow(X[left], y[left], depth - 1),
                "r": self._grow(X[~left], y[~left], depth - 1), **node}

    def predict(self, X):
        Z = self.p._fill(X)
        out = []
        for row in Z:
            n = self.root
            while "f" in n:
                n = n["l"] if row[n["f"]] <= n["t"] else n["r"]
            out.append(n["leaf"])
        return np.array(out)

    def rules(self) -> list[str]:
        names = list(FEATURES) + ["pat_cagr5 missing", "cfo_pat5 missing"]
        out = []
        def walk(n, path):
            if "f" not in n:
                out.append(f"{' and '.join(path) or 'always'} → {GRADES[n['leaf']]} ({'/'.join(map(str, n['n']))})")
                return
            walk(n["l"], path + [f"{names[n['f']]} ≤ {n['t']:.1f}"])
            walk(n["r"], path + [f"{names[n['f']]} > {n['t']:.1f}"])
        walk(self.root, [])
        return out


class KNN:
    def __init__(self, k=9):
        self.k = k

    def fit(self, X, y):
        self.p = Prep().fit(X)
        self.Z, self.y = self.p(X), y
        return self

    def predict(self, X):
        Z = self.p(X)
        d = ((Z[:, None, :] - self.Z[None, :, :]) ** 2).sum(2)
        nn = np.argsort(d, 1)[:, :self.k]
        return np.array([np.bincount(self.y[r], minlength=3).argmax() for r in nn])


FAMILIES = {
    "logistic": [{"l2": v} for v in (0.3, 1, 3, 10, 30)],
    "tree": [{"depth": d, "min_leaf": m} for d in (2, 3, 4) for m in (5, 10)],
    "knn": [{"k": k} for k in (5, 9, 15, 25)],
}
CLASSES = {"logistic": Logistic, "tree": Tree, "knn": KNN}


def _folds(n, k=5):
    order = sorted(range(n), key=lambda i: hashlib.md5(str(i).encode()).hexdigest())
    return [order[i::k] for i in range(k)]


def _cv(cls, params, X, y, k=5) -> float:
    hits = 0
    for test in _folds(len(y), k):
        mask = np.ones(len(y), bool)
        mask[test] = False
        model = cls(**params).fit(X[mask], y[mask])
        hits += (model.predict(X[~mask]) == y[~mask]).sum()
    return hits / len(y)


def _vote_pred(gp, preds):
    out = []
    for i in range(len(gp)):
        c = Counter([gp[i]] + [p[i] for p in preds])
        top = max(c.values())
        out.append(gp[i] if c[gp[i]] == top else c.most_common(1)[0][0])
    return np.array(out)


def _vote(train_items, test_items, Xtr, ytr, Xte, yte, gates_rule, gates_fit, params) -> dict:
    from . import quality as q
    gidx = lambda rule, items: np.array([GRADES.index(q.grade(m, rule)[0] or "moderate") for m, _ in items])
    hits = 0
    for f in _folds(len(ytr)):
        mask = np.ones(len(ytr), bool)
        mask[f] = False
        rule = gates_fit([x for i, x in enumerate(train_items) if mask[i]])
        held = [train_items[i] for i in f]
        preds = [CLASSES[k](**p).fit(Xtr[mask], ytr[mask]).predict(Xtr[~mask]) for k, p in params.items()]
        hits += (_vote_pred(gidx(rule, held), preds) == ytr[~mask]).sum()
    preds = [CLASSES[k](**p).fit(Xtr, ytr).predict(Xte) for k, p in params.items()]
    pred = _vote_pred(gidx(gates_rule, test_items), preds)
    return {"cv": round(float(hits / len(ytr)), 3), "params": None,
            "test": round(float((pred == yte).mean()), 3) if len(yte) else None,
            "confusion_test": {GRADES[a]: {GRADES[b]: int(((yte == a) & (pred == b)).sum()) for b in range(3)}
                               for a in range(3)}}


def compare(train_items, test_items, gates_rule=None, gates_fit=None) -> dict:
    """Every family tuned by CV on train; scored on test. `gates_fit(items) -> rule` and the fitted gates rule let the
    gates rule be cross-validated the same way, so the families compare on equal terms."""
    from . import quality as q
    Xtr, ytr = _raw(train_items)
    Xte, yte = _raw(test_items)
    out = {}
    if gates_rule is not None:
        acc = lambda rule, items: sum(q.grade(m, rule)[0] == g for m, g in items) / len(items) if items else None
        cv = None
        if gates_fit is not None:
            folds, hits = _folds(len(train_items)), 0
            for f in folds:
                fs = set(f)
                rule = gates_fit([x for i, x in enumerate(train_items) if i not in fs])
                hits += sum(q.grade(train_items[i][0], rule)[0] == train_items[i][1] for i in f)
            cv = hits / len(train_items)
        out["gates"] = {"cv": cv, "test": acc(gates_rule, test_items), "params": None}
    for fam, grid in FAMILIES.items():
        scores = [(_cv(CLASSES[fam], p, Xtr, ytr), p) for p in grid]
        cv, params = max(scores, key=lambda s: s[0])
        model = CLASSES[fam](**params).fit(Xtr, ytr)
        pred = model.predict(Xte)
        out[fam] = {"cv": round(float(cv), 3), "params": params,
                    "test": round(float((pred == yte).mean()), 3) if len(yte) else None,
                    "confusion_test": {GRADES[a]: {GRADES[b]: int(((yte == a) & (pred == b)).sum()) for b in range(3)}
                                       for a in range(3)}}
        if fam == "tree":
            out[fam]["rules"] = model.rules()
    if gates_rule is not None and gates_fit is not None:
        out["vote"] = _vote(train_items, test_items, Xtr, ytr, Xte, yte, gates_rule, gates_fit,
                            {f: out[f]["params"] for f in FAMILIES})
    challengers = {k: v for k, v in out.items() if k != "gates"}
    best = max(challengers, key=lambda k: challengers[k]["cv"])
    return {"models": out, "best_challenger": best, "majority_test": round(
        float((yte == Counter(ytr.tolist()).most_common(1)[0][0]).mean()), 3) if len(yte) else None}
