"""Idea 1b: adapt HSEmotion's head with a soft worst-group objective (2026-12-04).

Follows docs/dataset_expansion/PROTOCOL_IDEA1B_GROUP_DRO_2026-12-04.md, written before this script was run.
Same pipeline as idea 1 (evaluate_head_adaptation_2026-12-04.py: dynamic CLAHE, raw HSEmotion features, 7-class head
starting at HSEmotion's weights); only the training objective changes to
(1/eta) * log sum_g exp(eta * L_g) + lambda/2 * ||theta - theta0||^2 over the three brightness groups.
lambda and eta are chosen by an inner 4-fold StratifiedGroupKFold on the worst accuracy of Dark and Dark Medium.
Compared with idea 1 (saved predictions) and HSEmotion 7-class. Writes model_eval_group_dro/ (refuses if it exists).
Usage: .venv/bin/python -B docs/dataset_expansion/evaluate_group_dro_2026-12-04.py collected_2026-12-03_2350
"""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import minimize
from sklearn.model_selection import StratifiedGroupKFold

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ha", HERE / "evaluate_head_adaptation_2026-12-04.py")
ha = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ha)
ev, it3 = ha.ev, ha.it3
OUT = ev.COL / "model_eval_group_dro"
GRID = [(lam, eta) for lam in ha.LAMBDAS for eta in (1.0, 10.0)]
GROUP_NAMES = ["Dark", "Dark Medium", "Light Medium"]
DRO, ADAPT, HSE7 = "CLAHE + HSE-kepala DRO", ha.ADAPT, ha.HSE7


def fit_dro(X, y, g, theta0, lam, eta):
    Xb = np.hstack([X, np.ones((len(X), 1))])
    Y = np.eye(len(ha.CLASSES))[[ha.CLASSES.index(c) for c in y]]
    masks = [g == k for k in GROUP_NAMES if np.any(g == k)]
    shape = theta0.shape

    def f(t):
        th = t.reshape(shape)
        z = Xb @ th.T
        z -= z.max(1, keepdims=True)
        p = np.exp(z)
        p /= p.sum(1, keepdims=True)
        ce = -np.sum(Y * np.log(p + 1e-12), 1)
        L = np.array([ce[m].mean() for m in masks])
        w = np.exp(eta * (L - L.max()))
        w /= w.sum()  # gradient of the log-sum-exp with respect to each group loss
        grad = np.zeros_like(th)
        for wk, m in zip(w, masks):
            grad += wk * (p[m] - Y[m]).T @ Xb[m] / m.sum()
        d = th - theta0
        loss = L.max() + np.log(np.sum(np.exp(eta * (L - L.max())))) / eta + lam / 2 * np.sum(d * d)
        return loss, (grad + lam * d).ravel()
    return minimize(f, theta0.ravel(), jac=True, method="L-BFGS-B", options={"maxiter": 500}).x.reshape(shape)


def worst_two(pred, y, g):
    return min(np.mean(pred[g == k] == y[g == k]) for k in ("Dark", "Dark Medium") if np.any(g == k))


def choose(X, y, g, groups, theta0):
    inner = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=ev.SEED)
    splits = list(inner.split(X, y, groups))
    scores = {}
    for lam, eta in GRID:
        pred = np.empty(len(y), dtype=object)
        for tr, va in splits:
            pred[va] = ha.predict(X[va], fit_dro(X[tr], y[tr], g[tr], theta0, lam, eta))
        scores[(lam, eta)] = worst_two(pred, y, g)
    best = max(scores.values())
    return sorted((k for k, s in scores.items() if s == best), key=lambda k: (-k[0], k[1]))[0]


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    sess = it3.feature_session()
    _, _, theta0 = ha.prior_head()
    rows = list(csv.DictReader(open(ev.COL / "model_eval_head_adaptation/predictions.csv")))
    meta = {r["case_id"]: r for r in csv.DictReader(open(ev.SET / "mapping.csv"))}
    excluded = {r["case_id"] for r in csv.DictReader(open(ev.SET / "identity_review/exclusions.csv"))}
    _, cvgroup = ev.window_and_groups({c: m for c, m in meta.items() if c not in excluded})
    X = []
    for r in rows:
        cl = ev.apply_strategy_b_clahe(cv2.imread(str(ev.SET / "crops" / f"{r['case']}.jpg")))[0]
        X.append(sess.run([it3.FEAT], {"input": it3.preprocess(cv2.cvtColor(cl, cv2.COLOR_BGR2RGB))})[0].flatten())
    X = np.stack(X).astype(np.float64)
    y = np.array([r["gt"] for r in rows])
    g = np.array([r["group"] for r in rows])
    groups = np.array([cvgroup[r["case"]] for r in rows])
    pred, chosen = np.empty(len(y), dtype=object), []
    for tr, te in StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=ev.SEED).split(X, y, groups):
        lam, eta = choose(X[tr], y[tr], g[tr], groups[tr], theta0)
        chosen.append([lam, eta])
        pred[te] = ha.predict(X[te], fit_dro(X[tr], y[tr], g[tr], theta0, lam, eta))
    for r, p in zip(rows, pred):
        r[DRO] = p

    res = {"protocol": "docs/dataset_expansion/PROTOCOL_IDEA1B_GROUP_DRO_2026-12-04.md",
           "lambda_eta_chosen_per_outer_fold": chosen}
    for c in (HSE7, ADAPT, DRO):
        res[c] = ha.summary(rows, c)
    res["primary_delta_gap_dro_minus_adapt"] = {
        "value": round(ev.gaps(rows, DRO)["rendah_minus_sedang"] - ev.gaps(rows, ADAPT)["rendah_minus_sedang"], 3),
        "ci": ev.boot_ci(rows, lambda s: ev.gaps(s, DRO)["rendah_minus_sedang"] - ev.gaps(s, ADAPT)["rendah_minus_sedang"])}
    res["delta_worst_dro_minus_adapt"] = ev.boot_ci(rows, lambda s: ev.gaps(s, DRO)["worst_group_acc"] - ev.gaps(s, ADAPT)["worst_group_acc"])
    res["mcnemar_adapt_vs_dro"] = ev.mcnemar(rows, ADAPT, DRO)
    res["mcnemar_hse7_vs_dro"] = ev.mcnemar(rows, HSE7, DRO)

    video = np.array([r["window"].split(":")[0] for r in rows])
    windows = np.array([r["window"] for r in rows])
    cross = {}
    for v in sorted(set(video)):
        tr, te = video != v, video == v
        lam, eta = choose(X[tr], y[tr], g[tr], windows[tr], theta0)
        p = ha.predict(X[te], fit_dro(X[tr], y[tr], g[tr], theta0, lam, eta))
        sub = [dict(r, **{"_x": q}) for r, q in zip(np.array(rows, dtype=object)[te], p)]
        acc = lambda c, k=None: round(float(np.mean([r[c] == r["gt"] for r in sub if k is None or r["group"] == k])), 3)
        cross[f"test_{v}"] = {"n": len(sub), "lambda_eta": [lam, eta], "dro_acc": acc("_x"), "hse7_acc": acc(HSE7),
                              "dro_gap": round(acc("_x", "Dark") - acc("_x", "Dark Medium"), 3),
                              "hse7_gap": round(acc(HSE7, "Dark") - acc(HSE7, "Dark Medium"), 3),
                              "mcnemar_hse7_vs_dro": ev.mcnemar(sub, HSE7, "_x")}
    res["cross_recording"] = cross

    votes = {c["case_id"]: json.loads(c["expression_votes"]) for c in csv.DictReader(open(ev.COL / "case_summary_finished.csv"))}
    high = [r for r in rows if votes[r["case"]].get(r["gt"], 0) >= 3]
    res["high_agreement"] = {c: {k: v for k, v in ha.summary(high, c).items() if k != "angry"} for c in (HSE7, ADAPT, DRO)}

    OUT.mkdir()
    with open(OUT / "predictions.csv", "x", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    json.dump(res, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
