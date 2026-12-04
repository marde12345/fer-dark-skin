"""Robustness of the baseline choice: other pretrained FER models on the same crops, labels and groups (2026-12-04).

Models: FER+ (ONNX Model Zoo emotion-ferplus-8, a VGG-style CNN on 64 x 64 greyscale, trained on FER+; a much simpler
model than HSEmotion) and two other HSEmotion releases (enet_b0_8_best_afew, enet_b0_8_va_mtl), all used as released.
HSEmotion models get RGB input; FER+ gets the greyscale crop as raw 0-255 values, as the model zoo documents.
Iteration 2: the 358 majority-label crops, 60 s window bootstrap (evaluate_models_670_2026-12-03.py).
Iteration 1: the 135 five-class crops, 16-block bootstrap (tools/analyze_fairness_135.py), Gelap vs Gelap-Sedang.
Reports every model, not only the ones that look best. Writes model_eval_alt_baselines/ in the collected folder.
Usage: .venv/bin/python -B docs/dataset_expansion/evaluate_alt_baselines_2026-12-04.py collected_2026-12-03_2350
"""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
import pandas as pd
from sklearn.metrics import f1_score

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
spec = importlib.util.spec_from_file_location("ev", HERE / "evaluate_models_670_2026-12-03.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
sys.path.insert(0, str(REPO / "tools"))
import analyze_fairness_135 as exp010  # noqa: E402

OUT = ev.COL / "model_eval_alt_baselines"
FERPLUS = Path.home() / ".fer_models/emotion-ferplus-8.onnx"
FERPLUS_SHA = "a2a2ba6a335a3b29c21acb6272f962bd3d47f84952aaffa03b60986e04efa61c"
FERPLUS_CLASSES = ["Neutral", "Happy", "Surprise", "Sad", "Angry", "Disgust", "Fear", "Contempt"]
HSE_MODELS = ["enet_b0_8_best_vgaf", "enet_b0_8_best_afew", "enet_b0_8_va_mtl"]


def predictors():
    import hashlib
    from hsemotion_onnx.facial_emotions import HSEmotionRecognizer
    if hashlib.sha256(FERPLUS.read_bytes()).hexdigest() != FERPLUS_SHA:
        sys.exit("stop: FER+ model file hash differs")
    sess = ort.InferenceSession(str(FERPLUS), providers=["CPUExecutionProvider"])

    def ferplus(img):
        g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (64, 64)).astype(np.float32)[None, None]
        return FERPLUS_CLASSES[int(np.argmax(sess.run(None, {sess.get_inputs()[0].name: g})[0]))]
    out = {"FER+": ferplus}
    for name in HSE_MODELS:
        m = HSEmotionRecognizer(model_name=name)
        out[f"HSEmotion {name}"] = lambda img, m=m: ev.HSE_MAP.get(*[m.predict_emotions(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), logits=True)[0]] * 2)
    return out


def iteration2(preds):
    rows = list(csv.DictReader(open(ev.COL / "model_eval_rgb/predictions_rgb.csv")))
    for r in rows:
        img = cv2.imread(str(ev.SET / "crops" / f"{r['case']}.jpg"))
        for name, f in preds.items():
            r[name] = f(img)
    res = {}
    for name in preds:
        m, g = ev.metrics(rows, name), ev.gaps(rows, name)
        res[name] = {"acc": {k: round(v["acc"], 3) for k, v in m.items() if isinstance(v, dict)},
                     "macro_f1": {k: round(v["macro_f1"], 3) for k, v in m.items() if isinstance(v, dict)},
                     "overall": round(m["overall_acc"], 3), "gap": round(g["rendah_minus_sedang"], 3),
                     "gap_ci": ev.boot_ci(rows, lambda s, c=name: ev.gaps(s, c)["rendah_minus_sedang"]),
                     "worst": round(g["worst_group_acc"], 3),
                     "pred_angry_share": {k: round(float(np.mean([r[name] == "Angry" for r in rows if r["group"] == k])), 3) for k in ev.GROUPS}}
    return rows, res


def iteration1(preds):
    df = pd.read_csv(REPO / "reports/rgb_rerun_135/predictions_rgb_135.csv")
    faces = REPO / "data/1408-1010-intermediate/faces"
    for name, f in preds.items():
        df[name] = [f(cv2.imread(str(faces / fn))) for fn in df["face_filename"]]
    sub = df[df["skin_tone_all"].isin(exp010.GROUPS)].copy()

    def acc(d, c, g):
        x = d[d.skin_tone_all == g]
        return float((x[c] == x.gt_label).mean())
    res = {}
    for name in preds:
        gap = lambda d, c=name: acc(d, c, "Dark") - acc(d, c, "Medium-Dark")
        res[name] = {"acc_dark": round(acc(sub, name, "Dark"), 3), "acc_medium_dark": round(acc(sub, name, "Medium-Dark"), 3),
                     "overall": round(float((sub[name] == sub.gt_label).mean()), 3),
                     "macro_f1": round(float(f1_score(sub.gt_label, sub[name], average="macro", zero_division=0)), 3),
                     "gap": round(gap(sub), 3), "gap_ci": [round(x, 3) for x in exp010.bootstrap_ci(sub, gap)]}
    return df, res


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    preds = predictors()
    rows2, r2 = iteration2(preds)
    df1, r1 = iteration1(preds)
    OUT.mkdir()
    with open(OUT / "predictions_iteration2.csv", "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows2[0]))
        w.writeheader()
        w.writerows(rows2)
    df1.to_csv(OUT / "predictions_iteration1.csv", index=False)
    json.dump({"iteration2": r2, "iteration1": r1}, open(OUT / "results.json", "x"), indent=1)
    print(json.dumps({"iteration2": r2, "iteration1": r1}, indent=1))


if __name__ == "__main__":
    main()
