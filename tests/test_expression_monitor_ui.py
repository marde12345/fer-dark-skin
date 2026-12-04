"""Browser test for the Expression Monitor page (webcam and video-file sessions).

Drives the real page in headless Chrome against the real HTTP server, with
stand-in models (see test_expression_monitor.py). Chrome's fake camera
supplies webcam frames; a small synthetic WebM file stands in for an upload.
Skipped when Google Chrome is not installed.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools" / "expression_monitor"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import engine  # noqa: E402
import server  # noqa: E402
from test_expression_monitor import FakeClassifier, FakeHSEmotion  # noqa: E402

CHROME = next(
    (p for p in ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                 shutil.which("google-chrome") or "", shutil.which("chromium") or ""] if p and Path(p).exists()),
    None,
)
pytestmark = pytest.mark.skipif(CHROME is None, reason="Google Chrome not installed")


class AlwaysOneFace:
    def get(self, frame):
        h, w = frame.shape[:2]
        return [SimpleNamespace(bbox=np.array([w * 0.3, h * 0.2, w * 0.6, h * 0.7]),
                                normed_embedding=np.full(512, 1 / np.sqrt(512), np.float32))]


class ManyFaces:
    def get(self, frame):
        h, w = frame.shape[:2]
        return [SimpleNamespace(bbox=np.array([w * (0.02 + 0.16 * (k % 6)), h * (0.1 + 0.45 * (k // 6)),
                                               w * (0.12 + 0.16 * (k % 6)), h * (0.35 + 0.45 * (k // 6))]),
                                normed_embedding=np.eye(512, dtype=np.float32)[k])
                for k in range(12)]


class RecordingSession(engine.Session):
    def __init__(self):
        super().__init__(AlwaysOneFace(), FakeHSEmotion(), FakeClassifier())
        self.times: list[tuple[int, float | None]] = []  # (epoch, video time) of each processed frame

    def process(self, frame, now=None):
        self.times.append((self.epoch, now))
        return super().process(frame, now)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def make_webm(path: Path, seconds: float = 8.0, fps: int = 10) -> None:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"VP80"), fps, (320, 240))
    for i in range(int(seconds * fps)):
        frame = np.full((240, 320, 3), 40, np.uint8)
        cv2.rectangle(frame, (100 + i % 20, 60), (200 + i % 20, 180), (200, 200, 200), -1)
        writer.write(frame)
    writer.release()


class Page:
    def __init__(self, ws):
        self.ws, self.n = ws, 0

    async def call(self, method, **params):
        self.n += 1
        my = self.n
        self.ws.write_message(json.dumps({"id": my, "method": method, "params": params}))
        while True:
            msg = json.loads(await self.ws.read_message())
            if msg.get("id") == my:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    async def js(self, expression):
        res = await self.call("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in res:
            raise RuntimeError(res["exceptionDetails"])
        return res["result"].get("value")

    async def until(self, expression, timeout=15.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if await self.js(expression):
                return
            await asyncio.sleep(0.1)
        raise AssertionError(f"timed out waiting for: {expression}")

    async def set_file(self, selector, path):
        doc = await self.call("DOM.getDocument")
        node = await self.call("DOM.querySelector", nodeId=doc["root"]["nodeId"], selector=selector)
        await self.call("DOM.setFileInputFiles", nodeId=node["nodeId"], files=[str(path)])


@pytest.fixture
def app():
    session = RecordingSession()
    port = free_port()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), server.make_handler(session, threading.Lock()))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    debug_port = free_port()
    profile = tempfile.mkdtemp()
    chrome = subprocess.Popen(
        [CHROME, "--headless=new", f"--remote-debugging-port={debug_port}", f"--user-data-dir={profile}",
         "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required",
         "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(100):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{debug_port}/json"))
                break
            except OSError:
                time.sleep(0.1)
        yield session, f"http://localhost:{port}/", next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"]
    finally:
        chrome.terminate()
        chrome.wait(10)
        httpd.shutdown()
        shutil.rmtree(profile, ignore_errors=True)


def test_webcam_and_video_sessions(app, tmp_path):
    session, url, ws_url = app
    video = tmp_path / "clip.webm"
    make_webm(video)
    not_video = tmp_path / "notes.txt"
    not_video.write_text("hello")

    async def scenario():
        from tornado.websocket import websocket_connect

        page = Page(await websocket_connect(ws_url, max_message_size=1 << 24))
        await page.call("Page.navigate", url=url)
        await page.until("document.readyState === 'complete' && document.getElementById('status-text') !== null")
        await page.until("document.getElementById('expression-select').options.length > 0")

        # 10. no recovery checkbox or toggle anywhere on the page
        assert await page.js("document.querySelectorAll('input[type=checkbox]:not([id^=show-landmarks])').length") == 0
        assert "remembers faces temporarily" in await page.js("document.querySelector('.session-note').textContent")

        # 1. webcam: starts only on request, runs, stops and clears the session
        assert session.times == []
        await page.js("document.getElementById('toggle').click()")
        await page.until("document.getElementById('status-text').textContent.startsWith('Live')")
        await page.until("document.querySelectorAll('#face-list li:not(.group)').length === 1")
        assert all(t is None for _, t in session.times)  # webcam frames use wall-clock time

        # expression summary: renders real (stand-in) predictions, per model, per scope
        await page.until("document.querySelectorAll('#summary-dist li').length > 0")
        stats = lambda: page.js("document.getElementById('summary-stats').innerText")
        assert "Faces tracked\n1" in await stats()
        assert await page.js("document.getElementById('summary-model').options.length") == 3
        await page.js("(() => { const m=document.getElementById('summary-model'); m.value='arc_original'; m.dispatchEvent(new Event('change')); })()")
        assert "Neutral" in await page.js("document.getElementById('summary-dist').innerText")
        await page.js("(() => { const m=document.getElementById('summary-model'); m.value='hse_original'; m.dispatchEvent(new Event('change')); })()")
        assert "Neutral" not in await page.js("document.getElementById('summary-dist').innerText")
        await page.js("document.getElementById('scope-face').click()")
        assert "Seconds with a reading" in await stats() and "Face 01" in await stats()
        await page.until("!document.getElementById('summary-timeline').hidden")
        await page.js("document.getElementById('scope-session').click()")

        # tracked-faces panel scrolls on its own; the preview does not move as the list grows
        top = await page.js("document.getElementById('preview').getBoundingClientRect().top")
        assert await page.js("getComputedStyle(document.getElementById('face-list')).overflowY") == "auto"
        session.detector = ManyFaces()
        await page.until("document.querySelectorAll('#face-list li:not(.group)').length >= 12")
        assert await page.js("(() => { const l = document.getElementById('face-list'); return l.scrollHeight > l.clientHeight; })()")
        assert await page.js("document.getElementById('preview').getBoundingClientRect().top") == top
        session.detector = AlwaysOneFace()
        epoch = session.epoch
        await page.js("document.getElementById('toggle').click()")
        await page.until("document.getElementById('status-text').textContent === 'Not running'")
        await asyncio.sleep(0.3)
        assert session.epoch > epoch and session.gallery.entries == {} and session.tracker.tracks == []
        count = len(session.times)
        await asyncio.sleep(1.0)
        assert len(session.times) == count  # nothing sent after stopping

        # 8. switching source ends the session; 2. a non-video file is rejected
        await page.js("document.getElementById('toggle').click()")
        await page.until("document.querySelectorAll('#face-list li:not(.group)').length === 1")
        epoch = session.epoch
        await page.js("document.getElementById('src-video').click()")
        await page.until("!document.getElementById('drop').hidden")
        await asyncio.sleep(0.3)
        assert session.epoch > epoch and session.gallery.entries == {}
        await page.set_file("#file", not_video)
        await page.until("document.getElementById('alert').textContent.includes('not a video')")

        # 2. a video file is accepted, previewed and named; 3. nothing is processed while paused
        await page.set_file("#file", video)
        await page.until("document.getElementById('status-text').textContent.startsWith('Ready')")
        assert await page.js("document.getElementById('filename').textContent") == "clip.webm"
        before = len(session.times)
        await asyncio.sleep(1.0)
        assert len(session.times) == before

        # 3./4./5. playing sends frames stamped with increasing video time, tracked as one face
        await page.js("document.getElementById('play').click()")
        await page.until("document.getElementById('video').currentTime > 2.5")
        await page.js("document.getElementById('play').click()")
        await page.until("document.getElementById('video').paused")
        await asyncio.sleep(0.5)
        played = [(e, t) for e, t in session.times[before:]]
        times = [t for _, t in played]
        assert len(times) >= 3 and all(t is not None for t in times)
        assert times == sorted(times) and len(set(times)) == len(times)  # no frame processed twice
        assert 0 <= times[0] and times[-1] <= 8.0
        assert await page.js("document.getElementById('face-list').textContent.includes('Face 01')")
        assert session.history.get(session.tracker.tracks[0].id)[-1]["t"] == times[-1]  # graph uses video time
        paused_count = len(session.times)
        await asyncio.sleep(1.0)
        assert len(session.times) == paused_count

        # 7. seeking resets tracking, references and history
        epoch = session.epoch
        await page.js("(() => { const s=document.getElementById('seek'); s.value=6; s.dispatchEvent(new Event('input')); })()")
        await page.until("document.getElementById('video').currentTime >= 5.9 && !document.getElementById('video').seeking")
        await asyncio.sleep(0.3)
        assert session.epoch > epoch and session.tracker.tracks == [] and session.gallery.entries == {}
        await page.js("document.getElementById('play').click()")
        await page.until("document.querySelectorAll('#face-list li:not(.group)').length === 1")
        after_seek = [t for e, t in session.times if e == session.epoch]
        assert after_seek and min(after_seek) >= 5.9
        assert await page.js("document.getElementById('face-list').textContent.includes('Face 01')")  # numbering restarted

        # 9. choosing another video ends the session
        epoch = session.epoch
        await page.js("document.getElementById('close-video').click()")
        await page.until("!document.getElementById('drop').hidden")
        await asyncio.sleep(0.3)
        assert session.epoch > epoch and session.gallery.entries == {} and session.history.get(1) == []

    asyncio.run(scenario())
