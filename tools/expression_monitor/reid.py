"""Session-only re-identification of faces that leave and come back.

The gallery holds, per face, the last few ArcFace embeddings already
computed by the shared detection pass, plus one small thumbnail. A new
face is given an old face's number only if the match is clearly the best
one in both directions (threshold + margin, one-to-one). Everything lives
in memory, and entries expire after the recovery window.

The threshold and margin come from calibrate_reid.py
(see reid_calibration.json and the README).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment

DEFAULT_THRESHOLD = 0.55
DEFAULT_MARGIN = 0.15
DEFAULT_WINDOW_S = 30.0


@dataclass
class Entry:
    number: int
    first_seen: float
    last_seen: float
    box: list
    embeddings: deque
    thumbnail: str | None = None
    lost: bool = False

    def reference(self) -> np.ndarray:
        ref = np.mean(self.embeddings, axis=0)
        return ref / np.linalg.norm(ref)


@dataclass
class Gallery:
    threshold: float = DEFAULT_THRESHOLD
    margin: float = DEFAULT_MARGIN
    window_s: float = DEFAULT_WINDOW_S
    max_lost: int = 16
    embeddings_per_face: int = 5
    entries: dict[int, Entry] = field(default_factory=dict)
    last_match: dict | None = None  # diagnostics for the technical details only

    def observe(self, track_id: int, number: int, first_seen: float, now: float, box, embedding, make_thumbnail) -> None:
        entry = self.entries.get(track_id)
        if entry is None:
            entry = self.entries[track_id] = Entry(number, first_seen, now, list(box), deque(maxlen=self.embeddings_per_face))
        entry.last_seen, entry.box, entry.lost = now, list(box), False
        entry.embeddings.append(np.asarray(embedding, dtype=np.float32))
        if entry.thumbnail is None:
            entry.thumbnail = make_thumbnail()

    def mark_lost(self, track_ids) -> None:
        for track_id in track_ids:
            if track_id in self.entries:
                self.entries[track_id].lost = True
        lost = sorted((e.last_seen, i) for i, e in self.entries.items() if e.lost)
        for _, track_id in lost[: max(0, len(lost) - self.max_lost)]:
            del self.entries[track_id]

    def expire(self, now: float) -> list[int]:
        gone = [i for i, e in self.entries.items() if e.lost and now - e.last_seen > self.window_s]
        for track_id in gone:
            del self.entries[track_id]
        return gone

    def match(self, queries: dict[int, np.ndarray], candidate_ids) -> dict[int, int]:
        """{new track id: old track id} for confident, unambiguous, one-to-one matches."""
        candidates = [i for i in candidate_ids if i in self.entries and self.entries[i].embeddings]
        if not queries or not candidates:
            return {}
        q_ids = list(queries)
        q = np.stack([np.asarray(queries[i], dtype=np.float32) for i in q_ids])
        q /= np.linalg.norm(q, axis=1, keepdims=True)
        refs = np.stack([self.entries[i].reference() for i in candidates])
        sims = q @ refs.T

        restored: dict[int, int] = {}
        rows, cols = linear_sum_assignment(-sims)
        for r, c in zip(rows, cols):
            s = float(sims[r, c])
            runner_up = max(
                [float(x) for k, x in enumerate(sims[r]) if k != c] + [float(x) for k, x in enumerate(sims[:, c]) if k != r],
                default=-1.0,
            )
            if s >= self.threshold and s - runner_up >= self.margin:
                restored[q_ids[r]] = candidates[c]
                self.last_match = {"similarity": round(s, 3), "runner_up": round(runner_up, 3), "restored": True}
            elif s >= self.threshold:
                self.last_match = {"similarity": round(s, 3), "runner_up": round(runner_up, 3), "restored": False}
        return restored

    def lost_entries(self) -> list[tuple[int, Entry]]:
        return [(i, e) for i, e in self.entries.items() if e.lost]

    def clear(self) -> None:
        self.entries.clear()
        self.last_match = None
