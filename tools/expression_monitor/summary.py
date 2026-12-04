"""Per-session expression summary, counted per fixed time interval.

Session time is cut into INTERVAL_S intervals (video time for files, clock
time for the webcam). For each face and each model configuration, an interval
counts once, with the latest prediction that model made inside it. This keeps
the frame rate from weighting the counts, and seconds with no valid reading
are simply not counted. Configurations are never mixed.
"""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass, field

INTERVAL_S = 1.0
MAX_FACES = 200  # per-face detail kept for at most this many faces; session totals are unaffected
MAX_SEGMENTS_PER_FACE = 300


@dataclass
class _FaceConfig:
    counts: Counter = field(default_factory=Counter)
    segments: deque = field(default_factory=lambda: deque(maxlen=MAX_SEGMENTS_PER_FACE))  # [start, end, label]
    interval: int | None = None
    label: str | None = None  # latest label in the current, not yet counted interval


class Summary:
    def __init__(self) -> None:
        self.clear()

    def clear(self) -> None:
        self._faces: dict[int, dict[str, _FaceConfig]] = {}
        self._overall: dict[str, Counter] = {}
        self.first_time: float | None = None
        self.last_time: float | None = None

    def observe(self, track_id: int, config_id: str, t: float, label: str) -> None:
        self.first_time = t if self.first_time is None else self.first_time
        self.last_time = t
        face = self._faces.get(track_id)
        if face is None:
            if len(self._faces) >= MAX_FACES:
                self._faces.pop(next(iter(self._faces)))
            face = self._faces[track_id] = {}
        fc = face.setdefault(config_id, _FaceConfig())
        interval = int(t // INTERVAL_S)
        if fc.interval is not None and interval != fc.interval:
            self._commit(config_id, fc)
        fc.interval, fc.label = interval, label

    def _commit(self, config_id: str, fc: _FaceConfig) -> None:
        fc.counts[fc.label] += 1
        self._overall.setdefault(config_id, Counter())[fc.label] += 1
        start = fc.interval * INTERVAL_S
        if fc.segments and fc.segments[-1][2] == fc.label and fc.segments[-1][1] >= start:
            fc.segments[-1][1] = start + INTERVAL_S
        else:
            fc.segments.append([start, start + INTERVAL_S, fc.label])

    @staticmethod
    def _with_current(counts: Counter, fc: _FaceConfig | None) -> Counter:
        out = Counter(counts)
        if fc is not None and fc.label is not None:
            out[fc.label] += 1
        return out

    def overall(self) -> dict[str, dict]:
        configs = set(self._overall) | {c for face in self._faces.values() for c in face}
        out = {}
        for config_id in configs:
            counts = Counter(self._overall.get(config_id, Counter()))
            for face in self._faces.values():
                fc = face.get(config_id)
                if fc is not None and fc.label is not None:
                    counts[fc.label] += 1
            out[config_id] = {"counts": dict(counts), "samples": sum(counts.values())}
        return out

    def face(self, track_id: int) -> dict[str, dict]:
        out = {}
        for config_id, fc in self._faces.get(track_id, {}).items():
            counts = self._with_current(fc.counts, fc)
            segments = [list(s) for s in fc.segments]
            if fc.label is not None:
                start = fc.interval * INTERVAL_S
                if segments and segments[-1][2] == fc.label and segments[-1][1] >= start:
                    segments[-1][1] = start + INTERVAL_S
                else:
                    segments.append([start, start + INTERVAL_S, fc.label])
            changes = sum(1 for a, b in zip(segments, segments[1:]) if a[2] != b[2])
            out[config_id] = {"counts": dict(counts), "samples": sum(counts.values()),
                              "changes": changes, "segments": segments}
        return out
