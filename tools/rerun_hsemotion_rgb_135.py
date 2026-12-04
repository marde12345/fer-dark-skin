"""Iteration 1 re-run: HSEmotion and CLAHE + HSEmotion on the 135-crop set with RGB input (2026-12-03).

The thesis pipeline passed OpenCV BGR arrays to HSEmotion, whose preprocessing normalises channel 0 with the
ImageNet red mean (0.485), so it expects RGB. This re-runs both HSEmotion conditions with RGB input on the same
135 crops, labels, brightness groups and temporal-block bootstrap as EXP-010 and EXP-011, and reports them next to
the original BGR numbers. ArcFace + LR is unaffected (no HSEmotion input) and is not re-run.

Writes only reports/rgb_rerun_135/ (refuses if it exists).
Usage: .venv/bin/python -B tools/rerun_hsemotion_rgb_135.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from scipy.stats import binomtest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import analyze_fairness_135 as exp010  # noqa: E402
from fer_dataset.shared.clahe import apply_strategy_b_clahe  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
PRED = REPO / "reports/arcface_evaluation/evaluation_predictions.csv"
FACES = REPO / "data/1408-1010-intermediate/faces"
CLAHE_SAVED = REPO / "data/1408-1010-intermediate/clahe_predictions.csv"
OUT = REPO / "reports/rgb_rerun_135"
MAP = {"Anger": "Angry", "Happiness": "Happy", "Sadness": "Sad"}
COL = "skin_tone_all"


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    from hsemotion_onnx.facial_emotions import HSEmotionRecognizer
    hse = HSEmotionRecognizer(model_name="enet_b0_8_best_vgaf")
    df = exp010.load_predictions(PRED, FACES)
    saved = pd.read_csv(CLAHE_SAVED).set_index("filename")
    rows = {"bgr_recomputed": [], "rgb": [], "clahe_bgr_recomputed": [], "clahe_rgb": []}
    for fn in df["face_filename"]:
        img = cv2.imread(str(FACES / fn))
        cl, _, _ = apply_strategy_b_clahe(img)
        for key, im in (("bgr_recomputed", img), ("rgb", cv2.cvtColor(img, cv2.COLOR_BGR2RGB)),
                        ("clahe_bgr_recomputed", cl), ("clahe_rgb", cv2.cvtColor(cl, cv2.COLOR_BGR2RGB))):
            p = hse.predict_emotions(im, logits=True)[0]
            rows[key].append(MAP.get(p, p))
    for k, v in rows.items():
        df[k] = v
    checks = {"bgr_recomputed_equals_thesis": int((df["bgr_recomputed"] == df["hsemotion_predicted_normalized"]).sum()),
              "clahe_bgr_recomputed_equals_exp006": int((df["clahe_bgr_recomputed"] ==
                                                         df["face_filename"].map(saved["clahe_label"]).replace(MAP)).sum()),
              "n": len(df)}
    sub = df[df[COL].isin(exp010.GROUPS)].copy()

    def acc(d, c, g):
        x = d[d[COL] == g]
        return float((x[c] == x["gt_label"]).mean())

    def gap(d, c):
        return acc(d, c, "Dark") - acc(d, c, "Medium-Dark")
    res = {"checks": checks, "conditions": {}}
    for c in ("hsemotion_predicted_normalized", "rgb", "clahe_bgr_recomputed", "clahe_rgb"):
        res["conditions"][c] = {"acc_dark": round(acc(sub, c, "Dark"), 3), "acc_medium_dark": round(acc(sub, c, "Medium-Dark"), 3),
                                "overall": round(float((sub[c] == sub["gt_label"]).mean()), 3), "gap": round(gap(sub, c), 3),
                                "gap_ci95": [round(x, 3) for x in exp010.bootstrap_ci(sub, lambda d, c=c: gap(d, c))]}
    dl = lambda d: gap(d, "clahe_rgb") - gap(d, "rgb")
    res["delta_gap_clahe_rgb"] = {"value": round(dl(sub), 3), "ci95": [round(x, 3) for x in exp010.bootstrap_ci(sub, dl)]}
    a, b = sub["rgb"] == sub["gt_label"], sub["clahe_rgb"] == sub["gt_label"]
    n1, n2 = int((a & ~b).sum()), int((b & ~a).sum())
    res["mcnemar_rgb_vs_clahe_rgb"] = {"rgb_only": n1, "clahe_rgb_only": n2, "p": round(binomtest(n1, n1 + n2, 0.5).pvalue, 4) if n1 + n2 else 1.0}
    res["neutral_as_angry_rgb"] = {g: f"{int(((sub[COL] == g) & (sub.gt_label == 'Neutral') & (sub.rgb == 'Angry')).sum())} of "
                                      f"{int(((sub[COL] == g) & (sub.gt_label == 'Neutral')).sum())}" for g in exp010.GROUPS}
    res["changed_bgr_to_rgb"] = int((sub["rgb"] != sub["hsemotion_predicted_normalized"]).sum())
    OUT.mkdir()
    df.to_csv(OUT / "predictions_rgb_135.csv", index=False)
    json.dump(res, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
