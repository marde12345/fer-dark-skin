"""Bounded per-face history of raw model scores.

Each face (track id) has its own deque, so points from different faces
can never be mixed. Within a point, each configuration keeps its own
score dictionary.
"""

from __future__ import annotations

from collections import deque


class History:
    def __init__(self, max_points: int = 150) -> None:
        self.max_points = max_points
        self._points: dict[int, deque] = {}

    def add(self, track_id: int, t: float, scores_by_config: dict[str, dict[str, float]]) -> None:
        if not scores_by_config:
            return
        points = self._points.setdefault(track_id, deque(maxlen=self.max_points))
        points.append({"t": t, "scores": scores_by_config})

    def get(self, track_id: int) -> list[dict]:
        return list(self._points.get(track_id, ()))

    def series(self, track_id: int, config_id: str, expression: str) -> list[tuple[float, float]]:
        return [
            (p["t"], p["scores"][config_id][expression])
            for p in self._points.get(track_id, ())
            if expression in p["scores"].get(config_id, {})
        ]

    def clear(self, track_id: int | None = None) -> None:
        if track_id is None:
            self._points.clear()
        else:
            self._points.pop(track_id, None)

    def drop(self, track_ids: list[int]) -> None:
        for track_id in track_ids:
            self._points.pop(track_id, None)
