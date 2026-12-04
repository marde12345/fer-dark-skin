"""Totals-only pilot scan of kuali-merah-putih.mp4 (audit step B).

Writes ONLY aggregate counts to pilot_summary_kuali.json. No frame, crop, embedding, landmark,
age value or per-face row is written anywhere; everything per face lives in memory and is discarded.

Order per face (see AUDIT_kuali-merah-putih_2026-11-26.md, section 3a):
  1. age screen first: eligible only if genderage age >= 25, shorter face side >= 60 px,
     det_score >= 0.5. Everything else counts as "child or age uncertain" and is dropped at once.
  2. eligible adults only: v2 QC (blur > 75, crop min dim >= 60, frontal or near-frontal, no clipped
     brow/eye/mouth landmarks), existing brightness score (landmark_analyzer._compute_skin_tone, 20%
     padding crop), ArcFace embedding kept in memory for distinct-person clustering.

Sampling: 0.5 frame per second by time; frames with mean grey < 30 skipped; a frame whose 8x8 dHash
is within 4 bits of the previous kept frame is skipped.

Usage: uv run python docs/dataset_expansion/pilot_scan_kuali.py
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import insightface
import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage

REPO = Path(__file__).resolve().parents[2]
VIDEO = REPO / "data/raw/videos/kuali-merah-putih.mp4"
OUT = Path(__file__).with_name("pilot_summary_kuali.json")

SAMPLE_FPS, DARK_MEAN, DHASH_BITS = 0.5, 30, 4
AGE_MIN, AGE_MIN_FACE_PX, AGE_MIN_DET = 25, 60, 0.5
BLUR_THRESHOLD, MIN_DIM, PADDING, VIS_MARGIN = 75.0, 60, 0.2, 3
BROW_EYE_MOUTH = list(range(17, 27)) + list(range(36, 48)) + list(range(48, 68))
CLUSTER_DISTANCES = (0.5, 0.6, 0.7)  # cosine distance cut, 0.6 is the reported one


def dhash(gray):
    s = cv2.resize(gray, (9, 8))
    return (s[:, 1:] > s[:, :-1]).flatten()


def skin_score(img):
    # identical to fer_dataset.pipeline.landmark_analyzer._compute_skin_tone
    l = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[:, :, 0].astype(np.float32)
    h, w = l.shape
    cy, cx = h // 2, w // 2
    half = max(int(min(h, w) * 0.4 / 2), 1)
    return 0.2 * float(l.mean()) + 0.3 * float(np.median(l)) + 0.5 * float(l[cy - half:cy + half, cx - half:cx + half].mean())


def group(s):
    return "Gelap" if s < 100 else "Gelap-Sedang" if s < 150 else "Gelap-Terang_or_lighter"


def main():
    app = insightface.app.FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"])
    app.prepare(ctx_id=0, det_size=(640, 640))
    cap = cv2.VideoCapture(str(VIDEO))
    fps, n = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    step = fps / SAMPLE_FPS
    wanted = {int(round(k * step)) for k in range(int(n / step))}
    c = {"frames_considered": len(wanted), "frames_dark_skipped": 0, "frames_near_duplicate_skipped": 0, "frames_scanned": 0,
         "faces_detected": 0, "faces_excluded_child_or_age_uncertain": 0, "adult_faces_eligible": 0,
         "adult_fail_size_blur": 0, "adult_fail_frontal_visibility": 0, "adult_pass_all_qc": 0}
    scores, embs, last = [], [], None
    for i in range(n):
        if not cap.grab():
            break
        if i not in wanted:
            continue
        ok, frame = cap.retrieve()
        if not ok:
            continue
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if gray.mean() < DARK_MEAN:
            c["frames_dark_skipped"] += 1
            continue
        h = dhash(gray)
        if last is not None and int((h != last).sum()) <= DHASH_BITS:
            c["frames_near_duplicate_skipped"] += 1
            continue
        last = h
        c["frames_scanned"] += 1
        H, W = frame.shape[:2]
        for f in app.get(frame):
            c["faces_detected"] += 1
            x1, y1, x2, y2 = f.bbox
            if not (f.age is not None and f.age >= AGE_MIN and min(x2 - x1, y2 - y1) >= AGE_MIN_FACE_PX and f.det_score >= AGE_MIN_DET):
                c["faces_excluded_child_or_age_uncertain"] += 1
                continue
            c["adult_faces_eligible"] += 1
            pw, ph = (x2 - x1) * PADDING, (y2 - y1) * PADDING
            px1, py1 = int(max(0, x1 - pw)), int(max(0, y1 - ph))
            px2, py2 = int(min(W, x2 + pw)), int(min(H, y2 + ph))
            crop = frame[py1:py2, px1:px2]
            blur = cv2.Laplacian(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
            if not (blur > BLUR_THRESHOLD and min(crop.shape[:2]) >= MIN_DIM):
                c["adult_fail_size_blur"] += 1
                continue
            lm = f.landmark_3d_68
            den = lm[45, 0] - lm[36, 0]
            front = 1 - min(1, abs((lm[30, 0] - (lm[36, 0] + lm[45, 0]) / 2) / den) / 0.6) if abs(den) > 1e-6 else -1
            loc = lm[BROW_EYE_MOUTH, :2] - [px1, py1]
            visible = bool(((loc >= VIS_MARGIN) & (loc <= np.array([px2 - px1, py2 - py1]) - VIS_MARGIN)).all())
            if not (front >= 0.4 and visible):
                c["adult_fail_frontal_visibility"] += 1
                continue
            c["adult_pass_all_qc"] += 1
            scores.append(skin_score(crop))
            embs.append(f.normed_embedding)
    cap.release()

    scores = np.array(scores)
    groups = [group(s) for s in scores]
    hist_edges = list(range(0, 260, 10))
    out = {"video": str(VIDEO.relative_to(REPO)), "fps": fps, "frames": n, "sample_fps": SAMPLE_FPS,
           "rules": {"age_min": AGE_MIN, "age_min_face_px": AGE_MIN_FACE_PX, "age_min_det_score": AGE_MIN_DET,
                     "blur_gt": BLUR_THRESHOLD, "min_dim_ge": MIN_DIM, "frontality_ge": 0.4, "padding": PADDING},
           "counts": c,
           "adult_qc_pass_rate_of_eligible": round(c["adult_pass_all_qc"] / c["adult_faces_eligible"], 4) if c["adult_faces_eligible"] else None,
           "brightness_score_histogram": {"bin_edges": hist_edges, "counts": np.histogram(scores, bins=hist_edges)[0].tolist()},
           "brightness_score_quantiles": {q: round(float(np.quantile(scores, q / 100)), 1) for q in (5, 25, 50, 75, 95)} if len(scores) else {},
           "faces_by_existing_threshold": {g: groups.count(g) for g in ("Gelap", "Gelap-Sedang", "Gelap-Terang_or_lighter")},
           "distinct_person_estimate": {}}
    if len(embs) >= 2:
        z = linkage(np.array(embs), method="average", metric="cosine")
        for d in CLUSTER_DISTANCES:
            lab = fcluster(z, t=d, criterion="distance")
            per = {}
            for g in ("Gelap", "Gelap-Sedang", "Gelap-Terang_or_lighter"):
                # a cluster counts toward a group if its median score falls in that group
                per[g] = sum(1 for k in set(lab) if group(float(np.median(scores[lab == k]))) == g)
            sizes = np.bincount(lab)[1:]
            out["distinct_person_estimate"][f"cosine_distance_{d}"] = {"clusters": int(len(set(lab))), "by_group_median_score": per,
                                                                       "largest_cluster_faces": int(sizes.max()), "singleton_clusters": int((sizes == 1).sum())}
    OUT.write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
