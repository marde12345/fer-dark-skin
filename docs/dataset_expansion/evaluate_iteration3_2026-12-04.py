"""Iteration 3 (exploratory): expression features instead of identity features in the inclusive model (2026-12-04).

Hypothesis from iteration 2: ArcFace embeddings are trained for identity and largely ignore expression, which may be
why ArcFace + LR and the inclusive model fail. Here the 1280-d pooled features just before HSEmotion's classifier
(enet_b0_8_best_vgaf, tensor onnx::Gemm_952, RGB input, HSEmotion's own preprocessing) replace ArcFace:
  HSE-fitur + LR             features of the original crop
  CLAHE + HSE-fitur + LR     features after dynamic CLAHE (inclusive model, version 2)
Everything else is identical to iteration 2: the same 358 majority-label crops, L2-normalised features, balanced
multinomial LR, 5-fold StratifiedGroupKFold over identity clusters merged with 60 s windows (seed 20261203),
60 s window bootstrap and McNemar tests. Writes model_eval_iteration3/ (refuses if it exists).
Usage: .venv/bin/python -B docs/dataset_expansion/evaluate_iteration3_2026-12-04.py collected_2026-12-03_2350
"""

import csv
import importlib.util
import json
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import onnx
import onnxruntime as ort
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ev", HERE / "evaluate_models_670_2026-12-03.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
OUT = ev.COL / "model_eval_iteration3"
FEAT = "onnx::Gemm_952"


def feature_session():
    m = onnx.load(os.path.expanduser("~/.hsemotion/enet_b0_8_best_vgaf.onnx"))
    m.graph.output.append(onnx.helper.make_tensor_value_info(FEAT, onnx.TensorProto.FLOAT, None))
    return ort.InferenceSession(m.SerializeToString(), providers=["CPUExecutionProvider"])


def preprocess(img_rgb):
    """HSEmotion's own preprocessing (hsemotion_onnx.facial_emotions.HSEmotionRecognizer.preprocess), 224 px."""
    x = cv2.resize(img_rgb, (224, 224)) / 255
    for c, (mu, sd) in enumerate(((0.485, 0.229), (0.456, 0.224), (0.406, 0.225))):
        x[..., c] = (x[..., c] - mu) / sd
    return x.transpose(2, 0, 1).astype("float32")[np.newaxis, ...]


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    sess = feature_session()
    rows = list(csv.DictReader(open(ev.COL / "model_eval_clahe_arcface/predictions.csv")))
    meta = {r["case_id"]: r for r in csv.DictReader(open(ev.SET / "mapping.csv"))}
    excluded = {r["case_id"] for r in csv.DictReader(open(ev.SET / "identity_review/exclusions.csv"))}
    meta = {c: m for c, m in meta.items() if c not in excluded}
    _, cvgroup = ev.window_and_groups(meta)
    feats = {"HSE-fitur + LR": [], "CLAHE + HSE-fitur + LR": []}
    check = 0
    for r in rows:
        img = cv2.imread(str(ev.SET / "crops" / f"{r['case']}.jpg"))
        cl, _, _ = ev.apply_strategy_b_clahe(img)
        for name, im in (("HSE-fitur + LR", img), ("CLAHE + HSE-fitur + LR", cl)):
            logits, f = sess.run(["output", FEAT], {"input": preprocess(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))})
            f = f.flatten()
            feats[name].append(f / np.linalg.norm(f))
            if name == "HSE-fitur + LR":
                labels = ["Anger", "Contempt", "Disgust", "Fear", "Happiness", "Neutral", "Sadness", "Surprise"]
                p = labels[int(np.argmax(logits))]
                check += ev.HSE_MAP.get(p, p) == r["HSEmotion RGB"]
    y = np.array([r["gt"] for r in rows])
    groups = np.array([cvgroup[r["case"]] for r in rows])
    for name, F in feats.items():
        X = np.stack(F)
        oof = np.empty(len(rows), dtype=object)
        for tr, te in StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=ev.SEED).split(X, y, groups):
            clf = LogisticRegression(max_iter=2000, class_weight="balanced", random_state=ev.SEED).fit(X[tr], y[tr])
            oof[te] = clf.predict(X[te])
        for r, p in zip(rows, oof):
            r[name] = p

    def false_angry(s, c, g=None):
        x = [r for r in s if r["gt"] != "Angry" and (g is None or r["group"] == g)]
        return float(np.mean([r[c] == "Angry" for r in x]))
    res = {"checks": {"feature_model_logits_match_hsemotion_rgb_predictions": f"{check} of {len(rows)}"}}
    for c in ["HSEmotion RGB", "ArcFace + LR", "CLAHE + ArcFace + LR", "HSE-fitur + LR", "CLAHE + HSE-fitur + LR"]:
        m, g = ev.metrics(rows, c), ev.gaps(rows, c)
        res[c] = {"acc": {k: round(v["acc"], 3) for k, v in m.items() if isinstance(v, dict)},
                  "macro_f1": {k: round(v["macro_f1"], 3) for k, v in m.items() if isinstance(v, dict)},
                  "overall": round(m["overall_acc"], 3),
                  "overall_ci": ev.boot_ci(rows, lambda s, c=c: float(np.mean([r[c] == r["gt"] for r in s]))),
                  "gap": round(g["rendah_minus_sedang"], 3), "gap_ci": ev.boot_ci(rows, lambda s, c=c: ev.gaps(s, c)["rendah_minus_sedang"]),
                  "gap_tinggi": round(g["rendah_minus_tinggi"], 3), "worst": round(g["worst_group_acc"], 3),
                  "false_angry": round(false_angry(rows, c), 3),
                  "false_angry_by_group": {k: round(false_angry(rows, c, k), 3) for k in ev.GROUPS},
                  "angry_recall": f"{sum(1 for r in rows if r['gt'] == 'Angry' and r[c] == 'Angry')} of {sum(1 for r in rows if r['gt'] == 'Angry')}"}
    for c in ["HSE-fitur + LR", "CLAHE + HSE-fitur + LR"]:
        res[c]["mcnemar_vs_hse"] = ev.mcnemar(rows, "HSEmotion RGB", c)
        res[c]["delta_gap_vs_hse"] = {"value": round(ev.gaps(rows, c)["rendah_minus_sedang"] - ev.gaps(rows, "HSEmotion RGB")["rendah_minus_sedang"], 3),
                                      "ci": ev.boot_ci(rows, lambda s, c=c: ev.gaps(s, c)["rendah_minus_sedang"] - ev.gaps(s, "HSEmotion RGB")["rendah_minus_sedang"])}
    res["CLAHE + HSE-fitur + LR"]["mcnemar_vs_hse_feat"] = ev.mcnemar(rows, "HSE-fitur + LR", "CLAHE + HSE-fitur + LR")
    OUT.mkdir()
    with open(OUT / "predictions.csv", "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    json.dump(res, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
