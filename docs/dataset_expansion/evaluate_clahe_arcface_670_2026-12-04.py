"""Fourth condition for iteration 2: adaptive CLAHE, then frozen ArcFace embeddings, then Logistic Regression.

This is the Melanin-Aware style combination (CLAHE before ArcFace, Purba et al. 2025) applied to expression.
Same 358 crops, majority labels, LR settings, StratifiedGroupKFold folds (identity clusters merged with 60 s windows,
seed 20261203), 60 s window bootstrap and McNemar tests as evaluate_models_670_2026-12-03.py. ArcFace receives the
CLAHE crop as an OpenCV BGR array, which InsightFace expects. Reads model_eval_rgb/predictions_rgb.csv for the other
conditions; writes model_eval_clahe_arcface/ (refuses if it exists).
Usage: .venv/bin/python -B docs/dataset_expansion/evaluate_clahe_arcface_670_2026-12-04.py collected_2026-12-03_2350
"""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ev", HERE / "evaluate_models_670_2026-12-03.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
OUT = ev.COL / "model_eval_clahe_arcface"
NEW = "CLAHE + ArcFace + LR"


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    import insightface
    rec = insightface.model_zoo.get_model(str(Path.home() / ".insightface/models/buffalo_l/w600k_r50.onnx"),
                                          providers=["CPUExecutionProvider"])
    rec.prepare(ctx_id=0)
    rows = list(csv.DictReader(open(ev.COL / "model_eval_rgb/predictions_rgb.csv")))
    meta = {r["case_id"]: r for r in csv.DictReader(open(ev.SET / "mapping.csv"))}
    excluded = {r["case_id"] for r in csv.DictReader(open(ev.SET / "identity_review/exclusions.csv"))}
    meta = {c: m for c, m in meta.items() if c not in excluded}
    _, cvgroup = ev.window_and_groups(meta)
    X = []
    for r in rows:
        cl, _, _ = ev.apply_strategy_b_clahe(cv2.imread(str(ev.SET / "crops" / f"{r['case']}.jpg")))
        e = rec.get_feat(cl).flatten().astype(np.float32)
        X.append(e / np.linalg.norm(e))
    X, y = np.stack(X), np.array([r["gt"] for r in rows])
    groups = np.array([cvgroup[r["case"]] for r in rows])
    oof = np.empty(len(rows), dtype=object)
    for tr, te in StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=ev.SEED).split(X, y, groups):
        clf = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=ev.SEED).fit(X[tr], y[tr])
        oof[te] = clf.predict(X[te])
    for r, p in zip(rows, oof):
        r[NEW] = p
    m, g = ev.metrics(rows, NEW), ev.gaps(rows, NEW)
    acc = {k: round(v["acc"], 3) for k, v in m.items() if isinstance(v, dict)}
    R = {"n": len(rows), "acc": acc, "overall": round(m["overall_acc"], 3),
         "overall_ci": ev.boot_ci(rows, lambda s: float(np.mean([r[NEW] == r["gt"] for r in s]))),
         "macro_f1": round(float(f1_score(y, oof.astype(str), average="macro", zero_division=0)), 3),
         "macro_f1_by_group": {k: round(v["macro_f1"], 3) for k, v in m.items() if isinstance(v, dict)},
         "gap": round(g["rendah_minus_sedang"], 3), "gap_ci": ev.boot_ci(rows, lambda s: ev.gaps(s, NEW)["rendah_minus_sedang"]),
         "gap_tinggi": round(g["rendah_minus_tinggi"], 3), "gap_tinggi_ci": ev.boot_ci(rows, lambda s: ev.gaps(s, NEW)["rendah_minus_tinggi"]),
         "worst_group": round(g["worst_group_acc"], 3),
         "delta_gap_vs_arcface": {"value": round(g["rendah_minus_sedang"] - ev.gaps(rows, "ArcFace + LR")["rendah_minus_sedang"], 3),
                                  "ci": ev.boot_ci(rows, lambda s: ev.gaps(s, NEW)["rendah_minus_sedang"] - ev.gaps(s, "ArcFace + LR")["rendah_minus_sedang"])},
         "delta_gap_vs_hse_rgb": {"value": round(g["rendah_minus_sedang"] - ev.gaps(rows, "HSEmotion RGB")["rendah_minus_sedang"], 3),
                                  "ci": ev.boot_ci(rows, lambda s: ev.gaps(s, NEW)["rendah_minus_sedang"] - ev.gaps(s, "HSEmotion RGB")["rendah_minus_sedang"])},
         "mcnemar_vs_arcface": ev.mcnemar(rows, "ArcFace + LR", NEW),
         "mcnemar_vs_hse_rgb": ev.mcnemar(rows, "HSEmotion RGB", NEW),
         "pred_angry_share": {k: round(float(np.mean([r[NEW] == "Angry" for r in rows if r["group"] == k])), 3) for k in ev.GROUPS},
         "recall": {f"{k}|{gg}": [sum(1 for r in rows if r["group"] == gg and r["gt"] == k and r[NEW] == k),
                                  sum(1 for r in rows if r["group"] == gg and r["gt"] == k)] for k in ("Neutral", "Happy") for gg in ev.GROUPS}}
    OUT.mkdir()
    with open(OUT / "predictions.csv", "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    json.dump(R, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps(R, indent=1))


if __name__ == "__main__":
    main()
