"""Sensitivity check: HSEmotion (original and CLAHE) with RGB input instead of the thesis pipeline's BGR input.

Same 316 crops, labels, groups and bootstrap windows as evaluate_models_670_2026-12-03.py (read from its
predictions.csv); only the colour order given to HSEmotion changes. CLAHE is applied on the BGR crop as before,
then converted to RGB. Writes model_eval_rgb/ next to model_eval/ (refuses if it exists).
Usage: .venv/bin/python -B docs/dataset_expansion/sensitivity_rgb_670_2026-12-03.py
"""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import cv2

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ev", HERE / "evaluate_models_670_2026-12-03.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
OUT = ev.COL / "model_eval_rgb"


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    from hsemotion_onnx.facial_emotions import HSEmotionRecognizer
    hse = HSEmotionRecognizer(model_name="enet_b0_8_best_vgaf")
    rows = list(csv.DictReader(open(ev.COL / "model_eval/predictions.csv")))
    for r in rows:
        img = cv2.imread(str(ev.SET / "crops" / f"{r['case']}.jpg"))
        cl, _, _ = ev.apply_strategy_b_clahe(img)
        r["HSEmotion RGB"] = ev.HSE_MAP.get(*[hse.predict_emotions(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), logits=True)[0]] * 2)
        r["CLAHE + HSEmotion RGB"] = ev.HSE_MAP.get(*[hse.predict_emotions(cv2.cvtColor(cl, cv2.COLOR_BGR2RGB), logits=True)[0]] * 2)
    R = {}
    for cond in ("HSEmotion", "CLAHE + HSEmotion", "HSEmotion RGB", "CLAHE + HSEmotion RGB"):
        m, g = ev.metrics(rows, cond), ev.gaps(rows, cond)
        R[cond] = {"acc": {k: round(v["acc"], 3) for k, v in m.items() if isinstance(v, dict)}, "overall": round(m["overall_acc"], 3),
                   "gap": round(g["rendah_minus_sedang"], 3),
                   "ci": ev.boot_ci(rows, lambda s, c=cond: ev.gaps(s, c)["rendah_minus_sedang"])}
    R["delta_clahe_rgb"] = {"value": round(ev.gaps(rows, "CLAHE + HSEmotion RGB")["rendah_minus_sedang"] - ev.gaps(rows, "HSEmotion RGB")["rendah_minus_sedang"], 3),
                            "ci": ev.boot_ci(rows, lambda s: ev.gaps(s, "CLAHE + HSEmotion RGB")["rendah_minus_sedang"] - ev.gaps(s, "HSEmotion RGB")["rendah_minus_sedang"])}
    R["mcnemar_bgr_vs_rgb"] = ev.mcnemar(rows, "HSEmotion", "HSEmotion RGB")
    R["mcnemar_rgb_vs_clahe_rgb"] = ev.mcnemar(rows, "HSEmotion RGB", "CLAHE + HSEmotion RGB")
    R["changed_bgr_to_rgb"] = sum(r["HSEmotion"] != r["HSEmotion RGB"] for r in rows)
    R["neutral_as_angry_rgb"] = {g: f"{sum(1 for r in rows if r['group'] == g and r['gt'] == 'Neutral' and r['HSEmotion RGB'] == 'Angry')} of "
                                    f"{sum(1 for r in rows if r['group'] == g and r['gt'] == 'Neutral')}" for g in ev.GROUPS}
    OUT.mkdir()
    with open(OUT / "predictions_rgb.csv", "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    json.dump(R, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps(R, indent=1))


if __name__ == "__main__":
    main()
