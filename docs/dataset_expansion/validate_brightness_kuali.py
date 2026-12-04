"""Brightness-measure validation for kuali-merah-putih.mp4 (audit section 9). Three steps:

  prepare  in memory: detect, age screen first (section 3a), QC, compute measure (a) whole-crop score and
           measure (b) skin-region CIE L* and ITA, track faces inside 11:00-11:59, compute within-track
           reliability, draw a stratified rating sample. Writes ONLY:
             validation/sample_index.csv   sample_id, frame_index, face_index
             validation/prepare_summary.json  aggregate counts, reliability, distributions
  review   for Reviewer A or B on a calibrated display: shows each sampled face from memory in random
           order, blind to all scores, with the Monk Skin Tone swatches. Writes ONLY
           validation/ratings_<A|B>.csv  sample_id, reviewer, mst_rating (1-10 or blank for skip)
  analyze  recomputes the measures for the sampled faces in memory and writes
           validation/analysis_summary.json (agreement and correlations, aggregates only)

No frame, crop, preview, embedding, landmark, age value or per-face measure is ever written to disk.
Faces excluded by the age screen are counted only: never scored, sampled, shown or rated.

Usage: uv run python docs/dataset_expansion/validate_brightness_kuali.py prepare|review --reviewer A|analyze
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from pathlib import Path

import cv2
import insightface
import numpy as np
from scipy.stats import spearmanr

REPO = Path(__file__).resolve().parents[2]
VIDEO = REPO / "data/raw/videos/kuali-merah-putih.mp4"
OUT = Path(__file__).with_name("validation")
SEED = 42

PILOT_FPS, DENSE_FPS, DENSE_RANGE_S = 0.5, 5.0, (660, 720)
DARK_MEAN = 30
AGE_MIN, AGE_MIN_FACE_PX, AGE_MIN_DET = 25, 60, 0.5
BLUR_THRESHOLD, MIN_DIM, PADDING, VIS_MARGIN = 75.0, 60, 0.2, 3
BROW_EYE_MOUTH = list(range(17, 27)) + list(range(36, 48)) + list(range(48, 68))
SAMPLE_SIZE, N_STRATA = 60, 6
# Monk Skin Tone scale reference swatches (Monk 2019), shown to reviewers as a printed-scale substitute
MST_HEX = ["f6ede4", "f3e7db", "f7ead0", "eadaba", "d7bd96", "a07e56", "825c43", "604134", "3a312a", "292420"]


def eligible(f):
    x1, y1, x2, y2 = f.bbox
    return f.age is not None and f.age >= AGE_MIN and min(x2 - x1, y2 - y1) >= AGE_MIN_FACE_PX and f.det_score >= AGE_MIN_DET


def padded(frame, f):
    H, W = frame.shape[:2]
    x1, y1, x2, y2 = f.bbox
    pw, ph = (x2 - x1) * PADDING, (y2 - y1) * PADDING
    return int(max(0, x1 - pw)), int(max(0, y1 - ph)), int(min(W, x2 + pw)), int(min(H, y2 + ph))


def passes_qc(frame, f):
    px1, py1, px2, py2 = padded(frame, f)
    crop = frame[py1:py2, px1:px2]
    if not (cv2.Laplacian(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var() > BLUR_THRESHOLD and min(crop.shape[:2]) >= MIN_DIM):
        return False
    lm = f.landmark_3d_68
    den = lm[45, 0] - lm[36, 0]
    if abs(den) < 1e-6 or 1 - min(1, abs((lm[30, 0] - (lm[36, 0] + lm[45, 0]) / 2) / den) / 0.6) < 0.4:
        return False
    loc = lm[BROW_EYE_MOUTH, :2] - [px1, py1]
    return bool(((loc >= VIS_MARGIN) & (loc <= np.array([px2 - px1, py2 - py1]) - VIS_MARGIN)).all())


def measure_a(frame, f):
    # identical to fer_dataset.pipeline.landmark_analyzer._compute_skin_tone (8-bit L, whole padded crop)
    px1, py1, px2, py2 = padded(frame, f)
    l = cv2.cvtColor(frame[py1:py2, px1:px2], cv2.COLOR_BGR2LAB)[:, :, 0].astype(np.float32)
    h, w = l.shape
    cy, cx, half = h // 2, w // 2, max(int(min(h, w) * 0.4 / 2), 1)
    return 0.2 * float(l.mean()) + 0.3 * float(np.median(l)) + 0.5 * float(l[cy - half:cy + half, cx - half:cx + half].mean())


def skin_mask(shape, lm):
    pts = lm[:, :2].astype(np.float32)
    iod = float(np.linalg.norm(pts[45] - pts[36]))
    brows_up = pts[17:27] - [0, 0.45 * iod]  # forehead band above the brows
    mask = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(mask, [cv2.convexHull(np.vstack([pts[0:17], brows_up]).astype(np.int32))], 255)
    k = max(3, int(0.12 * iod))
    for idx in (range(17, 22), range(22, 27), range(36, 42), range(42, 48), range(48, 60)):
        hull = cv2.convexHull(pts[list(idx)].astype(np.int32))
        tmp = np.zeros_like(mask)
        cv2.fillPoly(tmp, [hull], 255)
        mask[cv2.dilate(tmp, np.ones((k, k), np.uint8)) > 0] = 0
    mask[int(pts[57, 1]):, :] = 0  # below the lower lip: chin and beard area excluded
    return cv2.erode(mask, np.ones((3, 3), np.uint8))


def measure_b(frame, f, grey_world=False):
    img = frame.astype(np.float32) / 255.0
    if grey_world:
        img = np.clip(img * (img.mean() / (img.reshape(-1, 3).mean(0) + 1e-6)), 0, 1)
    mask = skin_mask(frame.shape, f.landmark_3d_68)
    if mask.sum() == 0:
        return None
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2Lab)[mask > 0]  # float input: L* 0-100, a*, b*
    clipped = float((frame[mask > 0] >= 250).any(1).mean())
    L, b = lab[:, 0], lab[:, 2]
    keep = (L > np.percentile(L, 10)) & (L < np.percentile(L, 95)) & (np.hypot(lab[:, 1], b) >= 3)
    if keep.sum() < 50:
        return None
    Lm, bm = float(np.median(L[keep])), float(np.median(b[keep]))
    shadow = float((L < 0.6 * np.median(L)).mean())
    face_to_frame = Lm / max(1e-6, float(cv2.cvtColor(img, cv2.COLOR_BGR2Lab)[:, :, 0].mean()))
    # ITA = arctan((L* - 50) / b*) in degrees (published definition). b* <= 0 is not a plausible skin chroma
    # (colour cast or mask error), so ITA is left undefined and the face is flagged instead of banded.
    ita = math.degrees(math.atan((Lm - 50) / bm)) if bm > 0 else None
    return {"L": Lm, "ITA": ita, "chroma_invalid": ita is None, "clipped": clipped, "shadow": shadow,
            "face_to_frame": face_to_frame, "exposure_ok": clipped < 0.05 and shadow < 0.25}


def frame_plan(n, fps):
    pilot = {int(round(k * fps / PILOT_FPS)) for k in range(int(n / (fps / PILOT_FPS)))}
    a, b = (int(round(t * fps)) for t in DENSE_RANGE_S)
    dense = {int(round(a + k * fps / DENSE_FPS)) for k in range(int((b - a) / (fps / DENSE_FPS)))}
    return pilot, dense


def iterate(app, frames):
    cap = cv2.VideoCapture(str(VIDEO))
    for i in range(int(cap.get(cv2.CAP_PROP_FRAME_COUNT))):
        if not cap.grab():
            break
        if i in frames:
            ok, fr = cap.retrieve()
            if ok:
                yield i, fr, app.get(fr)
    cap.release()


def iou(p, q):
    x1, y1, x2, y2 = max(p[0], q[0]), max(p[1], q[1]), min(p[2], q[2]), min(p[3], q[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    return inter / ((p[2] - p[0]) * (p[3] - p[1]) + (q[2] - q[0]) * (q[3] - q[1]) - inter)


def icc1(groups):
    groups = [g for g in groups if len(g) >= 3]
    if len(groups) < 3:
        return None, len(groups)
    k = np.mean([len(g) for g in groups])
    allv = np.concatenate(groups)
    msb = sum(len(g) * (np.mean(g) - allv.mean()) ** 2 for g in groups) / (len(groups) - 1)
    msw = sum(((np.array(g) - np.mean(g)) ** 2).sum() for g in groups) / (len(allv) - len(groups))
    return round(float((msb - msw) / (msb + (k - 1) * msw)), 3), len(groups)


def load_app(minimal=False):
    # review and analyze need only detection, 3D landmarks (QC and skin mask) and age (eligibility);
    # prepare keeps the full model set it was run with
    kw = {"allowed_modules": ["detection", "landmark_3d_68", "genderage"]} if minimal else {}
    app = insightface.app.FaceAnalysis(name="buffalo_l", providers=["CPUExecutionProvider"], **kw)
    app.prepare(ctx_id=0, det_size=(640, 640))
    return app


def prepare():
    OUT.mkdir(exist_ok=True)
    app = load_app()
    cap = cv2.VideoCapture(str(VIDEO))
    fps, n = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    pilot, dense = frame_plan(n, fps)
    c = {"frames_pilot": len(pilot), "frames_dense_11min": len(dense), "frames_dark_skipped": 0, "faces_detected": 0,
         "faces_excluded_child_or_age_uncertain": 0, "adult_eligible": 0, "adult_pass_qc": 0, "adult_mask_failed": 0}
    cands, tracks, prev, last_hash = [], [], [], None
    for i, fr, faces in iterate(app, pilot | dense):
        gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        if gray.mean() < DARK_MEAN:
            c["frames_dark_skipped"] += 1
            continue
        in_dense = i in dense
        h = (cv2.resize(gray, (9, 8))[:, 1:] > cv2.resize(gray, (9, 8))[:, :-1]).flatten()
        if not in_dense or last_hash is None or int((h != last_hash).sum()) > 20:
            prev = []  # shot change or sparse frame: tracks do not continue
        last_hash = h if in_dense else None
        cur = []
        for j, f in enumerate(faces):
            c["faces_detected"] += 1
            if not eligible(f):
                c["faces_excluded_child_or_age_uncertain"] += 1
                continue
            c["adult_eligible"] += 1
            if not passes_qc(fr, f):
                continue
            c["adult_pass_qc"] += 1
            mb = measure_b(fr, f)
            if mb is None:
                c["adult_mask_failed"] += 1
                continue
            mbg = measure_b(fr, f, grey_world=True)
            rec = {"frame": i, "face": j, "a": measure_a(fr, f), **mb, "ITA_gw": mbg["ITA"] if mbg else None, "track": None,
                   "frame_mean": float(gray.mean()), "dense": in_dense}
            if in_dense:
                best = max(prev, key=lambda p: iou(p[0], f.bbox), default=None)
                if best is not None and iou(best[0], f.bbox) > 0.3:
                    rec["track"] = best[1]
                else:
                    rec["track"] = len(tracks)
                    tracks.append(rec["track"])
                cur.append((f.bbox, rec["track"]))
            cands.append(rec)
        prev = cur

    by_track = {}
    for r in cands:
        if r["track"] is not None and r["exposure_ok"] and not r["chroma_invalid"]:
            by_track.setdefault(r["track"], []).append(r)
    rel = {}
    for key in ("a", "L", "ITA"):
        rel[key] = dict(zip(("icc1", "tracks_used"), icc1([[r[key] for r in v] for v in by_track.values()])))

    sample, composition = draw_sample([r for r in cands if r["exposure_ok"] and not r["chroma_invalid"]], n / fps)
    with open(OUT / "sample_index.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sample_id", "frame_index", "face_index"])
        for k, r in enumerate(sample):
            w.writerow([f"S{k + 1:03d}", r["frame"], r["face"]])

    ok = [r for r in cands if r["exposure_ok"] and not r["chroma_invalid"]]
    def hist(vals, edges_):
        return {"bin_edges": list(edges_), "counts": np.histogram(vals, bins=edges_)[0].tolist()}
    a_all, L_all, ita_all = [r["a"] for r in ok], [r["L"] for r in ok], [r["ITA"] for r in ok]
    rho_ab = spearmanr(a_all, ita_all).statistic if len(ok) > 2 else None
    summary = {"counts": c, "faces_exposure_ok_chroma_valid": len(ok),
               "faces_exposure_flagged": sum(not r["exposure_ok"] for r in cands),
               "faces_exposure_ok_chroma_invalid_bstar_le_0": sum(r["exposure_ok"] and r["chroma_invalid"] for r in cands),
               "tracks_in_11min": len(tracks), "tracks_with_3plus_exposure_ok_faces": rel["ITA"]["tracks_used"],
               "within_track_reliability_icc1": rel, "reliability_target_icc": 0.75,
               "spearman_measure_a_vs_ITA": round(float(rho_ab), 3) if rho_ab is not None else None,
               "spearman_grey_world_ITA_vs_ITA": round(float(spearmanr([r["ITA"] for r in ok if r["ITA_gw"] is not None],
                                                                        [r["ITA_gw"] for r in ok if r["ITA_gw"] is not None]).statistic), 3) if len(ok) > 2 else None,
               "faces_grey_world_ITA_undefined": sum(r["ITA_gw"] is None for r in ok),
               "measure_a_histogram": hist(a_all, list(range(0, 260, 10))),
               "L_star_histogram": hist(L_all, list(range(0, 105, 5))),
               "ITA_histogram_deg": hist(ita_all, list(range(-90, 95, 10))),
               "ITA_published_bands_faces": {
                   "very_light_gt55": int(sum(x > 55 for x in ita_all)), "light_41_55": int(sum(41 < x <= 55 for x in ita_all)),
                   "intermediate_28_41": int(sum(28 < x <= 41 for x in ita_all)), "tan_10_28": int(sum(10 < x <= 28 for x in ita_all)),
                   "brown_-30_10": int(sum(-30 < x <= 10 for x in ita_all)), "dark_le_-30": int(sum(x <= -30 for x in ita_all))},
               "ITA_bands_note": "face counts, not people, not groups; bands are reported only for comparison and are not assigned",
               "sample_size": len(sample), "sample_composition": composition, "seed": SEED}
    (OUT / "prepare_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=1))


LOW_BANDS = (("tan_10_28", 10, 28), ("brown_-30_10", -30, 10), ("dark_le_-30", -90, -30))
TIME_SEGMENTS = 4  # equal parts of the video, the 11:00-11:59 dense range is its own segment


def draw_sample(pool, duration_s):
    """Every face with ITA > 28 is included. Remaining slots: equal allocation over the three lower ITA bands;
    inside a band, cells = time segment x frame-brightness tercile, filled round-robin in random cell order with
    one random face per visit, at most one face per track. Selection uses only these fields, never appearance."""
    rng = random.Random(SEED)
    def seg(r):
        return "11:00-11:59" if r["dense"] else f"T{min(TIME_SEGMENTS - 1, int(r['frame'] / (duration_s * 29.97) * TIME_SEGMENTS)) + 1}"
    t1, t2 = np.quantile([r["frame_mean"] for r in pool], [1 / 3, 2 / 3])
    def light(r):
        return "low" if r["frame_mean"] < t1 else "mid" if r["frame_mean"] < t2 else "high"
    high = [r for r in pool if r["ITA"] > 28]
    sample, used_tracks = list(high), {r["track"] for r in high if r["track"] is not None}
    per_band = (SAMPLE_SIZE - len(sample)) // len(LOW_BANDS)
    extra = (SAMPLE_SIZE - len(sample)) - per_band * len(LOW_BANDS)
    for b, (name, lo, hi) in enumerate(LOW_BANDS):
        quota = per_band + (1 if b < extra else 0)
        cells = {}
        for r in pool:
            if lo < r["ITA"] <= hi if name != "dark_le_-30" else r["ITA"] <= hi:
                cells.setdefault((seg(r), light(r)), []).append(r)
        keys = sorted(cells)
        rng.shuffle(keys)
        for k in keys:
            rng.shuffle(cells[k])
        taken = 0
        while taken < quota and any(cells[k] for k in keys):
            for k in keys:
                while cells[k]:
                    r = cells[k].pop()
                    if r["track"] is None or r["track"] not in used_tracks:
                        sample.append(r)
                        used_tracks.add(r["track"]) if r["track"] is not None else None
                        taken += 1
                        break
                if taken >= quota:
                    break
    rng.shuffle(sample)
    def counts(key):
        out = {}
        for r in sample:
            out[key(r)] = out.get(key(r), 0) + 1
        return dict(sorted(out.items()))
    band = lambda r: "above_28" if r["ITA"] > 28 else next(nm for nm, lo, hi in LOW_BANDS if (r["ITA"] > lo or nm == "dark_le_-30") and r["ITA"] <= hi)
    comp = {"faces_ITA_gt_28_in_pool": len(high), "distinct_tracks_or_sparse_faces_among_ITA_gt_28":
                len({("t", r["track"]) if r["track"] is not None else ("f", r["frame"], r["face"]) for r in high}),
            "by_ITA_band": counts(band), "by_time_segment": counts(seg), "by_frame_brightness_tercile": counts(light),
            "frame_brightness_tercile_edges": [round(float(t1), 1), round(float(t2), 1)]}
    return sample, comp


N_BOOT = 2000


def ita_band(x):
    return "above_28" if x > 28 else "tan_10_28" if x > 10 else "brown_-30_10" if x > -30 else "dark_le_-30"


def faces_for(sample_rows):
    app = load_app(minimal=True)
    want = {int(r["frame_index"]) for r in sample_rows}
    got = {}
    for i, fr, faces in iterate(app, want):
        got[i] = (fr, faces)
    return got


GUARD_REASONS = ("frame_not_read", "face_index_out_of_range", "not_eligible_adult", "fails_qc", "skin_mask_failed",
                 "exposure_not_ok", "chroma_invalid")


def guarded_face(data, row):
    """Return (status, frame, face, measure_b) for a sampled face after re-detection.

    prepare only sampled faces that were eligible adults, passed QC, had acceptable exposure and valid chroma,
    so the stored face index must still point at such a face. Any failure means the index can no longer be
    trusted to be the same face: the face is skipped, never displayed or scored, and never replaced by another.
    Passing every check is necessary for a match but cannot prove identity, because no identifying
    reference is stored."""
    if int(row["frame_index"]) not in data:
        return "frame_not_read", None, None, None
    fr, faces = data[int(row["frame_index"])]
    k = int(row["face_index"])
    if not 0 <= k < len(faces):
        return "face_index_out_of_range", None, None, None
    f = faces[k]
    if not eligible(f):
        return "not_eligible_adult", None, None, None
    if not passes_qc(fr, f):
        return "fails_qc", None, None, None
    mb = measure_b(fr, f)
    if mb is None:
        return "skin_mask_failed", None, None, None
    if not mb["exposure_ok"]:
        return "exposure_not_ok", None, None, None
    if mb["chroma_invalid"]:
        return "chroma_invalid", None, None, None
    return "ok", fr, f, mb


def swatch_strip(width):
    strip = np.full((70, width, 3), 255, np.uint8)
    w = width // 10
    for k, hx in enumerate(MST_HEX):
        r, g, b = (int(hx[p:p + 2], 16) for p in (0, 2, 4))
        strip[:50, k * w:(k + 1) * w - 4] = (b, g, r)
        cv2.putText(strip, str(k + 1), (k * w + w // 2 - 8, 66), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    return strip


def review(reviewer):
    rows = list(csv.DictReader(open(OUT / "sample_index.csv")))
    out_path = OUT / f"ratings_{reviewer}.csv"
    done = {r["sample_id"] for r in csv.DictReader(open(out_path))} if out_path.exists() else set()
    print(f"Reviewer {reviewer}: adult faces only, blind to all scores, nothing saved except your rating.")
    if input("Type yes to confirm you agreed to take part and understand the procedure: ").strip().lower() != "yes":
        return
    rng = random.Random(f"{SEED}-{reviewer}")
    rng.shuffle(rows)
    data = faces_for(rows)
    guard = {g: 0 for g in GUARD_REASONS}
    new = not out_path.exists()
    with open(out_path, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["sample_id", "reviewer", "mst_rating"])
        for r in rows:
            if r["sample_id"] in done:
                continue
            status, fr, f, _ = guarded_face(data, r)
            if status != "ok":
                guard[status] += 1
                continue  # not displayed, no rating row written
            px1, py1, px2, py2 = padded(fr, f)
            face = cv2.resize(fr[py1:py2, px1:px2], (400, int(400 * (py2 - py1) / (px2 - px1))))
            view = np.vstack([face, swatch_strip(400)])
            cv2.imshow("MST rating: 1-9, 0 = 10, s = skip, q = quit", view)
            key = cv2.waitKey(0) & 0xFF
            del face, view
            if key == ord("q"):
                break
            rating = "" if key == ord("s") else (10 if key == ord("0") else key - ord("0") if ord("1") <= key <= ord("9") else "")
            w.writerow([r["sample_id"], reviewer, rating])
            fh.flush()
    cv2.destroyAllWindows()
    print("guard skips (not displayed):", json.dumps(guard))


def analyze():
    from sklearn.metrics import cohen_kappa_score
    rows = list(csv.DictReader(open(OUT / "sample_index.csv")))
    rat = {}
    for rv in ("A", "B"):
        p = OUT / f"ratings_{rv}.csv"
        rat[rv] = {r["sample_id"]: int(r["mst_rating"]) for r in csv.DictReader(open(p)) if r["mst_rating"]} if p.exists() else {}
    data = faces_for(rows)
    guard = {g: 0 for g in GUARD_REASONS}
    meas = {}
    for r in rows:
        status, fr, f, mb = guarded_face(data, r)
        if status != "ok":
            guard[status] += 1
            continue
        meas[r["sample_id"]] = {"a": measure_a(fr, f), "ITA": mb["ITA"], "L": mb["L"]}  # measure_b computed once
    res = {"sample_rows": len(rows), "guard_passed": len(meas), "guard_failures": guard,
           "guard_note": "passing the guard is necessary for the stored index to be the same face; identity cannot be proven"}
    if sum(guard.values()):
        res["stopped"] = "guard failure: ratings are not interpreted"
        (OUT / "analysis_summary.json").write_text(json.dumps(res, indent=2))
        print(json.dumps(res, indent=1))
        return
    both = [s_ for s_ in meas if s_ in rat["A"] and s_ in rat["B"]]
    res.update({"rated_A": sum(s_ in meas for s_ in rat["A"]), "rated_B": sum(s_ in meas for s_ in rat["B"]), "rated_both": len(both)})
    if len(both) >= 5:
        A, B = np.array([rat["A"][s_] for s_ in both]), np.array([rat["B"][s_] for s_ in both])
        mean_r = (A + B) / 2
        res["weighted_kappa_A_B_quadratic"] = round(float(cohen_kappa_score(A, B, weights="quadratic")), 3)
        res["exact_agreement"] = round(float(np.mean(A == B)), 3)
        res["within_one_step"] = round(float(np.mean(abs(A - B) <= 1)), 3)
        rng = np.random.default_rng(SEED)
        boot = [rng.integers(0, len(both), len(both)) for _ in range(N_BOOT)]
        def ci(stat):
            vals = [stat(ix) for ix in boot]
            return [round(float(v), 3) for v in np.nanpercentile(vals, [2.5, 97.5])]
        for key in ("a", "L", "ITA"):
            # MST rises with darkness while the measures rise with lightness, so the expected sign is negative
            m = np.array([meas[s_][key] for s_ in both])
            res[f"spearman_mean_MST_vs_{key}"] = round(float(spearmanr(mean_r, m).statistic), 3)
            res[f"spearman_mean_MST_vs_{key}_ci95"] = ci(lambda ix, m=m: spearmanr(mean_r[ix], m[ix]).statistic)
        res["weighted_kappa_ci95"] = ci(lambda ix: cohen_kappa_score(A[ix], B[ix], weights="quadratic"))
        bands = np.array([ita_band(meas[s_]["ITA"]) for s_ in both])
        by_band = {}
        for name in ("above_28", "tan_10_28", "brown_-30_10", "dark_le_-30"):
            v = mean_r[bands == name]
            if len(v):
                bv = [np.mean(rng.choice(v, len(v))) for _ in range(N_BOOT)]
                by_band[name] = {"n_paired": int(len(v)), "mean_reviewer_MST": round(float(v.mean()), 2),
                                 "mean_ci95": [round(float(x), 2) for x in np.percentile(bv, [2.5, 97.5])],
                                 "median": float(np.median(v)), "min": float(v.min()), "max": float(v.max()),
                                 "share_MST_le_4": round(float(np.mean(v <= 4)), 2)}
        res["reviewer_mean_MST_by_ITA_band"] = by_band
        hi, lo = mean_r[bands == "above_28"], mean_r[bands != "above_28"]
        if len(hi) and len(lo):
            d = [np.mean(rng.choice(hi, len(hi))) - np.mean(rng.choice(lo, len(lo))) for _ in range(N_BOOT)]
            res["difference_mean_MST_above_28_minus_lower"] = {"value": round(float(hi.mean() - lo.mean()), 2),
                                                               "ci95": [round(float(x), 2) for x in np.percentile(d, [2.5, 97.5])]}
        res["ci_method"] = (f"percentile bootstrap over paired faces, {N_BOOT} resamples, seed {SEED}; faces are resampled as "
                            "independent units although some may be the same person; the sample over-represents ITA > 28 by design")
    (OUT / "analysis_summary.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["prepare", "review", "analyze"])
    ap.add_argument("--reviewer", choices=["A", "B"])
    a = ap.parse_args()
    {"prepare": prepare, "review": lambda: review(a.reviewer), "analyze": analyze}[a.step]()
