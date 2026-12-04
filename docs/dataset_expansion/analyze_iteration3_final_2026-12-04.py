"""Supporting numbers for the final iteration-3 model (inclusive expression model with adapted HSEmotion head), 2026-12-04.

Reads model_eval_head_adaptation/predictions.csv (no retraining). Adds what the manuscript reports beside the main
results: CIs of the CLAHE effect inside the model, false-Angry differences with CIs, and the matched operating point
(HSEmotion restricted to as many Angry predictions as the model, as in review_analyses_2026-12-04.py).
Writes model_eval_iteration3_final/results.json (refuses if it exists).
Usage: .venv/bin/python -B docs/dataset_expansion/analyze_iteration3_final_2026-12-04.py collected_2026-12-03_2350
"""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ha", HERE / "evaluate_head_adaptation_2026-12-04.py")
ha = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ha)
ev = ha.ev
OUT = ev.COL / "model_eval_iteration3_final"
M, RAW, HSE, HSE7 = ha.ADAPT, ha.ADAPT_RAW, ha.HSE, ha.HSE7


def fa(s, c, g=None):
    x = [r for r in s if r["gt"] != "Angry" and (g is None or r["group"] == g)]
    return float(np.mean([r[c] == "Angry" for r in x]))


def acc(s, c, g=None):
    return float(np.mean([r[c] == r["gt"] for r in s if g is None or r["group"] == g]))


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    rows = list(csv.DictReader(open(ev.COL / "model_eval_head_adaptation/predictions.csv")))
    gap = lambda s, c: ev.gaps(s, c)["rendah_minus_sedang"]
    res = {"clahe_effect_inside_model": {
        "gap": {"value": round(gap(rows, M) - gap(rows, RAW), 3), "ci": ev.boot_ci(rows, lambda s: gap(s, M) - gap(s, RAW))},
        "acc_dark": {"value": round(acc(rows, M, "Dark") - acc(rows, RAW, "Dark"), 3),
                     "ci": ev.boot_ci(rows, lambda s: acc(s, M, "Dark") - acc(s, RAW, "Dark"))},
        "overall": {"value": round(acc(rows, M) - acc(rows, RAW), 3), "ci": ev.boot_ci(rows, lambda s: acc(s, M) - acc(s, RAW))},
        "mcnemar": ev.mcnemar(rows, RAW, M),
        "false_angry": [sum(r[c] == "Angry" != r["gt"] for r in rows) for c in (RAW, M)]}}
    for base in (HSE, HSE7):
        res[f"false_angry_vs_{base}"] = {
            "overall": {"value": round(fa(rows, base) - fa(rows, M), 3), "ci": ev.boot_ci(rows, lambda s, b=base: fa(s, b) - fa(s, M))},
            "dark": {"value": round(fa(rows, base, "Dark") - fa(rows, M, "Dark"), 3),
                     "ci": ev.boot_ci(rows, lambda s, b=base: fa(s, b, "Dark") - fa(s, M, "Dark"))}}
    res["false_angry_by_group"] = {c: {g: round(fa(rows, c, g), 3) for g in ev.GROUPS} for c in (HSE, HSE7, RAW, M)}

    from hsemotion_onnx.facial_emotions import HSEmotionRecognizer
    rec = HSEmotionRecognizer(model_name="enet_b0_8_best_vgaf")
    names = [ev.HSE_MAP.get(rec.idx_to_class[i], rec.idx_to_class[i]) for i in range(len(rec.idx_to_class))]
    for r in rows:
        p = rec.predict_emotions(cv2.cvtColor(cv2.imread(str(ev.SET / "crops" / f"{r['case']}.jpg")), cv2.COLOR_BGR2RGB), logits=False)[1]
        order = [names[i] for i in np.argsort(-p) if names[i] != "Contempt"]
        r["_p"], r["_second"] = float(p[names.index("Angry")]), order[1] if order[0] == "Angry" else order[0]
    k = sum(r[M] == "Angry" for r in rows)
    keep = {id(r) for r in sorted([r for r in rows if r[HSE7] == "Angry"], key=lambda r: -r["_p"])[:k]}
    for r in rows:
        r["HSE7 matched"] = r[HSE7] if r[HSE7] != "Angry" or id(r) in keep else r["_second"]
    res["matched_operating_point"] = {"angry_predictions": k, **{c: {**ha.angry(rows, c), "overall": round(acc(rows, c), 3),
                                      "acc_dark": round(acc(rows, c, "Dark"), 3), "gap": round(gap(rows, c), 3)}
                                      for c in ("HSE7 matched", M)},
                                      "mcnemar": ev.mcnemar(rows, "HSE7 matched", M),
                                      "false_angry_diff_ci": ev.boot_ci(rows, lambda s: fa(s, "HSE7 matched") - fa(s, M))}
    OUT.mkdir()
    json.dump(res, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
