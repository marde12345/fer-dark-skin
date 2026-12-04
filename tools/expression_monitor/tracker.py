"""SORT-style tracking-by-detection for face boxes.

Boxes are predicted forward with a smoothed constant-velocity model and
matched to new detections with the Hungarian algorithm on IoU. No
appearance features are used: a track is only "the box that keeps
overlapping", so nothing here recognizes or re-identifies a person.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment


def iou(a: np.ndarray, b: np.ndarray) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return float(inter / union) if union > 0 else 0.0


@dataclass
class Track:
    id: int
    box: np.ndarray
    first_seen: float
    last_seen: float
    velocity: np.ndarray = field(default_factory=lambda: np.zeros(4))
    hits: int = 1
    missed: int = 0
    number: int | None = None  # user-facing "Face N", assigned once confirmed
    recovered_at: float | None = None

    @property
    def confirmed(self) -> bool:
        return self.number is not None


class Tracker:
    # min_hits=3: with 2, about half of all face numbers in the source video went to
    # detections that flickered for under a second (see README, "Duplicate face numbers").
    def __init__(self, iou_threshold: float = 0.2, max_missed: int = 6, min_hits: int = 3) -> None:
        self.iou_threshold = iou_threshold
        self.max_missed = max_missed
        self.min_hits = min_hits
        self.tracks: list[Track] = []
        self._next_id = 1
        self._next_number = 1

    def update(self, detections: list, now: float, assign_numbers: bool = True) -> tuple[dict[int, int], list[int]]:
        """Advance one frame.

        Returns ({detection index: track id}, [retired track ids]). Pass
        assign_numbers=False to give new tracks a chance to be restored
        (see adopt) before assign_numbers() hands out new face numbers.
        """
        dets = [np.asarray(d, dtype=float) for d in detections]
        predicted = [t.box + t.velocity for t in self.tracks]

        matches: dict[int, int] = {}
        if self.tracks and dets:
            cost = np.array([[1.0 - iou(p, d) for d in dets] for p in predicted])
            rows, cols = linear_sum_assignment(cost)
            for r, c in zip(rows, cols):
                if 1.0 - cost[r, c] >= self.iou_threshold:
                    matches[c] = r

        assigned: dict[int, int] = {}
        for t_idx, track in enumerate(self.tracks):
            d_idx = next((d for d, t in matches.items() if t == t_idx), None)
            if d_idx is None:
                # Coast on the center's motion only, slowing down each miss, so a lost box
                # neither drifts away nor grows (it used to balloon after scene cuts).
                v = track.velocity
                track.velocity = 0.5 * np.array([(v[0] + v[2]) / 2, (v[1] + v[3]) / 2] * 2)
                track.box = track.box + track.velocity
                track.missed += 1
                continue
            track.velocity = 0.5 * track.velocity + 0.5 * (dets[d_idx] - track.box)
            track.box = dets[d_idx]
            track.hits += 1
            track.missed = 0
            track.last_seen = now
            assigned[d_idx] = track.id

        for d_idx, det in enumerate(dets):
            if d_idx not in matches:
                track = Track(id=self._next_id, box=det, first_seen=now, last_seen=now)
                self._next_id += 1
                self.tracks.append(track)
                assigned[d_idx] = track.id

        if assign_numbers:
            self.assign_numbers()

        retired = [t.id for t in self.tracks if t.missed > self.max_missed]
        self.tracks = [t for t in self.tracks if t.missed <= self.max_missed]
        return assigned, retired

    def assign_numbers(self) -> None:
        for track in self.tracks:
            if track.number is None and track.hits >= self.min_hits:
                track.number = self._next_number
                self._next_number += 1

    def adopt(self, track_id: int, old_id: int, number: int, first_seen: float, now: float) -> None:
        """Give a new track the identity of an earlier one (re-identified elsewhere)."""
        self.tracks = [t for t in self.tracks if t.id != old_id]
        track = self.get(track_id)
        track.id, track.number, track.first_seen, track.recovered_at = old_id, number, first_seen, now

    @property
    def numbers_issued(self) -> int:
        return self._next_number - 1

    def get(self, track_id: int) -> Track | None:
        return next((t for t in self.tracks if t.id == track_id), None)
