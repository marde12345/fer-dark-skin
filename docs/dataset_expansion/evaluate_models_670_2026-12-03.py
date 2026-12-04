"""Model evaluation on the 670-crop expansion set with the online majority labels (2026-12-03).

Ground truth: every finished annotator in the collected folder except A11 (excluded after review). A crop is kept when
at least two annotators gave an expression (not a technical flag), technical flags are fewer than half the votes,
and one expression has strictly more votes than any other. Ambiguous majorities are dropped (not an expression).

Conditions, as in the thesis: HSEmotion enet_b0_8_best_vgaf on the original crop; the same model after adaptive
CLAHE (fer_dataset.shared.clahe.apply_strategy_b_clahe); frozen ArcFace (buffalo_l w600k_r50) embeddings with a
balanced multinomial Logistic Regression, out-of-fold over 5 StratifiedGroupKFold folds. Images go to HSEmotion
as OpenCV BGR arrays, exactly as the thesis pipeline did. LR folds group crops that share a 60 s window of the same
video OR an identity cluster (identity_review/clusters.csv), because ArcFace embeddings encode identity.

All three models are compared on the same crops: those whose majority class has at least 5 crops (LR needs them).
Gaps: accuracy Kecerahan Rendah minus Kecerahan Sedang (primary, as in the thesis) and Rendah minus Tinggi.
95% intervals: 2,000 bootstrap resamples of the 60 s windows (seed 20261203). McNemar exact test for pairs.

Writes a new folder model_eval/ inside the collected folder (refuses if it exists).
Usage: .venv/bin/python -B docs/dataset_expansion/evaluate_models_670_2026-12-03.py [collected folder name]
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from fer_dataset.shared.clahe import apply_strategy_b_clahe  # noqa: E402

SET = REPO / "data/expansion_annotation_720_2026-12-03"
COL = SET / (sys.argv[1] if len(sys.argv) > 1 else "collected_2026-12-03")
OUT = COL / "model_eval"
EXCLUDED = {"A11"}
SEED, BOOT, WINDOW_S, MIN_CLASS = 20261203, 2000, 60, 5
SOURCE_FPS = {"pesta_babi": 25.0, "kuali-merah-putih": 30000 / 1001}  # from each run_config.json
HSE_MAP = {"Anger": "Angry", "Happiness": "Happy", "Sadness": "Sad"}
GROUPS = ["Dark", "Dark Medium", "Light Medium"]
CONDS = ["HSEmotion", "CLAHE + HSEmotion", "ArcFace + LR"]


def ground_truth():
    votes = defaultdict(list)
    for r in csv.DictReader(open(COL / "labels_finished.csv")):
        if r["annotator_id"] not in EXCLUDED:
            votes[r["case_id"]].append("TECH" if r["technical_flag"] else r["expression_label"])
    gt = {}
    for c, v in votes.items():
        ex = Counter(x for x in v if x != "TECH")
        if sum(ex.values()) < 2 or v.count("TECH") * 2 >= len(v):
            continue
        top = ex.most_common(2)
        if len(top) == 1 or top[0][1] > top[1][1]:
            if top[0][0] != "Ambiguous":
                gt[c] = top[0][0]
    return gt


def window_and_groups(meta):
    """60 s window per video, merged with identity clusters into CV groups (union find)."""
    frame = {c: int(re.search(r"_f(\d+)_face\d+$", m["crop_id"]).group(1)) for c, m in meta.items()}
    win = {c: f"{m['source_video']}:{int(frame[c] / (WINDOW_S * SOURCE_FPS[m['source_video']]))}" for c, m in meta.items()}
    par = {}

    def find(x):
        par.setdefault(x, x)
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for c in meta:
        par[find("W" + win[c])] = find("C" + c)
    for r in csv.DictReader(open(SET / "identity_review/clusters.csv")):
        if r["cluster"].startswith("K") and r["case_id"] in meta:
            par[find("C" + r["case_id"])] = find("K" + r["cluster"])
    return win, {c: find("C" + c) for c in meta}


def predict(cases, meta):
    from hsemotion_onnx.facial_emotions import HSEmotionRecognizer
    import insightface
    hse = HSEmotionRecognizer(model_name="enet_b0_8_best_vgaf")
    rec = insightface.model_zoo.get_model(str(Path.home() / ".insightface/models/buffalo_l/w600k_r50.onnx"),
                                          providers=["CPUExecutionProvider"])
    rec.prepare(ctx_id=0)
    out = {}
    for c in cases:
        img = cv2.imread(str(SET / "crops" / f"{c}.jpg"))
        p0, _ = hse.predict_emotions(img, logits=True)
        cl, lw, clip = apply_strategy_b_clahe(img)
        p1, _ = hse.predict_emotions(cl, logits=True)
        e = rec.get_feat(img).flatten().astype(np.float32)
        out[c] = {"hse": HSE_MAP.get(p0, p0), "clahe": HSE_MAP.get(p1, p1), "emb": e / np.linalg.norm(e),
                  "l_weighted": float(lw), "clip": float(clip)}
    return out


def metrics(rows, cond):
    res = {}
    for g in GROUPS:
        rs = [r for r in rows if r["group"] == g]
        if rs:
            res[g] = {"n": len(rs), "acc": float(np.mean([r[cond] == r["gt"] for r in rs])),
                      "macro_f1": float(f1_score([r["gt"] for r in rs], [r[cond] for r in rs], average="macro", zero_division=0))}
    res["overall_acc"] = float(np.mean([r[cond] == r["gt"] for r in rows]))
    return res


def gaps(rows, cond):
    m = metrics(rows, cond)
    return {"rendah_minus_sedang": m["Dark"]["acc"] - m["Dark Medium"]["acc"],
            "rendah_minus_tinggi": m["Dark"]["acc"] - m["Light Medium"]["acc"] if "Light Medium" in m else float("nan"),
            "f1_rendah_minus_sedang": m["Dark"]["macro_f1"] - m["Dark Medium"]["macro_f1"],
            "worst_group_acc": min(m[g]["acc"] for g in GROUPS if g in m)}


def boot_ci(rows, stat):
    rng = np.random.default_rng(SEED)
    blocks = defaultdict(list)
    for r in rows:
        blocks[r["window"]].append(r)
    ids = list(blocks)
    vals = []
    for _ in range(BOOT):
        sample = [r for b in rng.choice(ids, len(ids)) for r in blocks[b]]
        try:
            vals.append(stat(sample))
        except (KeyError, ValueError, ZeroDivisionError):
            continue
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return [round(float(lo), 3), round(float(hi), 3)]


def mcnemar(rows, a, b):
    ab = sum(1 for r in rows if r[a] == r["gt"] and r[b] != r["gt"])
    ba = sum(1 for r in rows if r[a] != r["gt"] and r[b] == r["gt"])
    return {"only_" + a: ab, "only_" + b: ba, "p": round(binomtest(ab, ab + ba, 0.5).pvalue, 4) if ab + ba else 1.0}


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    meta = {r["case_id"]: r for r in csv.DictReader(open(SET / "mapping.csv"))}
    excluded = {r["case_id"] for r in csv.DictReader(open(SET / "identity_review/exclusions.csv"))}
    meta = {c: m for c, m in meta.items() if c not in excluded}
    gt = ground_truth()
    win, cvgroup = window_and_groups(meta)
    pred = predict(sorted(gt), meta)
    counts = Counter(gt.values())
    classes = sorted(k for k, n in counts.items() if n >= MIN_CLASS)
    ev = [c for c in sorted(gt) if gt[c] in classes]
    X = np.stack([pred[c]["emb"] for c in ev])
    y = np.array([gt[c] for c in ev])
    groups = np.array([cvgroup[c] for c in ev])
    oof = np.empty(len(ev), dtype=object)
    for tr, te in StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED).split(X, y, groups):
        clf = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED).fit(X[tr], y[tr])
        oof[te] = clf.predict(X[te])
    rows = [{"case": c, "crop_id": meta[c]["crop_id"], "group": meta[c]["brightness_group"], "window": win[c],
             "gt": gt[c], "HSEmotion": pred[c]["hse"], "CLAHE + HSEmotion": pred[c]["clahe"], "ArcFace + LR": oof[i]}
            for i, c in enumerate(ev)]
    OUT.mkdir()
    with open(OUT / "predictions.csv", "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    R = {"n_gt_total": len(gt), "gt_counts": dict(counts), "classes_evaluated": classes, "n_evaluated": len(ev),
         "n_by_group": dict(Counter(r["group"] for r in rows)), "n_windows": len({r["window"] for r in rows}),
         "n_cv_groups": len(set(groups)), "conditions": {}}
    for cond in CONDS:
        m, g = metrics(rows, cond), gaps(rows, cond)
        R["conditions"][cond] = {"metrics": m, "gaps": {k: round(v, 3) for k, v in g.items()},
                                 "ci_rendah_minus_sedang": boot_ci(rows, lambda s: gaps(s, cond)["rendah_minus_sedang"]),
                                 "ci_rendah_minus_tinggi": boot_ci(rows, lambda s: gaps(s, cond)["rendah_minus_tinggi"])}
    R["delta_gap_clahe_minus_hse"] = {
        "value": round(gaps(rows, "CLAHE + HSEmotion")["rendah_minus_sedang"] - gaps(rows, "HSEmotion")["rendah_minus_sedang"], 3),
        "ci": boot_ci(rows, lambda s: gaps(s, "CLAHE + HSEmotion")["rendah_minus_sedang"] - gaps(s, "HSEmotion")["rendah_minus_sedang"])}
    R["mcnemar"] = {"hse_vs_clahe": mcnemar(rows, "HSEmotion", "CLAHE + HSEmotion"),
                    "hse_vs_arcface": mcnemar(rows, "HSEmotion", "ArcFace + LR")}
    R["changed_by_clahe"] = sum(1 for r in rows if r["HSEmotion"] != r["CLAHE + HSEmotion"])
    R["neutral_as_angry_hse"] = {g: f"{sum(1 for r in rows if r['group'] == g and r['gt'] == 'Neutral' and r['HSEmotion'] == 'Angry')} of "
                                    f"{sum(1 for r in rows if r['group'] == g and r['gt'] == 'Neutral')}" for g in GROUPS}
    R["hse_prediction_counts"] = dict(Counter(r["HSEmotion"] for r in rows))
    json.dump(R, open(OUT / "results.json", "x"), indent=1, default=float)
    print(json.dumps(R, indent=1, default=float))


if __name__ == "__main__":
    main()
