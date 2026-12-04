"""Demo-only checkpoint of the final inclusive expression model (iteration 3: adapted HSEmotion head), 2026-12-04.

Same pipeline as evaluate_head_adaptation_2026-12-04.py: dynamic CLAHE, RGB, raw 1280-d HSEmotion features, and a 7-class
linear head that starts at HSEmotion's own weights, fit once on all 358 crops with lambda = 0.1 (the value chosen in every
outer fold). Accuracy claims come only from the cross-validated results, never from this checkpoint.
Writes tools/realtime_demo/artifacts/inclusive_expression_head_demo.{npz,json} (gitignored; refuses to overwrite).
Usage: .venv/bin/python -B docs/dataset_expansion/build_inclusive_expression_head_demo_2026-12-04.py collected_2026-12-03_2350
"""

import csv
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ha", HERE / "evaluate_head_adaptation_2026-12-04.py")
ha = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ha)
ev, it3 = ha.ev, ha.it3
OUT = HERE.parents[1] / "tools/realtime_demo/artifacts"
MODEL, META = OUT / "inclusive_expression_head_demo.npz", OUT / "inclusive_expression_head_demo.json"
LAMBDA = 0.1


def main():
    if MODEL.exists() or META.exists():
        sys.exit(f"refusing: {MODEL.name} exists")
    sess = it3.feature_session()
    _, _, theta0 = ha.prior_head()
    rows = list(csv.DictReader(open(ev.COL / "model_eval_head_adaptation/predictions.csv")))
    X = np.stack([sess.run([it3.FEAT], {"input": it3.preprocess(cv2.cvtColor(
        ev.apply_strategy_b_clahe(cv2.imread(str(ev.SET / "crops" / f"{r['case']}.jpg")))[0], cv2.COLOR_BGR2RGB))})[0].flatten()
        for r in rows]).astype(np.float64)
    y = np.array([r["gt"] for r in rows])
    theta = ha.fit_head(X, y, theta0, LAMBDA)
    np.savez(MODEL, theta=theta, classes=np.array(ha.CLASSES))
    json.dump({"purpose": "DEMO ONLY. Final inclusive expression model (iteration 3) fit once on all labelled crops. "
                          "Cross-validated results in model_eval_head_adaptation/ are the only source of accuracy claims.",
               "pipeline": ["dynamic CLAHE on the BGR crop", "BGR to RGB", "HSEmotion preprocessing, 224 px",
                            f"tensor {it3.FEAT}, raw 1280-d (no normalisation)",
                            "7-class linear head initialised at HSEmotion's classifier (Contempt dropped), "
                            f"mean cross-entropy + lambda/2 * ||theta - theta0||^2, lambda = {LAMBDA}"],
               "class_order": ha.CLASSES, "n_training_samples": len(y), "class_counts": dict(Counter(y.tolist())),
               "training_accuracy_not_a_result": round(float(np.mean(np.array(ha.predict(X, theta)) == y)), 3)},
              open(META, "x"), indent=1)
    print(MODEL, theta.shape)


if __name__ == "__main__":
    main()
