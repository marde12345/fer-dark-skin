"""Analyses requested by the manuscript review of 2026-12-04 (docs/REVIEW_NASKAH_SENIOR_2026-12-04.md).

A1  Angry precision, recall and F1 per model, and a matched operating point: HSEmotion restricted to the same number of
    Angry predictions as the inclusive expression model (the crops with the highest HSEmotion Angry probability keep
    Angry, the other crops HSEmotion called Angry get their second-best class).
A7  High-agreement subset: crops whose majority label was given by at least three annotators.
A5  Minimum detectable accuracy gap between Dark and Dark Medium (two proportions, alpha 0.05, power 0.8, crops
    treated as independent, so the real detectable gap is larger).
Reads saved predictions; only HSEmotion probabilities are recomputed (RGB, checked against the saved labels).
Writes model_eval_review/results.json in the collected folder (refuses if it exists).
Usage: .venv/bin/python -B docs/dataset_expansion/review_analyses_2026-12-04.py collected_2026-12-03_2350
"""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from sklearn.metrics import f1_score

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ev", HERE / "evaluate_models_670_2026-12-03.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
OUT = ev.COL / "model_eval_review"
HSE, INC = "HSEmotion RGB", "CLAHE + HSE-fitur + LR"
MODELS = [HSE, "CLAHE + ArcFace + LR", "HSE-fitur + LR", INC]


def angry_metrics(rows, c):
    pred = sum(r[c] == "Angry" for r in rows)
    tp = sum(r[c] == "Angry" and r["gt"] == "Angry" for r in rows)
    pos = sum(r["gt"] == "Angry" for r in rows)
    neg = [r for r in rows if r["gt"] != "Angry"]
    f1 = f1_score([r["gt"] for r in rows], [r[c] for r in rows], labels=["Angry"], average=None, zero_division=0)[0]
    return {"predicted_angry": pred, "true_positive": tp, "precision": round(tp / pred, 3) if pred else None,
            "recall": round(tp / pos, 3), "f1": round(float(f1), 3), "false_angry": sum(r[c] == "Angry" for r in neg),
            "non_angry": len(neg)}


def false_angry(s, c):
    x = [r for r in s if r["gt"] != "Angry"]
    return float(np.mean([r[c] == "Angry" for r in x]))


def summary(rows, c):
    acc = lambda g: float(np.mean([r[c] == r["gt"] for r in rows if r["group"] == g]))
    return {"n": len(rows), "overall": round(float(np.mean([r[c] == r["gt"] for r in rows])), 3),
            "acc_dark": round(acc("Dark"), 3), "acc_dark_medium": round(acc("Dark Medium"), 3),
            "gap": round(acc("Dark") - acc("Dark Medium"), 3), "false_angry": round(false_angry(rows, c), 3)}


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    from hsemotion_onnx.facial_emotions import HSEmotionRecognizer
    rec = HSEmotionRecognizer(model_name="enet_b0_8_best_vgaf")
    rows = list(csv.DictReader(open(ev.COL / "model_eval_iteration3/predictions.csv")))
    names = [ev.HSE_MAP.get(rec.idx_to_class[i], rec.idx_to_class[i]) for i in range(len(rec.idx_to_class))]
    match = 0
    for r in rows:
        img = cv2.cvtColor(cv2.imread(str(ev.SET / "crops" / f"{r['case']}.jpg")), cv2.COLOR_BGR2RGB)
        p = rec.predict_emotions(img, logits=False)[1]
        order = np.argsort(-p)
        r["_angry_p"], r["_first"], r["_second"] = float(p[names.index("Angry")]), names[order[0]], names[order[1]]
        match += r["_first"] == r[HSE]
    res = {"checks": {"recomputed_hsemotion_matches_saved": f"{match} of {len(rows)}"},
           "A1_angry": {c: angry_metrics(rows, c) for c in MODELS}}

    k = sum(r[INC] == "Angry" for r in rows)
    called = sorted([r for r in rows if r[HSE] == "Angry"], key=lambda r: -r["_angry_p"])
    keep = {id(r) for r in called[:k]}
    for r in rows:
        r["HSEmotion matched"] = r[HSE] if r[HSE] != "Angry" or id(r) in keep else r["_second"]
    res["A1_matched"] = {
        "angry_predictions": k,
        "HSEmotion matched": {**angry_metrics(rows, "HSEmotion matched"), **summary(rows, "HSEmotion matched")},
        INC: {**angry_metrics(rows, INC), **summary(rows, INC)},
        "false_angry_diff_hse_matched_minus_inclusive": {
            "value": round(false_angry(rows, "HSEmotion matched") - false_angry(rows, INC), 3),
            "ci": ev.boot_ci(rows, lambda s: false_angry(s, "HSEmotion matched") - false_angry(s, INC))},
        "angry_tp_hse_matched_vs_inclusive": [sum(r["HSEmotion matched"] == "Angry" == r["gt"] for r in rows),
                                              sum(r[INC] == "Angry" == r["gt"] for r in rows)],
    }

    votes = {c["case_id"]: json.loads(c["expression_votes"]) for c in csv.DictReader(open(ev.COL / "case_summary_finished.csv"))}
    high = [r for r in rows if votes[r["case"]].get(r["gt"], 0) >= 3]
    res["A7_high_agreement"] = {"rule": "majority label given by at least three annotators",
                                **{c: summary(high, c) for c in (HSE, INC)},
                                "gap_ci": {c: ev.boot_ci(high, lambda s, c=c: ev.gaps(s, c)["rendah_minus_sedang"]) for c in (HSE, INC)},
                                "false_angry_diff_ci": ev.boot_ci(high, lambda s: false_angry(s, HSE) - false_angry(s, INC))}

    n1, n2 = (sum(r["group"] == g for r in rows) for g in ("Dark", "Dark Medium"))
    p = float(np.mean([r[HSE] == r["gt"] for r in rows if r["group"] in ("Dark", "Dark Medium")]))
    res["A5_min_detectable_gap"] = {"n_dark": n1, "n_dark_medium": n2, "p": round(p, 3),
                                    "mde_independent": round((1.96 + 0.84) * float(np.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))), 3)}
    OUT.mkdir()
    json.dump(res, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
