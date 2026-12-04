"""Extra metrics for the manuscript tables (2026-12-03): per-group macro-F1, worst group, Gelap minus Gelap-Terang
gap with bootstrap CI, within-class recall, prediction changes and McNemar tests, for iteration 2 (RGB primary)
and the iteration-1 RGB re-run. Reads the saved prediction files only; writes extra_metrics.json next to them.
Usage: .venv/bin/python -B docs/dataset_expansion/extra_metrics_2026-12-03.py collected_2026-12-03_2350
"""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ev", HERE / "evaluate_models_670_2026-12-03.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
REPO = HERE.parents[1]


def mf1(rows, c, g):
    rs = [r for r in rows if r["group"] == g]
    return round(float(f1_score([r["gt"] for r in rs], [r[c] for r in rs], average="macro", zero_division=0)), 3)


def main():
    out = ev.COL / "model_eval_rgb" / "extra_metrics.json"
    if out.exists():
        sys.exit("refusing: exists")
    rows = list(csv.DictReader(open(ev.COL / "model_eval_rgb/predictions_rgb.csv")))
    conds = ["HSEmotion RGB", "CLAHE + HSEmotion RGB", "ArcFace + LR", "HSEmotion"]
    R = {"iteration2": {}}
    for c in conds:
        acc = {g: float(np.mean([r[c] == r["gt"] for r in rows if r["group"] == g])) for g in ev.GROUPS}
        R["iteration2"][c] = {
            "macro_f1": {g: mf1(rows, c, g) for g in ev.GROUPS},
            "macro_f1_all": round(float(f1_score([r["gt"] for r in rows], [r[c] for r in rows], average="macro", zero_division=0)), 3),
            "worst_group": round(min(acc.values()), 3),
            "gap_rendah_tinggi": round(acc["Dark"] - acc["Light Medium"], 3),
            "gap_rendah_tinggi_ci": ev.boot_ci(rows, lambda s, c=c: ev.gaps(s, c)["rendah_minus_tinggi"]),
            "overall_acc_ci": ev.boot_ci(rows, lambda s, c=c: float(np.mean([r[c] == r["gt"] for r in s]))),
            "recall": {f"{k}|{g}": [sum(1 for r in rows if r["group"] == g and r["gt"] == k and r[c] == k),
                                    sum(1 for r in rows if r["group"] == g and r["gt"] == k)]
                       for k in ("Neutral", "Happy") for g in ev.GROUPS},
            "pred_angry_share": {g: round(float(np.mean([r[c] == "Angry" for r in rows if r["group"] == g])), 3) for g in ev.GROUPS},
        }
    R["iteration2"]["changed_by_clahe_rgb"] = sum(r["HSEmotion RGB"] != r["CLAHE + HSEmotion RGB"] for r in rows)
    R["iteration2"]["mcnemar_rgb_vs_arcface"] = ev.mcnemar(rows, "HSEmotion RGB", "ArcFace + LR")
    R["iteration2"]["gt_by_group_class"] = {g: dict(pd.Series([r["gt"] for r in rows if r["group"] == g]).value_counts()) for g in ev.GROUPS}
    d1 = pd.read_csv(REPO / "reports/rgb_rerun_135/predictions_rgb_135.csv")
    G = {"Dark": "Dark", "Medium-Dark": "Dark Medium"}
    it1 = {}
    for c in ("hsemotion_predicted_normalized", "rgb", "clahe_rgb"):
        acc = {g: float((d1[d1.skin_tone_all == g][c] == d1[d1.skin_tone_all == g].gt_label).mean()) for g in G}
        it1[c] = {"macro_f1": {g: round(float(f1_score(d1[d1.skin_tone_all == g].gt_label, d1[d1.skin_tone_all == g][c],
                                                       labels=sorted(d1[d1.skin_tone_all == g].gt_label.unique()), average="macro", zero_division=0)), 3) for g in G},
                  "worst_group": round(min(acc.values()), 3),
                  "recall": {f"{k}|{g}": [int(((d1.skin_tone_all == g) & (d1.gt_label == k) & (d1[c] == k)).sum()),
                                          int(((d1.skin_tone_all == g) & (d1.gt_label == k)).sum())] for k in ("Neutral", "Happy") for g in G},
                  "pred_angry_share": {g: round(float((d1[d1.skin_tone_all == g][c] == "Angry").mean()), 3) for g in G}}
    it1["changed_by_clahe_rgb"] = int((d1.rgb != d1.clahe_rgb).sum())
    R["iteration1_rgb"] = it1
    json.dump(R, open(out, "x"), indent=1, default=int)
    print(json.dumps(R, indent=1, default=int))


if __name__ == "__main__":
    main()
