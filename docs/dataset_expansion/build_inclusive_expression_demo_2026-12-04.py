"""Demo-only checkpoint of the inclusive expression model (iteration 3), fit once on all 358 crops (2026-12-04).

Same pipeline as evaluate_iteration3_2026-12-04.py: dynamic CLAHE on the BGR crop, BGR -> RGB, HSEmotion's own
preprocessing, the 1280-d tensor onnx::Gemm_952 of enet_b0_8_best_vgaf, L2 normalisation, balanced multinomial LR.
No data is held out: this checkpoint is for the live demo only. Accuracy claims come from the cross-validated
results in model_eval_iteration3/, never from this file.
Writes tools/realtime_demo/artifacts/inclusive_expression_demo_model.{joblib,json} (gitignored; refuses to overwrite).
Usage: .venv/bin/python -B docs/dataset_expansion/build_inclusive_expression_demo_2026-12-04.py collected_2026-12-03_2350
"""

import csv
import hashlib
import importlib.util
import json
import os
import sys
from collections import Counter
from pathlib import Path

import cv2
import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("it3", HERE / "evaluate_iteration3_2026-12-04.py")
it3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(it3)
ev = it3.ev
OUT = HERE.parents[1] / "tools/realtime_demo/artifacts"
MODEL, META = OUT / "inclusive_expression_demo_model.joblib", OUT / "inclusive_expression_demo_model.json"


def main():
    if MODEL.exists() or META.exists():
        sys.exit(f"refusing: {MODEL.name} exists")
    sess = it3.feature_session()
    rows = list(csv.DictReader(open(ev.COL / "model_eval_clahe_arcface/predictions.csv")))
    X = []
    for r in rows:
        cl, _, _ = ev.apply_strategy_b_clahe(cv2.imread(str(ev.SET / "crops" / f"{r['case']}.jpg")))
        f = sess.run([it3.FEAT], {"input": it3.preprocess(cv2.cvtColor(cl, cv2.COLOR_BGR2RGB))})[0].flatten()
        X.append(f / np.linalg.norm(f))
    y = np.array([r["gt"] for r in rows])
    clf = LogisticRegression(max_iter=2000, class_weight="balanced", random_state=ev.SEED).fit(np.stack(X), y)
    onnx_path = os.path.expanduser("~/.hsemotion/enet_b0_8_best_vgaf.onnx")
    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump(clf, MODEL)
    json.dump({
        "purpose": "DEMO ONLY. Inclusive expression model (iteration 3) fit once on all labelled crops for the live demo. "
                   "Cross-validated results are in model_eval_iteration3/ and are the only source of accuracy claims.",
        "pipeline": ["dynamic CLAHE (fer_dataset.shared.clahe.apply_strategy_b_clahe) on the BGR crop", "BGR to RGB",
                     "HSEmotion preprocessing, 224 px, ImageNet mean and std", f"tensor {it3.FEAT}, 1280-d", "L2 normalisation",
                     "LogisticRegression(max_iter=2000, class_weight='balanced')"],
        "hsemotion_onnx_sha256": hashlib.sha256(open(onnx_path, "rb").read()).hexdigest(),
        "class_order": [str(c) for c in clf.classes_],
        "n_training_samples": len(y),
        "class_counts": dict(Counter(y.tolist())),
        "random_state": ev.SEED,
        "source": f"{ev.COL.name}/model_eval_clahe_arcface/predictions.csv (majority labels)",
    }, open(META, "x"), indent=1)
    print(MODEL, clf.classes_, len(y))


if __name__ == "__main__":
    main()
