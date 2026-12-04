"""Tests for tools/expression_monitor: tracking, result association,
preprocessing, class mapping, history and failure handling.

Models are replaced by small stand-ins so these run without InsightFace
or HSEmotion; the real application never uses these stand-ins.
"""

from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import cv2
import joblib
import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools" / "expression_monitor"))

import configs  # noqa: E402
import engine  # noqa: E402
import server  # noqa: E402
from fer_dataset.shared.clahe import apply_strategy_b_clahe  # noqa: E402
from history import History  # noqa: E402
from tracker import Tracker  # noqa: E402

HSE_CLASSES = {0: "Anger", 1: "Contempt", 2: "Disgust", 3: "Fear", 4: "Happiness", 5: "Neutral", 6: "Sadness", 7: "Surprise"}


# ---------- stand-ins ----------

class FakeDetector:
    def __init__(self, frames_of_faces):
        self.frames = list(frames_of_faces)

    def get(self, frame):
        return self.frames.pop(0)


def face(box, embedding_value=0.0):
    return SimpleNamespace(bbox=np.array(box, dtype=float), normed_embedding=np.full(512, embedding_value, np.float32))


class FakeHSEmotion:
    """Puts all probability on Happiness for bright crops, Sadness for dark ones."""

    idx_to_class = HSE_CLASSES

    def __init__(self):
        self.inputs = []

    def predict_emotions(self, image, logits=False):
        self.inputs.append(image.copy())
        probs = np.zeros(8)
        probs[4 if image.mean() > 127 else 6] = 1.0
        return None, probs


class FakeClassifier:
    """Neutral for positive embeddings, Fear otherwise (column order of ARCFACE_LR_CLASSES)."""

    def predict_proba(self, x):
        probs = np.zeros((1, 5))
        probs[0, 2 if x.mean() > 0 else 0] = 1.0
        return probs


class Failing:
    idx_to_class = HSE_CLASSES

    def predict_emotions(self, image, logits=False):
        raise RuntimeError("model crashed")


def two_tone_frame():
    """Left half dark, right half bright, so each face's crop is distinguishable."""
    frame = np.zeros((240, 320, 3), np.uint8)
    frame[:, 160:] = 230
    return frame


def session(frames_of_faces, hsemotion=None, classifier=None, errors=None):
    return engine.Session(
        FakeDetector(frames_of_faces),
        hsemotion if hsemotion is not None else FakeHSEmotion(),
        classifier if classifier is not None else FakeClassifier(),
        errors or {},
        tracker=Tracker(min_hits=1),
    )


# ---------- tracking ----------

def test_track_id_persists_while_face_moves():
    tracker = Tracker(min_hits=1)
    ids = []
    for step in range(6):
        assigned, _ = tracker.update([[100 + 8 * step, 50, 180 + 8 * step, 140]], now=step)
        ids.append(assigned[0])
    assert len(set(ids)) == 1
    assert tracker.get(ids[0]).number == 1


def test_multiple_faces_keep_their_ids_regardless_of_detection_order():
    tracker = Tracker(min_hits=1)
    left, right = [20, 40, 90, 120], [200, 40, 270, 120]
    first, _ = tracker.update([left, right], now=0)
    swapped, _ = tracker.update([right, left], now=1)
    assert first[0] != first[1]
    assert swapped[1] == first[0] and swapped[0] == first[1]


def test_track_survives_short_gap_and_retires_after_max_missed():
    tracker = Tracker(min_hits=1, max_missed=2)
    box = [50, 50, 120, 130]
    assigned, _ = tracker.update([box], now=0)
    tid = assigned[0]
    tracker.update([], now=1)
    tracker.update([], now=2)
    back, retired = tracker.update([box], now=3)
    assert back[0] == tid and retired == []

    for t in range(4, 7):
        _, retired = tracker.update([], now=t)
    assert retired == [tid]
    assert tracker.tracks == []
    again, _ = tracker.update([box], now=8)
    assert again[0] != tid  # a returning face is a new track, never re-identified


def test_face_number_assigned_only_after_min_hits():
    tracker = Tracker(min_hits=2)
    assigned, _ = tracker.update([[10, 10, 60, 60]], now=0)
    assert tracker.get(assigned[0]).number is None
    tracker.update([[12, 10, 62, 60]], now=1)
    assert tracker.get(assigned[0]).number == 1


# ---------- inference association ----------

def test_results_are_attached_to_the_matching_track():
    left, right = face([30, 60, 110, 160], -1.0), face([200, 60, 280, 160], 1.0)
    s = session([[left, right], [right, left]])
    frame = two_tone_frame()
    first = {t["box"][0] < 0.5: t for t in s.process(frame, now=0)["tracks"]}
    second = {t["box"][0] < 0.5: t for t in s.process(frame, now=1)["tracks"]}

    for out in (first, second):
        assert top(out[True]["results"]["hse_original"]) == "Sad"
        assert top(out[False]["results"]["hse_original"]) == "Happy"
        assert top(out[True]["results"]["arc_original"]) == "Fear"
        assert top(out[False]["results"]["arc_original"]) == "Neutral"
    assert first[True]["id"] == second[True]["id"]
    assert first[False]["id"] == second[False]["id"]


def test_landmarks_are_returned_normalized_for_the_matching_track():
    f = face([30, 60, 110, 160])
    f.landmark_3d_68 = np.column_stack([np.full(68, 64.0), np.full(68, 120.0), np.zeros(68)])
    out = session([[f]]).process(two_tone_frame(), now=0)["tracks"][0]
    assert len(out["landmarks"]) == 68
    assert out["landmarks"][0] == [0.2, 0.5]


def test_faces_without_landmarks_report_none():
    out = session([[face([30, 60, 110, 160])]]).process(two_tone_frame(), now=0)["tracks"][0]
    assert out["landmarks"] is None


def top(result):
    return max(result["scores"], key=result["scores"].get)


def test_all_configurations_receive_the_same_padded_crop():
    hse = FakeHSEmotion()
    frame = np.random.default_rng(0).integers(0, 255, (240, 320, 3), dtype=np.uint8)
    s = session([[face([100, 80, 160, 150])]], hsemotion=hse)
    s.process(frame, now=0)

    expected = frame[80 - 14:150 + 14, 100 - 12:160 + 12]  # 20% of 70 = 14, 20% of 60 = 12
    original_input, clahe_input = hse.inputs  # HSEmotion receives RGB (thesis iteration 2)
    np.testing.assert_array_equal(original_input, cv2.cvtColor(expected, cv2.COLOR_BGR2RGB))
    np.testing.assert_array_equal(clahe_input, cv2.cvtColor(apply_strategy_b_clahe(expected)[0], cv2.COLOR_BGR2RGB))


def test_padded_crop_is_clipped_at_frame_edges():
    frame = np.zeros((100, 100, 3), np.uint8)
    assert engine.padded_crop(frame, [0, 0, 50, 50]).shape[:2] == (60, 60)


# ---------- class mapping ----------

def test_hsemotion_names_are_mapped_to_project_names():
    scores = configs.hsemotion_scores(HSE_CLASSES, np.arange(8) / 28)
    assert set(scores) == {"Angry", "Contempt", "Disgust", "Fear", "Happy", "Neutral", "Sad", "Surprise"}
    assert scores["Angry"] == 0 and scores["Happy"] == pytest.approx(4 / 28)


def test_arcface_column_order_matches_checkpoint_metadata():
    meta = json.loads((configs.ARCFACE_LR_PATH.with_name("arcface_lr_demo_model_metadata.json")).read_text())
    assert meta["class_order"] == configs.ARCFACE_LR_CLASSES
    model = joblib.load(configs.ARCFACE_LR_PATH)
    assert list(model.classes_) == list(range(len(configs.ARCFACE_LR_CLASSES)))
    assert model.n_features_in_ == 512


class FakeExpressionModel:
    def __init__(self):
        self.inputs = []

    def scores(self, crop):
        self.inputs.append(crop.copy())
        return {"Angry": 0.1, "Happy": 0.9}


def test_inclusive_model_gets_the_same_bgr_crop_and_reports_scores():
    model = FakeExpressionModel()
    frame = np.random.default_rng(0).integers(0, 255, (240, 320, 3), dtype=np.uint8)
    s = engine.Session(FakeDetector([[face([100, 80, 160, 150])]]), FakeHSEmotion(), FakeClassifier(), {},
                       tracker=Tracker(min_hits=1), expression_model=model)
    results = s.process(frame, now=0)["tracks"][0]["results"]
    np.testing.assert_array_equal(model.inputs[0], frame[80 - 14:150 + 14, 100 - 12:160 + 12])
    assert results["inc_expression"] == {"scores": {"Angry": 0.1, "Happy": 0.9}}


def test_missing_inclusive_model_is_reported_and_not_run():
    s = session([[face([30, 60, 110, 160])]], errors={"inclusive": "checkpoint not found"})
    assert "checkpoint not found" in s.available()["inc_expression"]
    assert "inc_expression" not in s.process(two_tone_frame(), now=0)["tracks"][0]["results"]


def test_inclusive_preprocessing_matches_the_iteration3_evaluation():
    import importlib.util
    import inclusive
    spec = importlib.util.spec_from_file_location(
        "it3", Path(__file__).resolve().parents[1] / "docs/dataset_expansion/evaluate_iteration3_2026-12-04.py")
    it3 = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(it3)
    except (SystemExit, FileNotFoundError) as exc:  # needs the restricted collected data folder
        pytest.skip(f"iteration 3 evaluation module unavailable: {exc}")
    img = np.random.default_rng(1).integers(0, 255, (90, 70, 3), dtype=np.uint8)
    np.testing.assert_array_equal(inclusive.preprocess(img), it3.preprocess(img))
    assert inclusive.FEATURE_TENSOR == it3.FEAT


def test_inclusive_checkpoint_matches_its_metadata():
    import inclusive
    path = configs.INCLUSIVE_EXPRESSION_PATH
    if not path.exists():
        pytest.skip("demo checkpoint not built")
    meta = json.loads(path.with_suffix(".json").read_text())
    head = inclusive.AdaptedHead.load(path)
    assert head.classes_ == meta["class_order"]
    assert head.theta.shape == (7, 1281)


def test_adapted_head_gives_a_probability_per_class():
    import inclusive
    head = inclusive.AdaptedHead(np.zeros((2, 4)), ["Happy", "Sad"])
    head.theta[0, 0] = 1.0
    p = head.predict_proba(np.array([[2.0, 0.0, 0.0]]))
    assert p.shape == (1, 2) and p[0, 0] > p[0, 1] and abs(p.sum() - 1) < 1e-9


# ---------- history ----------

def test_history_keeps_faces_and_configurations_apart():
    h = History(max_points=3)
    h.add(1, 0.0, {"hse_original": {"Happy": 0.9}, "arc_original": {"Happy": 0.2}})
    h.add(2, 0.0, {"hse_original": {"Happy": 0.1}})
    for t in range(1, 5):
        h.add(1, float(t), {"hse_original": {"Happy": t / 10}})

    assert [p for _, p in h.series(2, "hse_original", "Happy")] == [0.1]
    assert h.series(1, "arc_original", "Happy") == []  # old point rolled off the bounded history
    assert [t for t, _ in h.series(1, "hse_original", "Happy")] == [2.0, 3.0, 4.0]

    h.clear(1)
    assert h.get(1) == [] and len(h.get(2)) == 1


def test_retired_tracks_lose_their_history_after_the_recovery_window():
    box = [30, 60, 110, 160]
    s = session([[face(box)]] + [[] for _ in range(8)])
    s.tracker.max_missed = 2
    tid = s.process(two_tone_frame(), now=0)["tracks"][0]["id"]
    for t in range(1, 5):
        s.process(two_tone_frame(), now=t)
    assert s.history.get(tid)  # still held: the face may come back
    s.process(two_tone_frame(), now=40)
    assert s.history.get(tid) == []


# ---------- missing models and failures ----------

def test_missing_checkpoint_disables_only_arcface():
    s = session([[face([30, 60, 110, 160])]], classifier=None, errors={"arcface": "checkpoint not found"})
    s.classifier = None
    available = s.available()
    assert available["hse_original"] is None and available["hse_clahe"] is None
    assert "checkpoint not found" in available["arc_original"]
    results = s.process(two_tone_frame(), now=0)["tracks"][0]["results"]
    assert set(results) == {"hse_original", "hse_clahe"}


def test_load_models_reports_missing_checkpoint(monkeypatch, tmp_path):
    import insightface  # noqa: F401 -- patched below so no model files are loaded
    import hsemotion_onnx.facial_emotions as fe

    monkeypatch.setattr("insightface.app.FaceAnalysis", lambda **kw: SimpleNamespace(prepare=lambda **k: None))
    monkeypatch.setattr(fe, "HSEmotionRecognizer", lambda model_name: FakeHSEmotion())
    _, _, classifier, errors = engine.load_models(tmp_path / "missing.joblib")
    assert classifier is None and "not found" in errors["arcface"]
    assert "detector" not in errors and "hsemotion" not in errors


def test_unevaluated_configuration_is_never_run():
    s = session([[face([30, 60, 110, 160])]])
    assert s.available()["arc_clahe"]
    assert "arc_clahe" not in s.process(two_tone_frame(), now=0)["tracks"][0]["results"]


def test_one_failing_model_does_not_stop_the_others():
    s = session([[face([30, 60, 110, 160])]], hsemotion=Failing())
    results = s.process(two_tone_frame(), now=0)["tracks"][0]["results"]
    assert results["hse_original"] == {"error": "model crashed"}
    assert "scores" in results["arc_original"]
    assert s.history.get(1)[0]["scores"].keys() == {"arc_original"}


# ---------- HTTP API ----------

@pytest.fixture
def api():
    s = session([[face([30, 60, 110, 160])]])
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(s, threading.Lock()))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def post(url, body=b""):
    req = urllib.request.Request(url, data=body, method="POST")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def test_api_reports_configuration_availability(api):
    with urllib.request.urlopen(api + "/api/status") as r:
        data = json.load(r)
    status = {c["id"]: c["available"] for c in data["configurations"]}
    assert status == {"inc_expression": False, "hse_original": True, "hse_clahe": True, "arc_original": True, "arc_clahe": False}
    assert "61.1%" in data["exp012_note"]


def test_api_rejects_undecodable_frame_and_keeps_working(api):
    assert post(api + "/api/frame", b"not a jpeg")[0] == 400
    ok, jpeg = cv2.imencode(".jpg", two_tone_frame())
    status, data = post(api + "/api/frame?track=1", jpeg.tobytes())
    assert status == 200
    assert data["tracks"][0]["id"] == 1 and len(data["history"]["points"]) == 1


def test_api_serves_page_but_not_files_outside_static(api):
    with urllib.request.urlopen(api + "/") as r:
        assert b"Expression Monitor" in r.read()
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(api + "/../configs.py")


# ---------- returning-face recovery (ReID) ----------

from reid import DEFAULT_MARGIN, DEFAULT_THRESHOLD, Gallery  # noqa: E402


def unit(*weights):
    v = np.zeros(512, np.float32)
    v[: len(weights)] = weights
    return v / np.linalg.norm(v)


def person(box, emb):
    return SimpleNamespace(bbox=np.array(box, dtype=float), normed_embedding=emb)


LEFT, RIGHT = [30, 60, 110, 160], [200, 60, 280, 160]


def reid_session(frames_of_faces, window_s=30.0):
    s = engine.Session(FakeDetector(frames_of_faces), FakeHSEmotion(), FakeClassifier(),
                       tracker=Tracker(min_hits=1, max_missed=1), gallery=Gallery(window_s=window_s))
    return s


def run(s, n, start=0.0, step=1.0):
    return [s.process(two_tone_frame(), now=start + i * step) for i in range(n)]


def numbers(out):
    return sorted(t["number"] for t in out["tracks"])


def test_returning_face_gets_its_number_and_history_back():
    a = unit(1)
    s = reid_session([[person(LEFT, a)]] * 3 + [[]] * 3 + [[person(RIGHT, a)]])
    outs = run(s, 7)
    tid = outs[0]["tracks"][0]["id"]
    assert outs[4]["lost"][0]["number"] == 1  # held while away
    back = outs[6]
    assert back["tracks"][0]["id"] == tid and numbers(back) == [1]
    assert back["recovered"] == [1] and back["tracks"][0]["status"] == "recovered"
    assert len(s.history.get(tid)) == 4  # 3 points before leaving + 1 after returning


def test_face_returning_after_the_window_gets_a_new_number():
    a = unit(1)
    s = reid_session([[person(LEFT, a)]] * 2 + [[]] * 3 + [[person(RIGHT, a)]], window_s=2.0)
    outs = run(s, 6)
    assert outs[-1]["recovered"] == [] and numbers(outs[-1]) == [2]
    assert s.history.get(outs[0]["tracks"][0]["id"]) == []  # expired face's history is gone


def test_different_face_is_not_restored():
    s = reid_session([[person(LEFT, unit(1))]] * 2 + [[]] * 3 + [[person(RIGHT, unit(0, 1))]])
    assert numbers(run(s, 6)[-1]) == [2]


def test_ambiguous_match_between_two_lost_faces_creates_new_number():
    a, b = unit(1, 0.05), unit(1, -0.05)  # two lost faces that look almost the same
    s = reid_session([[person(LEFT, a), person(RIGHT, b)]] * 2 + [[]] * 3 + [[person([120, 60, 190, 160], unit(1))]])
    last = run(s, 6)[-1]
    assert last["recovered"] == [] and numbers(last) == [3]


def test_one_lost_face_is_never_claimed_twice():
    a = unit(1)
    s = reid_session([[person(LEFT, a)]] * 2 + [[]] * 3 + [[person(RIGHT, a), person([120, 200, 190, 300], unit(1, 0.02))]])
    last = run(s, 6)[-1]
    assert numbers(last).count(1) <= 1
    assert len(last["recovered"]) <= 1


def test_nearby_visible_people_keep_their_numbers_when_appearances_swap():
    a, b = unit(1), unit(0, 1)
    s = reid_session([[person(LEFT, a), person(RIGHT, b)], [person(LEFT, b), person(RIGHT, a)]])
    first, second = run(s, 2)
    ids = lambda out: {t["box"][0] < 0.5: (t["id"], t["number"]) for t in out["tracks"]}
    assert ids(first) == ids(second)  # IoU tracking wins; appearance never reassigns active faces


def test_recovery_is_on_by_default_and_has_no_page_toggle():
    a = unit(1)
    s = session([[person(LEFT, a)]] * 2 + [[]] * 8 + [[person(RIGHT, a)]])
    assert numbers(run(s, 11)[-1]) == [1]
    assert s.reid_enabled and not hasattr(s, "set_reid")
    page = (REPO_ROOT / "tools" / "expression_monitor" / "static" / "index.html").read_text()
    # the only checkboxes are the two landmark display toggles
    assert page.count('type="checkbox"') == 2 and page.count('id="show-landmarks') == 2 and "reid-toggle" not in page


def test_server_can_disable_recovery_and_keeps_no_embeddings():
    a = unit(1)
    s = session([[person(LEFT, a)]] * 2 + [[]] * 8 + [[person(RIGHT, a)]])
    s.reid_enabled = False
    outs = run(s, 11)
    assert numbers(outs[-1]) == [2]
    assert s.gallery.entries == {} and s.reid_status()["enabled"] is False


def test_session_pool_separates_users():
    pool = server.SessionPool(lambda: session([[]]), max_sessions=2)
    a, b = pool.get("alice"), pool.get("bob")
    assert a[0] is not b[0] and pool.get("alice")[0] is a[0]
    assert pool.get("carol") is None


def test_anonymous_tabs_get_separate_sessions_and_logins_win():
    pool = server.SessionPool(lambda: session([[]]), max_sessions=4)
    t1, t2 = pool.get(None, "tab-aaaaaaaa"), pool.get(None, "tab-bbbbbbbb")
    assert t1[0] is not t2[0] and pool.get(None, "tab-aaaaaaaa")[0] is t1[0]
    assert pool.get("alice", "tab-aaaaaaaa")[0] is not t1[0]  # a login is keyed by user, not tab
    assert server.SessionPool.key_for(None, "bad id!") == "local"


def test_idle_anonymous_sessions_make_room_when_full():
    pool = server.SessionPool(lambda: session([[]]), max_sessions=2)
    pool.get(None, "tab-aaaaaaaa", now=0)
    pool.get(None, "tab-bbbbbbbb", now=250)
    assert pool.get(None, "tab-cccccccc", now=290) is None  # nobody idle long enough yet
    assert pool.get(None, "tab-cccccccc", now=400) is not None  # tab-a idle > 300 s is dropped
    assert "anon:tab-bbbbbbbb" in pool.sessions and "anon:tab-aaaaaaaa" not in pool.sessions


def test_ending_a_session_clears_pictures_and_embeddings():
    a = unit(1)
    s = reid_session([[person(LEFT, a)]] * 2 + [[]] * 3 + [[person(LEFT, a)]])
    outs = run(s, 5)
    assert outs[1]["tracks"][0]["thumbnail"].startswith("data:image/jpeg")
    held_id = outs[-1]["lost"][0]["id"]
    epoch = s.epoch
    s.reset()
    assert s.gallery.entries == {} and s.history.get(held_id) == [] and s.tracker.tracks == []
    assert s.epoch == epoch + 1


# ---------- video time, seeking and sessions ----------

def test_video_time_drives_history_and_durations():
    s = session([[face(LEFT)]] * 3)
    for t in (12.0, 12.4, 12.8):
        out = s.process(two_tone_frame(), now=t)
    tid = out["tracks"][0]["id"]
    assert [p["t"] for p in s.history.get(tid)] == [12.0, 12.4, 12.8]
    assert out["time"] == 12.8 and out["tracks"][0]["tracked_seconds"] == 0.8


def test_tracking_persists_across_consecutive_video_frames():
    s = session([[face([30 + 4 * i, 60, 110 + 4 * i, 160])] for i in range(10)])
    ids = {s.process(two_tone_frame(), now=i * 0.4)["tracks"][0]["id"] for i in range(10)}
    assert len(ids) == 1


def test_recovery_window_is_measured_in_video_time():
    a = unit(1)
    # leaves after t=1, back at t=29 (inside 30 s of video time) -> same number
    s = session([[person(LEFT, a)]] * 2 + [[]] * 3 + [[person(RIGHT, a)]])
    for t in (0, 1, 2, 3, 4):
        s.process(two_tone_frame(), now=t)
    assert numbers(s.process(two_tone_frame(), now=29)) == [1]
    # same, but back at t=40 -> new number
    s = session([[person(LEFT, a)]] * 2 + [[]] * 3 + [[person(RIGHT, a)]])
    for t in (0, 1, 2, 3, 4):
        s.process(two_tone_frame(), now=t)
    out = s.process(two_tone_frame(), now=40)
    returning = next(t for t in out["tracks"] if t["visible"])
    assert out["recovered"] == [] and returning["number"] == 2


def test_seeking_resets_so_faces_are_not_linked_across_parts_of_the_video():
    a = unit(1)
    s = session([[person(LEFT, a)]] * 2 + [[person(RIGHT, a)]] * 2)
    s.process(two_tone_frame(), now=100)
    s.process(two_tone_frame(), now=100.4)
    s.reset()  # the page calls /api/reset when the user seeks
    s.process(two_tone_frame(), now=5)
    out = s.process(two_tone_frame(), now=5.4)
    assert numbers(out) == [1] and out["recovered"] == []
    assert len(s.history.get(out["tracks"][0]["id"])) == 2  # nothing from before the seek


def test_frames_from_an_earlier_session_or_repeated_times_are_refused():
    s = session([])
    assert s.check_frame(s.epoch, 1.0) is None
    s.last_time = 1.0
    assert s.check_frame(s.epoch, 1.0) and s.check_frame(s.epoch, 0.5)  # same or earlier video frame
    old = s.epoch
    s.reset()
    assert s.check_frame(old, None) and s.check_frame(s.epoch, 0.5) is None


def test_gallery_is_bounded():
    g = Gallery(max_lost=2)
    for i in range(5):
        g.observe(i, i, 0.0, float(i), [0, 0, 1, 1], unit(1), lambda: None)
    g.mark_lost(range(5))
    assert sorted(g.entries) == [3, 4]  # oldest lost faces dropped first


def test_default_threshold_and_margin_match_the_calibration():
    calib = json.loads((REPO_ROOT / "tools" / "expression_monitor" / "reid_calibration.json").read_text())
    row = next(r for r in calib["rule_simulation"] if r["threshold"] == DEFAULT_THRESHOLD and r["margin"] == DEFAULT_MARGIN)
    assert calib["sampling"]["frame_width"] == 640  # the width the page sends (app.js CAPTURE_WIDTH)
    assert row["wrong_rate"] < 0.01  # an upper bound: chains of one person split in two also count as wrong
    assert DEFAULT_THRESHOLD >= calib["impostor_quantiles"]["99.9"]


# ---------- duplicate face numbers ----------

def test_flickering_detection_does_not_get_a_face_number():
    s = engine.Session(FakeDetector([[face(LEFT)], [face(LEFT)], [], [], []]),
                       FakeHSEmotion(), FakeClassifier())  # default min_hits
    outs = [s.process(two_tone_frame(), now=t * 0.4) for t in range(5)]
    assert all(o["tracks"] == [] for o in outs[:2])  # two sightings are not enough
    assert s.tracker.numbers_issued == 0


def test_face_numbers_are_never_shared(monkeypatch):
    rng = np.random.default_rng(7)
    people = [unit(*rng.normal(size=8)) for _ in range(6)]
    slots = [[30 + 90 * k, 60, 100 + 90 * k, 150] for k in range(3)]
    frames = []
    for step in range(200):
        present = rng.choice(6, size=rng.integers(0, 4), replace=False)
        frames.append([person(slots[i], people[p] + rng.normal(scale=0.01, size=512).astype(np.float32))
                       for i, p in enumerate(present[:3])])
    s = engine.Session(FakeDetector(frames), FakeHSEmotion(), FakeClassifier())
    for step in range(200):
        out = s.process(np.zeros((240, 400, 3), np.uint8), now=step * 0.4)
        shown = [t["number"] for t in out["tracks"]] + [f["number"] for f in out["lost"]]
        assert len(shown) == len(set(shown))


def test_two_people_returning_together_get_their_own_numbers_back():
    a, b = unit(1), unit(0, 1)
    s = reid_session([[person(LEFT, a), person(RIGHT, b)]] * 2 + [[]] * 3
                     + [[person(RIGHT, a), person(LEFT, b)]])  # back on swapped sides
    outs = run(s, 6)
    first = {t["number"]: t["id"] for t in outs[1]["tracks"]}
    back = {t["box"][0] < 0.5: t for t in outs[-1]["tracks"]}
    assert sorted(outs[-1]["recovered"]) == [1, 2]
    assert back[False]["id"] == first[1] and back[True]["id"] == first[2]  # a is now on the right


def test_similar_looking_people_are_not_merged():
    twin_a, twin_b = unit(1, 0.1), unit(1, -0.1)  # similarity 0.98
    s = reid_session([[person(LEFT, twin_a), person(RIGHT, twin_b)]] * 2 + [[]] * 3
                     + [[person([120, 60, 190, 160], twin_a)]])
    last = run(s, 6)[-1]
    assert last["recovered"] == [] and numbers(last) == [3]  # ambiguous -> new number, never a guess


def test_same_person_keeps_number_over_repeated_returns():
    a = unit(1)
    frames = []
    for _ in range(3):
        frames += [[person(LEFT, a)]] * 2 + [[]] * 3 + [[person(RIGHT, a)]] * 2 + [[]] * 3
    s = reid_session(frames)
    outs = run(s, len(frames), step=2.0)  # each absence lasts 6-8 s
    assert {t["number"] for o in outs for t in o["tracks"]} == {1}


# ---------- expression summary ----------

from summary import Summary  # noqa: E402


def test_summary_counts_each_second_once_with_the_latest_prediction():
    s = Summary()
    for t in (0.0, 0.2, 0.4, 0.9):
        s.observe(1, "hse_original", t, "Sad")
    s.observe(1, "hse_original", 0.95, "Happy")  # latest in second 0
    for t in (1.1, 1.5):
        s.observe(1, "hse_original", t, "Happy")
    face = s.face(1)["hse_original"]
    assert face["counts"] == {"Happy": 2} and face["samples"] == 2


def test_summary_keeps_models_and_faces_apart_and_skips_gaps():
    s = Summary()
    s.observe(1, "hse_original", 0.0, "Sad")
    s.observe(1, "arc_original", 0.0, "Neutral")
    s.observe(2, "hse_original", 0.5, "Happy")
    s.observe(1, "hse_original", 5.0, "Sad")   # seconds 1-4 had no reading: not counted, not filled
    s.observe(1, "hse_original", 6.0, "Happy")
    overall = s.overall()
    assert overall["hse_original"]["counts"] == {"Sad": 2, "Happy": 2}
    assert overall["arc_original"]["counts"] == {"Neutral": 1}
    face1 = s.face(1)["hse_original"]
    assert face1["samples"] == 3 and face1["changes"] == 1
    assert face1["segments"] == [[0.0, 1.0, "Sad"], [5.0, 6.0, "Sad"], [6.0, 7.0, "Happy"]]
    assert s.face(2)["hse_original"]["counts"] == {"Happy": 1}


def test_session_summary_uses_real_predictions_and_excludes_failures():
    s = session([[face(LEFT, -1.0), face(RIGHT, 1.0)]] * 4, hsemotion=Failing())
    for t in range(4):
        s.process(two_tone_frame(), now=float(t))
    payload = s.summary_payload(1)
    assert "hse_original" not in payload["overall"]  # failed model contributes nothing
    assert payload["overall"]["arc_original"]["counts"] == {"Fear": 4, "Neutral": 4}
    assert payload["face_ids"] == 2 and payload["session_seconds"] == 3.0
    assert payload["face"]["configs"]["arc_original"]["samples"] == 4


def test_session_length_includes_seconds_without_faces():
    s = session([[]] * 2 + [[face(LEFT)]] * 3 + [[]])
    for t in (0.0, 1.0, 2.0, 3.0, 4.0, 9.0):
        s.process(two_tone_frame(), now=t)
    assert s.summary_payload(None)["session_seconds"] == 9.0


def test_session_end_and_seek_clear_the_summary():
    s = session([[face(LEFT)]] * 3)
    s.process(two_tone_frame(), now=0.0)
    s.process(two_tone_frame(), now=1.0)
    assert s.summary_payload(None)["overall"]
    s.reset()
    payload = s.summary_payload(None)
    assert payload["overall"] == {} and payload["face_ids"] == 0 and payload["session_seconds"] == 0.0


def test_summary_endpoint(api):
    ok, jpeg = cv2.imencode(".jpg", two_tone_frame())
    status, data = post(api + "/api/frame?track=1", jpeg.tobytes())
    assert status == 200 and data["summary"]["face"]["track"] == 1
    with urllib.request.urlopen(api + "/api/summary?track=1") as r:
        assert json.load(r)["face"]["configs"]["hse_original"]["samples"] == 1


def test_lost_box_keeps_its_size_and_settles():
    tracker = Tracker(min_hits=1, max_missed=10)
    for step in range(4):  # moving right and growing
        tracker.update([[100 + 10 * step, 50, 160 + 20 * step, 120 + 10 * step]], now=step)
    track = tracker.tracks[0]
    size = track.box[2:] - track.box[:2]
    for step in range(4, 12):
        tracker.update([], now=step)
    assert np.allclose(track.box[2:] - track.box[:2], size)  # no ballooning while lost
    assert np.abs(track.velocity).max() < 0.1  # comes to rest instead of drifting off
