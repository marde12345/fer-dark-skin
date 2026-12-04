"""Calibrate the face re-identification threshold on the project's source video.

    uv run python tools/expression_monitor/calibrate_reid.py [--segments 40]

There are no identity labels, so the script uses two facts that hold
without them:

- impostor pairs: two different faces in the same frame are different people;
- genuine pairs: a face linked to exactly one face in the next frame
  (IoU >= 0.5, 0.5 s apart) is the same person, so each linked chain is one
  person.

The recovery rule is then simulated as the app uses it: a later face from a
chain is the query, and the gallery holds every chain of that segment
(reference = mean of its first 3 embeddings). For each (threshold, margin),
the script counts correct restores, wrong restores and "new ID" outcomes.
Other chains may be the same person re-entering, so wrong restores are an
upper bound.

Frames and embeddings stay in memory. Only aggregate statistics are written
(reid_calibration.json next to this file).
"""

from __future__ import annotations

import argparse
import json
import sys
from itertools import combinations
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from configs import REPO_ROOT  # noqa: E402
from engine import load_models  # noqa: E402
from tracker import iou  # noqa: E402

VIDEO = REPO_ROOT / "data" / "raw" / "videos" / "pesta_babi.mp4"
STEP_S = 0.5
SEGMENT_S = 20.0
MIN_LAG_FRAMES = 4  # queries at least 2 s after the chain started
THRESHOLDS = [round(t, 2) for t in np.arange(0.20, 0.71, 0.05)]
MARGINS = [0.0, 0.05, 0.10, 0.15]


def segment_faces(cap, detector, start_s: float, width: int) -> list[list[tuple[np.ndarray, np.ndarray]]]:
    frames = []
    fps = cap.get(cv2.CAP_PROP_FPS)
    for k in range(int(SEGMENT_S / STEP_S)):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int((start_s + k * STEP_S) * fps))
        ok, frame = cap.read()
        if not ok:
            break
        if width and frame.shape[1] > width:  # the page sends frames at most this wide (app.js CAPTURE_WIDTH)
            frame = cv2.resize(frame, (width, round(frame.shape[0] * width / frame.shape[1])), interpolation=cv2.INTER_AREA)
        faces = [f for f in detector.get(frame) if f.normed_embedding is not None]
        frames.append([(np.asarray(f.bbox, float), np.asarray(f.normed_embedding, float)) for f in faces])
    return frames


def chains(frames) -> list[list[tuple[int, np.ndarray]]]:
    """Link faces frame to frame only when the link is unambiguous in both directions."""
    out, open_chains = [], {}
    for t, faces in enumerate(frames):
        new_open = {}
        prev = frames[t - 1] if t else []
        for j, (box, emb) in enumerate(faces):
            back = [i for i, (pbox, _) in enumerate(prev) if iou(pbox, box) >= 0.5]
            if len(back) == 1 and back[0] in open_chains:
                fwd = [k for k, (b, _) in enumerate(faces) if iou(prev[back[0]][0], b) >= 0.5]
                if len(fwd) == 1:
                    chain = open_chains.pop(back[0])
                    chain.append((t, emb))
                    new_open[j] = chain
                    continue
            chain = [(t, emb)]
            out.append(chain)
            new_open[j] = chain
        open_chains = new_open
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--segments", type=int, default=40)
    parser.add_argument("--width", type=int, default=640, help="frame width the app analyzes (0 = full resolution)")
    parser.add_argument("--out", default=str(HERE / "reid_calibration.json"))
    args = parser.parse_args()

    detector, _, _, errors = load_models()
    if detector is None:
        raise SystemExit(f"detector unavailable: {errors}")
    cap = cv2.VideoCapture(str(VIDEO))
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / cap.get(cv2.CAP_PROP_FPS)
    starts = np.linspace(60, duration - 60 - SEGMENT_S, args.segments)

    impostor, genuine = [], []
    outcomes = {(t, m): {"correct": 0, "wrong": 0, "new_id": 0} for t in THRESHOLDS for m in MARGINS}
    n_frames = n_faces = n_chains = 0
    for s_idx, start in enumerate(starts):
        frames = segment_faces(cap, detector, float(start), args.width)
        n_frames += len(frames)
        n_faces += sum(len(f) for f in frames)
        for faces in frames:
            impostor += [float(a[1] @ b[1]) for a, b in combinations(faces, 2)]
        segment_chains = [c for c in chains(frames) if len(c) >= 2]
        n_chains += len(segment_chains)
        refs = []
        for c in segment_chains:
            ref = np.mean([e for _, e in c[:3]], axis=0)
            refs.append(ref / np.linalg.norm(ref))
        for ci, c in enumerate(segment_chains):
            for t_idx, emb in c:
                if t_idx - c[0][0] < MIN_LAG_FRAMES:
                    continue
                genuine.append(float(refs[ci] @ emb))
                sims = np.array([r @ emb for r in refs])
                order = np.argsort(-sims)
                best = sims[order[0]]
                second = sims[order[1]] if len(order) > 1 else -1.0
                for (t, m), counts in outcomes.items():
                    if best >= t and best - second >= m:
                        counts["correct" if order[0] == ci else "wrong"] += 1
                    else:
                        counts["new_id"] += 1
        print(f"segment {s_idx + 1}/{len(starts)}: {len(frames)} frames, {len(segment_chains)} chains", flush=True)

    def q(x):
        return {p: round(float(np.percentile(x, p)), 3) for p in (1, 5, 50, 95, 99, 99.9, 100)} if x else {}

    report = {
        "source": "data/raw/videos/pesta_babi.mp4 (in memory; no frames or embeddings written)",
        "sampling": {"segments": len(starts), "segment_seconds": SEGMENT_S, "step_seconds": STEP_S,
                     "frame_width": args.width or "full resolution"},
        "frames": n_frames,
        "faces": n_faces,
        "chains_len_ge_2": n_chains,
        "similarity": "cosine of InsightFace normed_embedding (buffalo_l w600k_r50, L2-normalized)",
        "impostor_pairs": len(impostor),
        "impostor_quantiles": q(impostor),
        "impostor_rate_at_or_above": {str(t): round(float(np.mean(np.array(impostor) >= t)), 5) for t in THRESHOLDS},
        "genuine_pairs_lag_ge_2s": len(genuine),
        "genuine_quantiles": q(genuine),
        "rule_simulation": [
            {"threshold": t, "margin": m, **c, "wrong_rate": round(c["wrong"] / max(1, sum(c.values())), 4),
             "restore_rate": round(c["correct"] / max(1, sum(c.values())), 4)}
            for (t, m), c in outcomes.items()
        ],
    }
    Path(args.out).write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != "rule_simulation"}, indent=2))


if __name__ == "__main__":
    main()
