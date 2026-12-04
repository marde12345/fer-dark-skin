"""Idea 1: adapt HSEmotion's own classifier head to the Papuan crops (2026-12-04).

Follows docs/dataset_expansion/PROTOCOL_IDEA1_HEAD_ADAPTATION_2026-12-04.md, written before this script was run.
Candidate (inclusive adapted model): dynamic CLAHE, RGB, HSEmotion preprocessing, raw 1280-d tensor onnx::Gemm_952,
then a 7-class linear head that starts at HSEmotion's own weights (Contempt row dropped) and is trained with mean
cross-entropy plus (lambda / 2) * ||theta - theta0||^2 by L-BFGS. Lambda is chosen by an inner 4-fold
StratifiedGroupKFold inside each outer training fold (accuracy). Outer evaluation is identical to iteration 3.
Baselines: HSEmotion 7-class (argmax without Contempt, the primary comparison), HSEmotion as used (8 classes), the
same adaptation without CLAHE, and the iteration-3 inclusive expression model (saved predictions).
Sensitivity: cross-recording (train on one recording, test on the other; lambda chosen over 60 s windows of the
training recording, a recorded protocol deviation) and the high-agreement subset.
Writes model_eval_head_adaptation/ in the collected folder (refuses if it exists).
Usage: .venv/bin/python -B docs/dataset_expansion/evaluate_head_adaptation_2026-12-04.py collected_2026-12-03_2350
"""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import onnx
from onnx import numpy_helper
from scipy.optimize import minimize
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("it3", HERE / "evaluate_iteration3_2026-12-04.py")
it3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(it3)
ev = it3.ev
OUT = ev.COL / "model_eval_head_adaptation"
LAMBDAS = [0.001, 0.01, 0.1, 1.0, 10.0]
HSE_ORDER = ["Angry", "Contempt", "Disgust", "Fear", "Happy", "Neutral", "Sad", "Surprise"]  # checked below
CLASSES = [c for c in HSE_ORDER if c != "Contempt"]
ADAPT, ADAPT_RAW, HSE7, HSE, INC = ("CLAHE + HSE-kepala adaptasi", "HSE-kepala adaptasi", "HSEmotion 7 kelas",
                                    "HSEmotion RGB", "CLAHE + HSE-fitur + LR")


def prior_head():
    m = onnx.load(str(it3.os.path.expanduser("~/.hsemotion/enet_b0_8_best_vgaf.onnx")))
    init = {i.name: numpy_helper.to_array(i) for i in m.graph.initializer}
    W, b = init["classifier.0.weight"].astype(np.float64), init["classifier.0.bias"].astype(np.float64)
    keep = [HSE_ORDER.index(c) for c in CLASSES]
    return W, b, np.hstack([W[keep], b[keep, None]])  # theta0: 7 x 1281


def fit_head(X, y, theta0, lam):
    """Mean cross-entropy + lam/2 * ||theta - theta0||^2, L-BFGS from theta0. X: n x 1280 raw features."""
    Xb = np.hstack([X, np.ones((len(X), 1))])
    Y = np.eye(len(CLASSES))[[CLASSES.index(c) for c in y]]
    shape = theta0.shape

    def f(t):
        th = t.reshape(shape)
        z = Xb @ th.T
        z -= z.max(1, keepdims=True)
        p = np.exp(z)
        p /= p.sum(1, keepdims=True)
        d = th - theta0
        loss = -np.mean(np.sum(Y * np.log(p + 1e-12), 1)) + lam / 2 * np.sum(d * d)
        grad = (p - Y).T @ Xb / len(X) + lam * d
        return loss, grad.ravel()
    r = minimize(f, theta0.ravel(), jac=True, method="L-BFGS-B", options={"maxiter": 500})
    return r.x.reshape(shape)


def predict(X, theta):
    return [CLASSES[i] for i in np.argmax(np.hstack([X, np.ones((len(X), 1))]) @ theta.T, 1)]


def choose_lambda(X, y, groups, theta0):
    scores = {}
    inner = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=ev.SEED)
    for lam in LAMBDAS:
        correct = 0
        for tr, va in inner.split(X, y, groups):
            correct += sum(p == t for p, t in zip(predict(X[va], fit_head(X[tr], y[tr], theta0, lam)), y[va]))
        scores[lam] = correct / len(y)
    best = max(scores.values())
    return max(l for l, s in scores.items() if s == best), scores  # ties: the larger lambda, closer to HSEmotion


def outer_cv(X, y, groups, theta0):
    pred, chosen = np.empty(len(y), dtype=object), []
    for tr, te in StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=ev.SEED).split(X, y, groups):
        lam, _ = choose_lambda(X[tr], y[tr], groups[tr], theta0)
        chosen.append(lam)
        pred[te] = predict(X[te], fit_head(X[tr], y[tr], theta0, lam))
    return pred, chosen


def angry(rows, c):
    pred = sum(r[c] == "Angry" for r in rows)
    tp = sum(r[c] == "Angry" == r["gt"] for r in rows)
    neg = [r for r in rows if r["gt"] != "Angry"]
    return {"predicted": pred, "tp": tp, "precision": round(tp / pred, 3) if pred else None,
            "recall": round(tp / sum(r["gt"] == "Angry" for r in rows), 3),
            "f1": round(float(f1_score([r["gt"] for r in rows], [r[c] for r in rows], labels=["Angry"], average=None,
                                       zero_division=0)[0]), 3),
            "false_angry": round(float(np.mean([r[c] == "Angry" for r in neg])), 3)}


def summary(rows, c):
    acc = lambda s, g: float(np.mean([r[c] == r["gt"] for r in s if r["group"] == g]))
    g = ev.gaps(rows, c)
    return {"n": len(rows), "acc": {k: round(acc(rows, k), 3) for k in ev.GROUPS if any(r["group"] == k for r in rows)},
            "overall": round(float(np.mean([r[c] == r["gt"] for r in rows])), 3),
            "overall_ci": ev.boot_ci(rows, lambda s: float(np.mean([r[c] == r["gt"] for r in s]))),
            "macro_f1": round(float(f1_score([r["gt"] for r in rows], [r[c] for r in rows], labels=CLASSES,
                                             average="macro", zero_division=0)), 3),
            "gap": round(g["rendah_minus_sedang"], 3),
            "gap_ci": ev.boot_ci(rows, lambda s: ev.gaps(s, c)["rendah_minus_sedang"]),
            "worst": round(g["worst_group_acc"], 3), "angry": angry(rows, c)}


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    from hsemotion_onnx.facial_emotions import HSEmotionRecognizer
    order = [ev.HSE_MAP.get(v, v) for _, v in sorted(HSEmotionRecognizer(model_name="enet_b0_8_best_vgaf").idx_to_class.items())]
    assert order == HSE_ORDER, order
    sess = it3.feature_session()
    W, b, theta0 = prior_head()
    rows = list(csv.DictReader(open(ev.COL / "model_eval_iteration3/predictions.csv")))
    meta = {r["case_id"]: r for r in csv.DictReader(open(ev.SET / "mapping.csv"))}
    excluded = {r["case_id"] for r in csv.DictReader(open(ev.SET / "identity_review/exclusions.csv"))}
    _, cvgroup = ev.window_and_groups({c: m for c, m in meta.items() if c not in excluded})
    feats = {ADAPT_RAW: [], ADAPT: []}
    check8 = 0
    for r in rows:
        img = cv2.imread(str(ev.SET / "crops" / f"{r['case']}.jpg"))
        for name, im in ((ADAPT_RAW, img), (ADAPT, ev.apply_strategy_b_clahe(img)[0])):
            f = sess.run([it3.FEAT], {"input": it3.preprocess(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))})[0].flatten()
            feats[name].append(f.astype(np.float64))
        f0 = feats[ADAPT_RAW][-1]
        z8 = W @ f0 + b
        check8 += HSE_ORDER[int(np.argmax(z8))] == r[HSE]
        r[HSE7] = predict(f0[None], theta0)[0]
    y = np.array([r["gt"] for r in rows])
    groups = np.array([cvgroup[r["case"]] for r in rows])
    chosen = {}
    for name, F in feats.items():
        pred, chosen[name] = outer_cv(np.stack(F), y, groups, theta0)
        for r, p in zip(rows, pred):
            r[name] = p

    res = {"protocol": "docs/dataset_expansion/PROTOCOL_IDEA1_HEAD_ADAPTATION_2026-12-04.md",
           "checks": {"prior_head_reproduces_hsemotion_8class": f"{check8} of {len(rows)}",
                      "contempt_predictions_by_hsemotion": sum(r[HSE] == "Contempt" for r in rows)},
           "lambda_chosen_per_outer_fold": chosen}
    for c in (HSE, HSE7, ADAPT_RAW, ADAPT, INC):
        res[c] = summary(rows, c)
    res["primary_mcnemar_adapt_vs_hse7"] = ev.mcnemar(rows, HSE7, ADAPT)
    res["mcnemar_adapt_vs_hse8"] = ev.mcnemar(rows, HSE, ADAPT)
    res["mcnemar_adapt_vs_inclusive_expression"] = ev.mcnemar(rows, INC, ADAPT)
    for base in (HSE7, HSE):
        res[f"delta_vs_{base}"] = {
            "overall": ev.boot_ci(rows, lambda s, b=base: float(np.mean([r[ADAPT] == r["gt"] for r in s]) - np.mean([r[b] == r["gt"] for r in s]))),
            "gap": ev.boot_ci(rows, lambda s, b=base: ev.gaps(s, ADAPT)["rendah_minus_sedang"] - ev.gaps(s, b)["rendah_minus_sedang"]),
            "acc_dark": ev.boot_ci(rows, lambda s, b=base: float(np.mean([r[ADAPT] == r["gt"] for r in s if r["group"] == "Dark"]) - np.mean([r[b] == r["gt"] for r in s if r["group"] == "Dark"])))}

    # cross-recording: lambda chosen inside the training recording only
    video = np.array([r["window"].split(":")[0] for r in rows])
    X = np.stack(feats[ADAPT])
    cross = {}
    for v in sorted(set(video)):
        tr, te = video != v, video == v
        windows = np.array([r["window"] for r in rows])  # identity groups collapse to 2 within one recording (protocol deviation)
        lam, _ = choose_lambda(X[tr], y[tr], windows[tr], theta0)
        pred = predict(X[te], fit_head(X[tr], y[tr], theta0, lam))
        sub = [dict(r, **{"_x": p}) for r, p in zip(np.array(rows, dtype=object)[te], pred)]
        cross[f"test_{v}"] = {"n": len(sub), "lambda": lam,
                              "adapt_acc": round(float(np.mean([r["_x"] == r["gt"] for r in sub])), 3),
                              "hse7_acc": round(float(np.mean([r[HSE7] == r["gt"] for r in sub])), 3),
                              "hse8_acc": round(float(np.mean([r[HSE] == r["gt"] for r in sub])), 3),
                              "mcnemar_hse7_vs_adapt": ev.mcnemar(sub, HSE7, "_x")}
    res["cross_recording"] = cross

    votes = {c["case_id"]: json.loads(c["expression_votes"]) for c in csv.DictReader(open(ev.COL / "case_summary_finished.csv"))}
    high = [r for r in rows if votes[r["case"]].get(r["gt"], 0) >= 3]
    res["high_agreement"] = {c: {k: v for k, v in summary(high, c).items() if k != "angry"} for c in (HSE7, ADAPT)}
    res["high_agreement"]["mcnemar_hse7_vs_adapt"] = ev.mcnemar(high, HSE7, ADAPT)

    OUT.mkdir()
    with open(OUT / "predictions.csv", "x", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    json.dump(res, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
