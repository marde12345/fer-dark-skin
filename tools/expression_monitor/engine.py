"""Detection, tracking and inference for one camera session.

One detection pass per frame. Every configuration for a face receives
the same padded crop taken from that frame. Frames and crops exist only
in memory and are never written anywhere.
"""

from __future__ import annotations

import base64
import time
from pathlib import Path

import cv2
import numpy as np

from configs import (
    ARCFACE_LR_PATH,
    INCLUSIVE_EXPRESSION_PATH,
    CONFIGURATIONS,
    CROP_PADDING,
    HSEMOTION_MODEL_NAME,
    arcface_scores,
    hsemotion_scores,
)
from fer_dataset.shared.clahe import apply_strategy_b_clahe
from history import History
from inclusive import AdaptedHead, InclusiveExpressionModel
from reid import Gallery
from summary import INTERVAL_S, Summary
from tracker import Tracker

MAX_FACES_ANALYZED = 4  # largest faces first; extra faces are tracked but not analyzed
RECOVERED_LABEL_S = 8.0  # how long a restored face shows as "Recovered"
THUMBNAIL_SIZE = 64


def padded_crop(frame: np.ndarray, bbox) -> np.ndarray:
    """Same crop as src/fer_dataset/pipeline/face_detector.py (20% padding, clipped)."""
    x1, y1, x2, y2 = np.asarray(bbox).astype(int)
    w, h = x2 - x1, y2 - y1
    x1, y1 = max(0, x1 - int(w * CROP_PADDING)), max(0, y1 - int(h * CROP_PADDING))
    x2 = min(frame.shape[1], x2 + int(w * CROP_PADDING))
    y2 = min(frame.shape[0], y2 + int(h * CROP_PADDING))
    return frame[y1:y2, x1:x2]


def load_models(arcface_path: Path = ARCFACE_LR_PATH) -> tuple[object, object, object, dict[str, str]]:
    detector = hsemotion = classifier = None
    errors: dict[str, str] = {}
    try:
        import insightface

        detector = insightface.app.FaceAnalysis(
            name="buffalo_l", allowed_modules=["detection", "recognition", "landmark_3d_68"], providers=["CPUExecutionProvider"]
        )
        detector.prepare(ctx_id=0, det_size=(640, 640))
    except Exception as exc:  # noqa: BLE001 -- reported to the UI
        detector, errors["detector"] = None, str(exc)
    try:
        from hsemotion_onnx.facial_emotions import HSEmotionRecognizer

        hsemotion = HSEmotionRecognizer(model_name=HSEMOTION_MODEL_NAME)
    except Exception as exc:  # noqa: BLE001
        errors["hsemotion"] = str(exc)
    try:
        import joblib

        if not Path(arcface_path).exists():
            raise FileNotFoundError(f"checkpoint not found: {arcface_path}")
        classifier = joblib.load(arcface_path)
    except Exception as exc:  # noqa: BLE001
        errors["arcface"] = str(exc)
    return detector, hsemotion, classifier, errors


def load_expression_model(path: Path = INCLUSIVE_EXPRESSION_PATH) -> tuple[InclusiveExpressionModel | None, str | None]:
    """The inclusive expression model, or None and the reason it could not be loaded."""
    try:
        if not Path(path).exists():
            raise FileNotFoundError(f"checkpoint not found: {path}")
        return InclusiveExpressionModel(AdaptedHead.load(path)), None
    except Exception as exc:  # noqa: BLE001 -- reported to the UI
        return None, str(exc)


class Session:
    def __init__(self, detector, hsemotion, classifier, load_errors: dict[str, str] | None = None,
                 tracker: Tracker | None = None, history: History | None = None,
                 gallery: Gallery | None = None, reid_enabled: bool = True, expression_model=None) -> None:
        self.detector = detector
        self.hsemotion = hsemotion
        self.classifier = classifier
        self.expression_model = expression_model
        self.load_errors = load_errors or {}
        self.tracker = tracker or Tracker()
        self.history = history or History()
        self.gallery = gallery or Gallery()
        self.reid_enabled = reid_enabled  # off: no embeddings are kept and no track is restored by appearance
        self.summary = Summary()
        self.epoch = 0  # bumped by reset(); frames from an earlier epoch are refused
        self.first_time: float | None = None
        self.last_time: float | None = None
        self.last_latency_ms: float | None = None

    def available(self) -> dict[str, str | None]:
        """Configuration id -> None if usable, else the reason it is not."""
        out: dict[str, str | None] = {}
        for c in CONFIGURATIONS:
            if not c.enabled:
                out[c.id] = c.disabled_reason
            elif c.id.startswith("hse") and self.hsemotion is None:
                out[c.id] = "HSEmotion model could not be loaded: " + self.load_errors.get("hsemotion", "unknown error")
            elif c.id.startswith("inc") and self.expression_model is None:
                out[c.id] = "Inclusive expression model could not be loaded: " + self.load_errors.get("inclusive", "unknown error")
            elif c.id.startswith("arc") and self.classifier is None:
                out[c.id] = "ArcFace classifier could not be loaded: " + self.load_errors.get("arcface", "unknown error")
            else:
                out[c.id] = None
        return out

    def reset(self) -> None:
        """End the session: forget all tracks, history, reference pictures and embeddings."""
        self.tracker = Tracker(self.tracker.iou_threshold, self.tracker.max_missed, self.tracker.min_hits)
        self.history.clear()
        self.gallery.clear()
        self.summary.clear()
        self.epoch += 1
        self.first_time = self.last_time = None

    def check_frame(self, epoch: int | None, t: float | None) -> str | None:
        """Reason to refuse a frame, or None. t is the video time in seconds, if any."""
        if epoch is not None and epoch != self.epoch:
            return "frame belongs to an earlier session"
        if t is not None and self.last_time is not None and t <= self.last_time:
            return "frame is not newer than the previous one; reset the session after seeking"
        return None

    def _hsemotion(self, image: np.ndarray) -> dict[str, float]:
        """HSEmotion expects RGB; frames are decoded as BGR (thesis iteration 2 found the BGR input bug)."""
        _, probs = self.hsemotion.predict_emotions(cv2.cvtColor(image, cv2.COLOR_BGR2RGB), logits=False)
        return hsemotion_scores(self.hsemotion.idx_to_class, probs)

    def _analyze(self, frame: np.ndarray, face) -> dict[str, dict]:
        usable = self.available()
        crop = padded_crop(frame, face.bbox)
        results: dict[str, dict] = {}
        if crop.size == 0:
            return results

        def run(config_id, fn):
            if usable.get(config_id) is not None:
                return
            try:
                results[config_id] = {"scores": fn()}
            except Exception as exc:  # noqa: BLE001 -- one model failing must not stop the others
                results[config_id] = {"error": str(exc)}

        run("inc_expression", lambda: self.expression_model.scores(crop))
        run("hse_original", lambda: self._hsemotion(crop))
        run("hse_clahe", lambda: self._hsemotion(apply_strategy_b_clahe(crop)[0]))
        run("arc_original", lambda: arcface_scores(
            self.classifier.predict_proba(np.asarray(face.normed_embedding, dtype=np.float32).reshape(1, -1))[0]
        ))
        return results

    def _restore_returning_faces(self, faces, assigned: dict[int, int], now: float) -> list[int]:
        """Stage B: give unconfirmed new tracks the identity of a matching lost face."""
        visible = {assigned[d] for d in range(len(faces))}
        queries = {}
        for d_idx, face in enumerate(faces):
            track = self.tracker.get(assigned[d_idx])
            if track is not None and not track.confirmed and getattr(face, "normed_embedding", None) is not None:
                queries[track.id] = face.normed_embedding
        candidates = [i for i, e in self.gallery.entries.items()
                      if i not in visible and now - e.last_seen <= self.gallery.window_s]
        recovered = []
        for new_id, old_id in self.gallery.match(queries, candidates).items():
            entry = self.gallery.entries[old_id]
            self.tracker.adopt(new_id, old_id, entry.number, entry.first_seen, now)
            for d_idx, tid in assigned.items():
                if tid == new_id:
                    assigned[d_idx] = old_id
            recovered.append(entry.number)
        return recovered

    def _thumbnail(self, frame: np.ndarray, bbox) -> str | None:
        crop = padded_crop(frame, bbox)
        if crop.size == 0:
            return None
        ok, buf = cv2.imencode(".jpg", cv2.resize(crop, (THUMBNAIL_SIZE, THUMBNAIL_SIZE)), [cv2.IMWRITE_JPEG_QUALITY, 75])
        return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode() if ok else None

    def process(self, frame: np.ndarray, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        self.first_time = now if self.first_time is None else self.first_time
        self.last_time = now
        start = time.perf_counter()
        faces = list(self.detector.get(frame))
        assigned, retired = self.tracker.update([f.bbox for f in faces], now, assign_numbers=False)
        recovered = self._restore_returning_faces(faces, assigned, now) if self.reid_enabled else []
        self.tracker.assign_numbers()
        self.gallery.mark_lost(retired)
        self.history.drop(self.gallery.expire(now) + [i for i in retired if i not in self.gallery.entries])

        by_size = sorted(range(len(faces)), key=lambda i: -(faces[i].bbox[2] - faces[i].bbox[0]))
        analyzed = set(by_size[:MAX_FACES_ANALYZED])
        results_by_track: dict[int, dict] = {}
        landmarks_by_track: dict[int, list] = {}
        h, w = frame.shape[:2]
        for d_idx, face in enumerate(faces):
            track = self.tracker.get(assigned[d_idx])
            if track is None or not track.confirmed:
                continue
            if self.reid_enabled and getattr(face, "normed_embedding", None) is not None:
                self.gallery.observe(track.id, track.number, track.first_seen, now, face.bbox, face.normed_embedding,
                                     lambda f=face: self._thumbnail(frame, f.bbox))
            lm = getattr(face, "landmark_3d_68", None)
            if lm is not None:  # 68 points, display only (same model as the research QC)
                landmarks_by_track[track.id] = [[round(float(x) / w, 4), round(float(y) / h, 4)] for x, y in lm[:, :2]]
            if d_idx not in analyzed:
                continue
            results = self._analyze(frame, face)
            results_by_track[track.id] = results
            scores = {k: v["scores"] for k, v in results.items() if "scores" in v}
            self.history.add(track.id, now, scores)
            for config_id, s in scores.items():
                self.summary.observe(track.id, config_id, now, max(s, key=s.get))

        def norm_box(b):
            x1, y1, x2, y2 = b
            return [round(max(0.0, x1 / w), 4), round(max(0.0, y1 / h), 4),
                    round(min(1.0, x2 / w), 4), round(min(1.0, y2 / h), 4)]

        tracks = []
        for t in self.tracker.tracks:
            if not t.confirmed:
                continue
            entry = self.gallery.entries.get(t.id)
            if t.missed:
                status = "lost"
            elif t.recovered_at is not None and now - t.recovered_at < RECOVERED_LABEL_S:
                status = "recovered"
            else:
                status = "visible"
            tracks.append({
                "id": t.id,
                "number": t.number,
                "box": norm_box(t.box),
                "visible": t.missed == 0,
                "status": status,
                "last_seen_seconds_ago": round(now - t.last_seen, 1),
                "tracked_seconds": round(now - t.first_seen, 1),
                "thumbnail": entry.thumbnail if entry else None,
                "results": results_by_track.get(t.id),
                "landmarks": landmarks_by_track.get(t.id) if t.missed == 0 else None,
            })
        lost = [
            {"id": i, "number": e.number, "status": "lost", "last_seen_seconds_ago": round(now - e.last_seen, 1),
             "tracked_seconds": round(e.last_seen - e.first_seen, 1), "thumbnail": e.thumbnail}
            for i, e in self.gallery.lost_entries()
        ]
        self.last_latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {
            "time": now,
            "faces_detected": len(faces),
            "faces_not_analyzed": max(0, len(faces) - MAX_FACES_ANALYZED),
            "latency_ms": self.last_latency_ms,
            "tracks": tracks,
            "lost": lost,
            "recovered": recovered,
            "reid": self.reid_status(),
        }

    def summary_payload(self, track_id: int | None) -> dict:
        s = self.summary
        return {
            "interval_seconds": INTERVAL_S,
            "session_seconds": round(self.last_time - self.first_time, 1) if self.first_time is not None else 0.0,
            "face_ids": self.tracker.numbers_issued,
            "overall": s.overall(),
            "face": {"track": track_id, "configs": s.face(track_id) if track_id is not None else {}},
        }

    def reid_status(self) -> dict:
        g = self.gallery
        return {
            "enabled": self.reid_enabled,
            "threshold": g.threshold,
            "margin": g.margin,
            "window_seconds": g.window_s,
            "faces_held": len(g.entries),
            "last_match": g.last_match,
        }
