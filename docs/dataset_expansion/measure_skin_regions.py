"""Skin-only brightness for the final candidate crops (cheeks and forehead), 2026-11-30.

The existing brightness score averages the whole padded crop, so background and hair leak in.
This measures L* and ITA on three small skin patches placed from 68-point landmarks re-detected
on each crop. It reads crops only and writes one CSV to a new folder under data/.

Patches (side = 0.15 x eye distance): left cheek midway between landmarks 1 and 31, right cheek
midway between 15 and 35, forehead 0.35 x eye distance above the brow midpoint (19, 24).
L* = OpenCV L x 100/255, b* = b - 128, ITA = atan((L* - 50) / b*) in degrees, only when b* > 0.

Usage: .venv/bin/python -B docs/dataset_expansion/measure_skin_regions.py
"""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import cv2
import insightface
import numpy as np

REPO = Path(__file__).resolve().parents[2]
EXT = REPO / "data/expansion_3groups_2026-11-26"
EXCL = Path(__file__).with_name("exclusions_3groups_2026-11-26") / "exclusion_manifest.csv"
OUT = REPO / "data/expansion_skin_measure_2026-11-30"
SOURCES = ("pesta_babi", "kuali-merah-putih")


def patch(lab, cx, cy, half):
    h, w = lab.shape[:2]
    x1, y1, x2, y2 = int(cx - half), int(cy - half), int(cx + half) + 1, int(cy + half) + 1
    if x1 < 0 or y1 < 0 or x2 > w or y2 > h or half < 1:
        return None
    return lab[y1:y2, x1:x2].reshape(-1, 3)


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} already exists")
    excluded = {r["crop_id"] for r in csv.DictReader(open(EXCL)) if r["status"] == "exclude"}
    rows = [r for s in SOURCES for r in csv.DictReader(open(EXT / s / "manifest.csv"))
            if r["in_analysis"] == "True" and r["crop_id"] not in excluded]
    app = insightface.app.FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"],
                                       allowed_modules=["detection", "landmark_3d_68"])
    app.prepare(ctx_id=0, det_size=(320, 320))
    OUT.mkdir()
    with open(OUT / "skin_measures.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["crop_id", "source_video", "brightness_group", "brightness_score",
                    "status", "skin_L", "skin_b", "skin_ita", "n_patches"])
        for r in rows:
            img = cv2.imread(str(REPO / r["original_path"]))
            faces = app.get(img) if img is not None else []
            base = [r["crop_id"], r["source_video"], r["brightness_group"], r["brightness_score"]]
            if not faces:
                w.writerow(base + ["no_face_on_crop", "", "", "", 0])
                continue
            lm = max(faces, key=lambda x: x.det_score).landmark_3d_68[:, :2]
            eye = float(np.linalg.norm(lm[45] - lm[36]))
            half = 0.075 * eye
            brow = (lm[19] + lm[24]) / 2
            centres = [(lm[1] + lm[31]) / 2, (lm[15] + lm[35]) / 2, brow - [0, 0.35 * eye]]
            lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
            px = [p for c in centres if (p := patch(lab, c[0], c[1], half)) is not None]
            if not px:
                w.writerow(base + ["patches_outside_crop", "", "", "", 0])
                continue
            v = np.concatenate(px)
            L, b = float(np.median(v[:, 0])) * 100 / 255, float(np.median(v[:, 2])) - 128
            ita = round(math.degrees(math.atan((L - 50) / b)), 2) if b > 0 else ""
            w.writerow(base + ["ok", round(L, 2), round(b, 2), ita, len(px)])
    print(f"wrote {OUT / 'skin_measures.csv'} ({len(rows)} crops)")


if __name__ == "__main__":
    main()
