"""Expression Monitor — local web app.

    uv run python tools/expression_monitor/server.py   # then open http://localhost:8770

Serves the page and a small JSON API on 127.0.0.1 only. Camera frames
arrive one at a time (the page waits for each answer before sending the
next), are analyzed in memory and discarded.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import threading
import time
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from configs import CONFIGURATIONS, EXP012_NOTE, EXPRESSIONS  # noqa: E402
from engine import MAX_FACES_ANALYZED, Session, load_expression_model, load_models  # noqa: E402

STATIC = HERE / "static"
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css"}
MAX_FRAME_BYTES = 4 * 1024 * 1024


class SessionPool:
    """One Session per authenticated user, sharing the loaded models.

    The user name comes from the X-Remote-User header, which only a trusted reverse
    proxy may set (Caddy overwrites it with the basic-auth user). Without the proxy
    every request falls back to one local session.
    """

    # Without a login (public demo), each browser tab sends a random X-Session-Id, so visitors
    # never share a session. Idle sessions are dropped when the pool is full.
    IDLE_SECONDS = 300

    def __init__(self, factory, max_sessions: int = 12) -> None:
        self.factory = factory
        self.max_sessions = max_sessions
        self.sessions: dict[str, tuple[Session, threading.Lock]] = {}
        self.last_used: dict[str, float] = {}
        self.guard = threading.Lock()

    @staticmethod
    def key_for(user: str | None, client_id: str | None) -> str:
        if user:
            return user
        if client_id and 8 <= len(client_id) <= 64 and all(c.isalnum() or c == "-" for c in client_id):
            return "anon:" + client_id
        return "local"

    def get(self, user: str | None, client_id: str | None = None, now: float | None = None) -> tuple[Session, threading.Lock] | None:
        key = self.key_for(user, client_id)
        now = time.time() if now is None else now
        with self.guard:
            if key not in self.sessions:
                if len(self.sessions) >= self.max_sessions:
                    idle = [k for k, t in self.last_used.items() if now - t > self.IDLE_SECONDS]
                    for k in sorted(idle, key=self.last_used.get)[: len(self.sessions) - self.max_sessions + 1]:
                        self.sessions.pop(k, None)
                        self.last_used.pop(k, None)
                if len(self.sessions) >= self.max_sessions:
                    return None
                self.sessions[key] = (self.factory(), threading.Lock())
            self.last_used[key] = now
            return self.sessions[key]


def make_handler(default_session: Session, default_lock: threading.Lock, pool: SessionPool | None = None):
    class Handler(BaseHTTPRequestHandler):
        def _session(self) -> tuple[Session, threading.Lock] | None:
            if pool is None:
                return default_session, default_lock
            return pool.get(self.headers.get("X-Remote-User"), self.headers.get("X-Session-Id"))

        def _json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _track_param(self, query: dict) -> int | None:
            try:
                return int(query["track"][0])
            except (KeyError, ValueError):
                return None

        def do_GET(self) -> None:
            got = self._session()
            if got is None:
                self._json(503, {"error": "too many sessions"})
                return
            session, lock = got
            url = urlparse(self.path)
            if url.path == "/api/status":
                with lock:
                    available = session.available()
                    payload = {
                        "detector_ready": session.detector is not None,
                        "load_errors": session.load_errors,
                        "configurations": [
                            {**asdict(c), "available": available[c.id] is None, "unavailable_reason": available[c.id]}
                            for c in CONFIGURATIONS
                        ],
                        "expressions": EXPRESSIONS,
                        "exp012_note": EXP012_NOTE,
                        "reid": session.reid_status(),
                        "epoch": session.epoch,
                        "tracking": {
                            "max_missed_frames": session.tracker.max_missed,
                            "min_hits": session.tracker.min_hits,
                            "iou_threshold": session.tracker.iou_threshold,
                            "max_faces_analyzed": MAX_FACES_ANALYZED,
                        },
                    }
                self._json(200, payload)
                return
            if url.path == "/api/summary":
                track = self._track_param(parse_qs(url.query))
                with lock:
                    payload = session.summary_payload(track)
                self._json(200, payload)
                return
            if url.path == "/api/history":
                track = self._track_param(parse_qs(url.query))
                with lock:
                    points = session.history.get(track) if track is not None else []
                self._json(200, {"track": track, "points": points})
                return
            name = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
            path = (STATIC / name).resolve()
            if STATIC not in path.parents or not path.is_file():
                self.send_error(404)
                return
            body = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPES.get(path.suffix, "application/octet-stream"))
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            got = self._session()
            if got is None:
                self._json(503, {"error": "too many sessions"})
                return
            session, lock = got
            url = urlparse(self.path)
            query = parse_qs(url.query)
            if url.path == "/api/reset":
                with lock:
                    session.reset()
                    epoch = session.epoch
                self._json(200, {"ok": True, "epoch": epoch})
                return
            if url.path == "/api/history/clear":
                with lock:
                    session.history.clear(self._track_param(query))
                self._json(200, {"ok": True})
                return
            if url.path != "/api/frame":
                self._json(404, {"error": "not found"})
                return
            if session.detector is None:
                self._json(503, {"error": "Face detection is unavailable: " + session.load_errors.get("detector", "")})
                return
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_FRAME_BYTES:
                self._json(400, {"error": "missing or oversized frame"})
                return
            frame = cv2.imdecode(np.frombuffer(self.rfile.read(length), np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                self._json(400, {"error": "could not decode frame"})
                return
            selected = self._track_param(query)
            try:
                epoch = int(query["epoch"][0]) if "epoch" in query else None
                t = float(query["t"][0]) if "t" in query else None
                if t is not None and not (math.isfinite(t) and t >= 0):
                    raise ValueError
            except ValueError:
                self._json(400, {"error": "invalid epoch or time"})
                return
            try:
                with lock:
                    refused = session.check_frame(epoch, t)
                    if refused:
                        self._json(409, {"error": refused, "epoch": session.epoch})
                        return
                    result = session.process(frame, now=t)
                    result["epoch"] = session.epoch
                    result["summary"] = session.summary_payload(selected)
                    if selected is not None:
                        result["history"] = {"track": selected, "points": session.history.get(selected)}
            except Exception as exc:  # noqa: BLE001 -- keep serving; the page shows the message
                self._json(500, {"error": str(exc)})
                return
            self._json(200, result)

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            pass

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--host", default="127.0.0.1",
                        help="bind address; use 0.0.0.0 only inside a container published on loopback")
    parser.add_argument("--no-reid", action="store_true", help="disable re-identification of returning faces")
    parser.add_argument("--per-user", action="store_true",
                        help="one session per X-Remote-User (set by the authenticating reverse proxy)")
    args = parser.parse_args()

    print("Loading models (first run may take a minute)...")
    detector, hsemotion, classifier, errors = load_models()
    expression_model, err = load_expression_model()
    if err:
        errors["inclusive"] = err
    for name, err in errors.items():
        print(f"  {name} unavailable: {err}")
    def factory() -> Session:
        return Session(detector, hsemotion, classifier, errors, reid_enabled=not args.no_reid,
                       expression_model=expression_model)

    pool = SessionPool(factory) if args.per_user else None
    server = ThreadingHTTPServer((args.host, args.port), make_handler(factory(), threading.Lock(), pool))
    print(f"Re-identification: {'off' if args.no_reid else 'on'}; sessions: {'per user' if args.per_user else 'shared'}")
    print(f"Expression Monitor running at http://localhost:{args.port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
