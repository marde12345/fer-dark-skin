"""Candidate crop preparation for the three-group expansion (Dark, Dark Medium, Light Medium), 2026-11-26.

New, isolated script. It imports the existing functions unchanged and edits no shared code:
  - brightness: fer_dataset.shared.clahe.compute_l_weighted on the 20%-padded crop
  - CLAHE:      fer_dataset.shared.clahe.apply_strategy_b_clahe (only with --clahe; never for annotation)
  - QC:         tools/papuan_v2/analyze_frontality_qc_v2.py frontality_for, visibility_for and its
                thresholds (blur > 75, min dim >= 60, frontality >= 0.4, brow/eye/mouth not clipped)
Detection is insightface buffalo_l, det_size (640, 640), as in run_extraction_v2.py.

Outputs, all under --output-dir, which must be a NEW directory inside data/ (gitignored, restricted):
  faces/<crop_id>.jpg    original crops, only for QC-pass faces scored < 190 (annotation input)
  clahe/<crop_id>.jpg    only with --clahe, for the comparison workflow; not for the annotator
  manifest.csv           one row per detection (all detections, with QC status)
  run_config.json        arguments, thresholds, counts
The script refuses to run if --output-dir exists, and opens every file in exclusive-create mode.

person_id is always blank. Exact duplicates are flagged by SHA-256 of the crop bytes. Near-duplicates
(dHash within 4 bits of an earlier kept crop of the same video) are recorded as proposed matches only.
Legacy overlap (pesta_babi only, flags only): a legacy crop frame_KKKKKK is at KKKKKK*12/25 s (v1
2 fps run, source_video_manifest.json). legacy_overlap_flag is "possible_overlap_time_and_image" when
|dt| <= 0.25 s and dHash distance <= 6, "possible_overlap_time_only" when only |dt| <= 0.25 s, else
"none". No labels are read or reused: the 227 EXP-012 round-2 labels stay a separate legacy set.

Usage:
  .venv/bin/python docs/dataset_expansion/prepare_candidates_3groups.py \
      --video data/raw/videos/pesta_babi.mp4 --output-dir data/expansion_2026-11-26/pesta_babi [--sample-fps 0.5] [--max-frames N] [--clahe]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import cv2
import insightface
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools/papuan_v2"))

from analyze_frontality_qc_v2 import (  # noqa: E402
    BLUR_THRESHOLD, MIN_DIM_THRESHOLD, frontality_for, visibility_for)
from fer_dataset.shared.clahe import apply_strategy_b_clahe, compute_l_weighted  # noqa: E402

RESTRICTED_ROOT = REPO / "data"
LEGACY_FACES = REPO / "data/intermediate/faces"
LEGACY_SECONDS_PER_INDEX = 12 / 25.0  # v1: frame_interval 12 at 25 fps
PADDING, FRONTAL_MIN = 0.2, 0.4
NEAR_DUP_BITS, LEGACY_DT, LEGACY_BITS = 4, 0.25, 6

FIELDS = ["crop_id", "source_video", "frame_index", "timestamp_s", "face_index", "person_id",
          "bbox_x1", "bbox_y1", "bbox_x2", "bbox_y2", "det_score", "crop_w", "crop_h",
          "blur_var", "pass_size_blur", "frontality", "visibility", "pass_frontal_visibility", "pass_qc",
          "brightness_score", "brightness_group", "in_analysis", "original_path", "clahe_path",
          "sha256", "exact_duplicate_of", "proposed_near_duplicate_of", "near_duplicate_bits",
          "legacy_overlap_flag", "legacy_crop_id", "legacy_dt_s", "legacy_dhash_bits"]


def group(s):
    return "Dark" if s < 100 else "Dark Medium" if s < 150 else "Light Medium" if s < 190 else "Light"


def dhash(img):
    g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (9, 8))
    return (g[:, 1:] > g[:, :-1]).flatten()


def check_output_dir(out):
    out = out.resolve()
    if RESTRICTED_ROOT.resolve() not in out.parents:
        sys.exit(f"refusing: output dir must be inside {RESTRICTED_ROOT} (restricted, gitignored)")
    if out.exists():
        sys.exit(f"refusing: {out} already exists; choose a new directory")
    return out


def load_legacy():
    """Legacy crop images (read-only) with timestamp and dHash; no labels."""
    legacy = []
    for p in sorted(LEGACY_FACES.glob("frame_*_face*.jpg")):
        img = cv2.imread(str(p))
        if img is None:
            continue
        k = int(p.stem.split("_")[1])
        legacy.append({"id": p.stem, "t": k * LEGACY_SECONDS_PER_INDEX, "h": dhash(img)})
    return legacy


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--sample-fps", type=float, default=0.5)
    ap.add_argument("--max-frames", type=int, default=None, help="smoke test: stop after N sampled frames")
    ap.add_argument("--clahe", action="store_true", help="also write Strategy B CLAHE copies (comparison only)")
    a = ap.parse_args()

    video = (REPO / a.video).resolve() if not Path(a.video).is_absolute() else Path(a.video)
    out = check_output_dir(REPO / a.output_dir if not Path(a.output_dir).is_absolute() else Path(a.output_dir))
    source = video.stem
    legacy = load_legacy() if source == "pesta_babi" else []

    app = insightface.app.FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"],
                                       allowed_modules=["detection", "landmark_3d_68"])
    app.prepare(ctx_id=0, det_size=(640, 640))
    cap = cv2.VideoCapture(str(video))
    fps, n = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    step = fps / a.sample_fps
    wanted = sorted({int(round(k * step)) for k in range(int(n / step))})
    if a.max_frames is not None:
        wanted = wanted[:a.max_frames]
    wanted_set, last_wanted = set(wanted), wanted[-1] if wanted else -1

    out.mkdir(parents=True)  # fails if created concurrently
    (out / "faces").mkdir()
    if a.clahe:
        (out / "clahe").mkdir()
    mf = open(out / "manifest.csv", "x", newline="")
    w = csv.DictWriter(mf, fieldnames=FIELDS)
    w.writeheader()

    seen_sha, kept_hashes, kept_ids = {}, [], []
    c = {"frames_processed": 0, "detections": 0, "pass_qc": 0, "fail_size_blur": 0, "fail_frontal_visibility": 0,
         "by_group_all": {}, "by_group_pass_qc": {}, "crops_written": 0, "exact_duplicates": 0,
         "proposed_near_duplicates": 0, "legacy_possible_overlap_time_and_image": 0, "legacy_possible_overlap_time_only": 0}
    t_min = t_max = None
    for i in range(n):
        if i > last_wanted or not cap.grab():
            break
        if i not in wanted_set:
            continue
        ok, frame = cap.retrieve()
        if not ok:
            continue
        c["frames_processed"] += 1
        t = i / fps
        t_min = t if t_min is None else t_min
        t_max = t
        H, W = frame.shape[:2]
        for j, f in enumerate(app.get(frame), 1):
            c["detections"] += 1
            x1, y1, x2, y2 = (float(v) for v in f.bbox)
            pw, ph = (x2 - x1) * PADDING, (y2 - y1) * PADDING
            px1, py1 = int(max(0, x1 - pw)), int(max(0, y1 - ph))
            px2, py2 = int(min(W, x2 + pw)), int(min(H, y2 + ph))
            crop = frame[py1:py2, px1:px2]
            if crop.size == 0:
                continue
            ch, cw = crop.shape[:2]
            blur = float(cv2.Laplacian(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
            size_blur = blur > BLUR_THRESHOLD and min(ch, cw) >= MIN_DIM_THRESHOLD
            fr = frontality_for(f.landmark_3d_68)
            front = fr[0] if isinstance(fr, tuple) else float("nan")
            vis = visibility_for(f.landmark_3d_68, px1, py1, cw, ch)
            fv = bool(front >= FRONTAL_MIN and vis == "OK")
            score = compute_l_weighted(crop)
            g = group(score)
            c["by_group_all"][g] = c["by_group_all"].get(g, 0) + 1
            if not size_blur:
                c["fail_size_blur"] += 1
            elif not fv:
                c["fail_frontal_visibility"] += 1
            passed = size_blur and fv
            crop_id = f"{source}_f{i:07d}_face{j:02d}"
            row = {"crop_id": crop_id, "source_video": source, "frame_index": i, "timestamp_s": round(t, 3),
                   "face_index": j, "person_id": "", "bbox_x1": round(x1, 1), "bbox_y1": round(y1, 1),
                   "bbox_x2": round(x2, 1), "bbox_y2": round(y2, 1), "det_score": round(float(f.det_score), 4),
                   "crop_w": cw, "crop_h": ch, "blur_var": round(blur, 2), "pass_size_blur": size_blur,
                   "frontality": round(front, 4), "visibility": vis, "pass_frontal_visibility": fv,
                   "pass_qc": passed, "brightness_score": round(score, 2), "brightness_group": g,
                   "in_analysis": bool(passed and g != "Light")}
            if passed:
                c["pass_qc"] += 1
                c["by_group_pass_qc"][g] = c["by_group_pass_qc"].get(g, 0) + 1
            if row["in_analysis"]:
                ok_enc, buf = cv2.imencode(".jpg", crop)
                data = buf.tobytes()
                sha = hashlib.sha256(data).hexdigest()
                row["sha256"] = sha
                if sha in seen_sha:
                    row["exact_duplicate_of"] = seen_sha[sha]
                    c["exact_duplicates"] += 1
                else:
                    seen_sha[sha] = crop_id
                    p = out / "faces" / f"{crop_id}.jpg"
                    with open(p, "xb") as fh:
                        fh.write(data)
                    row["original_path"] = str(p.relative_to(REPO))
                    c["crops_written"] += 1
                    if a.clahe:
                        cl, _, _ = apply_strategy_b_clahe(crop)
                        cp = out / "clahe" / f"{crop_id}.jpg"
                        with open(cp, "xb") as fh:
                            fh.write(cv2.imencode(".jpg", cl)[1].tobytes())
                        row["clahe_path"] = str(cp.relative_to(REPO))
                    h = dhash(crop)
                    if kept_hashes:
                        d = (np.array(kept_hashes) != h).sum(axis=1)
                        k = int(d.argmin())
                        if d[k] <= NEAR_DUP_BITS:
                            row["proposed_near_duplicate_of"] = kept_ids[k]
                            row["near_duplicate_bits"] = int(d[k])
                            c["proposed_near_duplicates"] += 1
                    kept_hashes.append(h)
                    kept_ids.append(crop_id)
                    near = [(abs(L["t"] - t), int((L["h"] != h).sum()), L) for L in legacy if abs(L["t"] - t) <= LEGACY_DT]
                    if near:
                        dt, bits, L = min(near, key=lambda x: (x[1], x[0]))
                        row.update(legacy_crop_id=L["id"], legacy_dt_s=round(dt, 3), legacy_dhash_bits=bits)
                        flag = "time_and_image" if bits <= LEGACY_BITS else "time_only"
                        row["legacy_overlap_flag"] = f"possible_overlap_{flag}"
                        c[f"legacy_possible_overlap_{flag}"] += 1
                    else:
                        row["legacy_overlap_flag"] = "none"
            w.writerow(row)
    cap.release()
    mf.close()
    cfg = {"video": str(video.relative_to(REPO)), "source_fps": fps, "source_frames": n, "sample_fps": a.sample_fps,
           "max_frames": a.max_frames, "clahe": a.clahe, "time_span_s": [t_min, t_max],
           "thresholds": {"blur_gt": BLUR_THRESHOLD, "min_dim_ge": MIN_DIM_THRESHOLD, "frontality_ge": FRONTAL_MIN,
                          "groups": "Dark <100, Dark Medium 100-<150, Light Medium 150-<190, Light >=190 (excluded)",
                          "near_dup_bits_le": NEAR_DUP_BITS, "legacy_dt_le_s": LEGACY_DT, "legacy_dhash_bits_le": LEGACY_BITS},
           "person_id": "blank; distinct persons not validated", "counts": c}
    with open(out / "run_config.json", "x") as fh:
        json.dump(cfg, fh, indent=2)
    print(json.dumps(cfg, indent=1))


if __name__ == "__main__":
    main()
