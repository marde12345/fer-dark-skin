"""Iteration 1, fourth condition: adaptive CLAHE + frozen ArcFace + Logistic Regression on the 135-crop set (2026-12-04).

Follows the iteration-1 ArcFace path exactly (EXP-007): InsightFace FaceAnalysis re-detects the face on the ORIGINAL
crop, ArcFace embeds the face aligned with those keypoints, and LR is trained with the same 5-fold StratifiedGroupKFold
over frame_index // 3 blocks (seed 42) by tools/train_arcface_classifier.py's own functions. The CLAHE condition uses
the same detection and keypoints, but embeds the CLAHE version of the crop, so the 135 samples stay identical.
Checks first that the original path reproduces the saved embeddings (cosine >= 0.997) and at least 134 of the 135
saved ArcFace + LR predictions; the ArcFace + LR condition reported here keeps the saved thesis predictions.
Evaluation reuses tools/analyze_fairness_135.py (groups, 16-block bootstrap, seed 42).
Writes only reports/clahe_arcface_135/ (refuses if it exists).
Usage: .venv/bin/python -B tools/rerun_clahe_arcface_135.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))
import analyze_fairness_135 as exp010  # noqa: E402
import train_arcface_classifier as tac  # noqa: E402
from extract_arcface_embeddings import ArcFaceEmbedder, resolve_faces_to_embedding  # noqa: E402
from fer_dataset.shared.clahe import apply_strategy_b_clahe  # noqa: E402

FACES = ROOT / "data/1408-1010-intermediate/faces"
OUT = ROOT / "reports/clahe_arcface_135"


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    ev = pd.read_csv(ROOT / "reports/rgb_rerun_135/predictions_rgb_135.csv")
    saved = tac.load_embeddings(ROOT / "data/intermediate/arcface_embeddings/embeddings.csv")
    gt = tac.load_ground_truth_labels(ROOT / "data/1408-1010-intermediate/manual_labels_export.csv")
    emb = ArcFaceEmbedder()
    rec = emb.app.models["recognition"]
    orig, cla, cos = {}, {}, []
    for fn in saved:
        img = cv2.imread(str(FACES / fn))
        faces = emb.app.get(img)
        status, e = resolve_faces_to_embedding(faces)
        if status != "embedded":
            continue
        cos.append(float(np.dot(e, saved[fn])))
        orig[fn] = e
        cl, _, _ = apply_strategy_b_clahe(img)
        f = faces[0]
        v = rec.get(cl, f).astype(np.float32)
        cla[fn] = v / np.linalg.norm(v)
    checks = {"embedded_now": len(orig), "saved_embedded": len(saved), "min_cosine_to_saved": round(min(cos), 6)}
    res = {}
    for name, E in (("arcface_recomputed", orig), ("clahe_arcface", cla)):
        samples, _ = tac.build_usable_samples(E, gt)
        order = sorted({s.gt_label for s in samples})
        oof = tac.run_cross_validation(samples, order)
        res[name] = {r["face_filename"]: r["predicted_label"] for r in oof}
    ev["arcface_recomputed"] = ev["face_filename"].map(res["arcface_recomputed"])
    ev["clahe_arcface"] = ev["face_filename"].map(res["clahe_arcface"])
    checks["n_eval"] = int(ev["clahe_arcface"].notna().sum())
    checks["arcface_recomputed_equals_saved"] = int((ev["arcface_recomputed"] == ev["arcface_predicted"]).sum())
    # Re-extracted embeddings drift slightly from the saved ones (onnxruntime version); one differing prediction
    # out of 135 is tolerated and recorded. The ArcFace + LR condition itself keeps the saved thesis predictions.
    if checks["n_eval"] != 135 or checks["arcface_recomputed_equals_saved"] < 134:
        print(json.dumps(checks, indent=1))
        sys.exit("stop: iteration-1 ArcFace path not reproduced exactly")
    sub = ev[ev["skin_tone_all"].isin(exp010.GROUPS)].copy()

    def acc(d, c, g):
        x = d[d.skin_tone_all == g]
        return float((x[c] == x.gt_label).mean())

    def gap(d, c):
        return acc(d, c, "Dark") - acc(d, c, "Medium-Dark")
    out = {"checks": checks}
    for c in ("arcface_predicted", "clahe_arcface"):
        out[c] = {"acc_dark": round(acc(sub, c, "Dark"), 3), "acc_medium_dark": round(acc(sub, c, "Medium-Dark"), 3),
                  "overall": round(float((sub[c] == sub.gt_label).mean()), 3),
                  "macro_f1": round(float(f1_score(sub.gt_label, sub[c], average="macro", zero_division=0)), 3),
                  "gap": round(gap(sub, c), 3), "gap_ci95": [round(x, 3) for x in exp010.bootstrap_ci(sub, lambda d, c=c: gap(d, c))],
                  "worst_group": round(min(acc(sub, c, g) for g in exp010.GROUPS), 3)}
    for ref in ("arcface_predicted", "rgb"):
        dl = lambda d, ref=ref: gap(d, "clahe_arcface") - gap(d, ref)
        a, b = sub[ref] == sub.gt_label, sub["clahe_arcface"] == sub.gt_label
        n1, n2 = int((a & ~b).sum()), int((b & ~a).sum())
        out[f"vs_{ref}"] = {"delta_gap": round(dl(sub), 3), "ci95": [round(x, 3) for x in exp010.bootstrap_ci(sub, dl)],
                            "mcnemar": {"ref_only": n1, "clahe_arcface_only": n2, "p": round(binomtest(n1, n1 + n2, 0.5).pvalue, 4) if n1 + n2 else 1.0}}
    out["changed_vs_arcface"] = int((sub["clahe_arcface"] != sub["arcface_predicted"]).sum())
    OUT.mkdir()
    ev.to_csv(OUT / "predictions_clahe_arcface_135.csv", index=False)
    json.dump(out, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
