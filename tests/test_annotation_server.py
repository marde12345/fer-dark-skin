import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "annotation_server"))
import server  # noqa: E402


PROFILE = {"name": "Uji Coba", "whatsapp": "081234567890", "age": "25-34", "familiar": "Kadang", "consent": True}
PAYOUT = {"method": "Bank", "bank": "BCA", "account": "1234567890", "holder": "Uji Coba"}


@pytest.fixture()
def api(tmp_path):
    (tmp_path / "crops").mkdir()
    for c in ("R001", "R002"):
        (tmp_path / "crops" / f"{c}.jpg").write_bytes(b"jpeg-" + c.encode())
    (tmp_path / "assignment.csv").write_text("annotator_id,position,batch_id,case_id,set\n"
                                             "A1,1,B00,R001,pilot\nA1,2,B01,R002,single\nA2,1,B00,R001,pilot\n")
    store = server.Store(tmp_path, tmp_path / "labels.sqlite")
    pins = {u: server.set_pin(tmp_path / "labels.sqlite", u, "annotator") for u in ("A1", "A2")}
    pins["admin"] = server.set_pin(tmp_path / "labels.sqlite", "admin", "admin")
    for u in ("A1", "A2"):
        store.save_person(u, {"profile": dict(PROFILE), "payout": dict(PAYOUT)})
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(store))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    cookies = {}

    def raw(path, body=None, cookie=""):
        headers = {"Content-Type": "application/json"} if body is not None else {}
        if cookie:
            headers["Cookie"] = f"annot_session={cookie}"
        req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers=headers)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read(), r.headers.get("Set-Cookie", "")
        except urllib.error.HTTPError as e:
            return e.code, e.read(), ""

    def call(path, user=None, body=None):
        if user and user not in cookies and user in pins:
            code, _, sc = raw("/api/login", {"user": user, "pin": pins[user]})
            assert code == 200
            cookies[user] = sc.split(";")[0].split("=", 1)[1]
        code, data, _ = raw(path, body, cookies.get(user, "") if user else "")
        return code, data

    call.raw, call.pins = raw, pins
    yield call, store
    httpd.shutdown()


def test_not_logged_in_gets_login_page_and_no_data(api):
    call, _ = api
    code, page = call("/")
    assert code == 200 and b"PIN" in page
    assert call("/api/session")[0] == 401
    assert call("/img/R001.jpg")[0] == 401
    assert call("/api/label", None, {"case_id": "R001", "label": "Happy"})[0] == 401


def test_wrong_pin_then_lockout_after_five(api):
    call, _ = api
    good = call.pins["A1"]
    bad = f"{(int(good) + 1) % 10**6:06d}"
    for _ in range(4):
        assert call.raw("/api/login", {"user": "A1", "pin": bad})[0] == 401
    assert call.raw("/api/login", {"user": "a1", "pin": good})[0] == 200
    for _ in range(5):
        call.raw("/api/login", {"user": "A1", "pin": bad})
    code, body, _ = call.raw("/api/login", {"user": "A1", "pin": good})
    assert code == 401 and "15 menit" in json.loads(body)["error"]


def test_logout_ends_session(api):
    call, _ = api
    _, _, sc = call.raw("/api/login", {"user": "A2", "pin": call.pins["A2"]})
    tok = sc.split(";")[0].split("=", 1)[1]
    assert "HttpOnly" in sc and "SameSite=Strict" in sc
    assert call.raw("/api/session", None, tok)[0] == 200
    call.raw("/api/logout", {}, tok)
    assert call.raw("/api/session", None, tok)[0] == 401


def test_admin_sees_progress_but_not_images(api):
    call, _ = api
    call("/api/label", "A1", {"case_id": "R001", "label": "Happy", "monk": "6"})
    call("/api/label", "A1", {"case_id": "R002", "label": "Sad"})
    prog = {p["annotator"]: p for p in json.loads(call("/api/admin/progress", "admin")[1])["progress"]}
    assert prog["A1"]["done"] == 1 and prog["A1"]["started"] == 2 and prog["A1"]["calibration_done"] == 1
    assert prog["A2"]["done"] == 0 and prog["A2"]["last_saved"] == ""
    assert call("/api/admin/progress", "A1")[0] == 404
    assert call("/img/R001.jpg", "admin")[0] == 401


def test_session_lists_only_own_cases_in_order(api):
    call, _ = api
    code, body = call("/api/session", "A1")
    data = json.loads(body)
    assert code == 200 and [c["id"] for c in data["cases"]] == ["R001", "R002"] and data["labels"] == {}
    assert [c["id"] for c in json.loads(call("/api/session", "A2")[1])["cases"]] == ["R001"]


def test_save_persists_and_counts_saves(api):
    call, store = api
    assert call("/api/label", "A1", {"case_id": "R001", "label": "Happy", "monk": "7"})[0] == 200
    assert call("/api/label", "A1", {"case_id": "R001", "label": "Neutral", "monk": "7", "note": "ok"})[0] == 200
    lab = json.loads(call("/api/session", "A1")[1])["labels"]["R001"]
    assert lab["label"] == "Neutral" and lab["monk"] == "7" and lab["note"] == "ok"
    assert store.db.execute("SELECT n_saves FROM labels").fetchone()[0] == 2
    assert store.db.execute("SELECT COUNT(*) FROM history").fetchone()[0] == 2


def test_technical_flag_clears_label_and_tone(api):
    call, _ = api
    call("/api/label", "A1", {"case_id": "R002", "label": "Sad", "monk": "5", "tech": "face_cut_off"})
    lab = json.loads(call("/api/session", "A1")[1])["labels"]["R002"]
    assert lab["tech"] == "face_cut_off" and lab["label"] == "" and lab["monk"] == ""


def test_cannot_save_or_view_unassigned_case_or_bad_values(api):
    call, _ = api
    assert call("/api/label", "A2", {"case_id": "R002", "label": "Happy"})[0] == 403  # logged in, not assigned
    assert call("/img/R002.jpg", "A2")[0] == 403
    assert call("/img/R001.jpg", "A2") == (200, b"jpeg-R001")
    assert call("/api/label", "A1", {"case_id": "R001", "label": "Joy"})[0] == 400
    assert call("/api/label", "A1", {"case_id": "R001", "monk": "11"})[0] == 400


def test_page_is_served_without_crop_metadata(api):
    call, _ = api
    code, page = call("/", "A1")
    assert code == 200 and b"Anotasi" in page
    for word in (b"pesta", b"kuali", b"Dark", b"brightness"):
        assert word not in page


def test_label_requires_profile_consent_and_payout(api):
    call, store = api
    store.db.execute("DELETE FROM people WHERE annotator='A2'")
    store.db.commit()
    assert call("/api/label", "A2", {"case_id": "R001", "label": "Happy"})[0] == 403
    assert call("/api/person", "A2", {"profile": {**PROFILE, "consent": False}})[0] == 400
    assert call("/api/person", "A2", {"profile": {**PROFILE, "whatsapp": "abc"}})[0] == 400
    assert call("/api/person", "A2", {"profile": PROFILE})[0] == 200
    assert call("/api/label", "A2", {"case_id": "R001", "label": "Happy"})[0] == 403
    assert call("/api/person", "A2", {"profile": PROFILE, "payout": {**PAYOUT, "account": "x"}})[0] == 400
    assert call("/api/person", "A2", {"payout": PAYOUT})[0] == 200
    assert call("/api/label", "A2", {"case_id": "R001", "label": "Happy"})[0] == 200
    assert json.loads(call("/api/session", "A2")[1])["profile"]["name"] == "Uji Coba"


def test_payout_validation_and_admin_only_export(api):
    call, _ = api
    assert call("/api/person", "A1", {"payout": {**PAYOUT, "bank": ""}})[0] == 400
    assert call("/api/person", "A1", {"payout": {**PAYOUT, "account": "12ab"}})[0] == 400
    assert call("/api/person", "A1", {"payout": {"method": "DANA", "account": "0812345678", "holder": "Uji"}})[0] == 200
    prog = {p["annotator"]: p for p in json.loads(call("/api/admin/progress", "admin")[1])["progress"]}
    assert prog["A1"]["payout_done"] and prog["A1"]["name"] == "Uji Coba"
    code, csvbody = call("/api/admin/people.csv", "admin")
    assert code == 200 and b"0812345678" in csvbody and b"DANA" in csvbody and b"BCA" in csvbody
    assert call("/api/admin/people.csv", "A1")[0] == 404
    assert call("/api/admin/people.csv")[0] == 401


def test_admin_sees_labels_and_images_of_one_account(api):
    call, _ = api
    call("/api/label", "A1", {"case_id": "R002", "label": "Sad", "monk": "8", "note": "x"})
    d = json.loads(call("/api/admin/labels?user=A1", "admin")[1])
    assert [(l["case_id"], l["label"], l["monk"], l["assigned"]) for l in d["labels"]] == [("R002", "Sad", "8", True)]
    assert d["profile"]["name"] == "Uji Coba"
    assert call("/api/admin/labels?user=ZZ", "admin")[0] == 404
    assert call("/api/admin/img/R002.jpg", "admin") == (200, b"jpeg-R002")
    assert call("/api/admin/labels?user=A1", "A1")[0] == 404
    assert call("/api/admin/img/R002.jpg")[0] == 401
    code, body = call("/api/admin/labels.csv", "admin")
    assert code == 200 and b"R002,Sad,8" in body


def test_whatsapp_accepts_common_formats(api):
    call, _ = api
    assert call("/api/person", "A1", {"profile": {**PROFILE, "whatsapp": "+62 812-3456-7890"}})[0] == 200
    assert json.loads(call("/api/session", "A1")[1])["profile"]["whatsapp"] == "+6281234567890"
    assert call("/api/person", "A1", {"profile": {**PROFILE, "whatsapp": "0812"}})[0] == 400


def test_no_reward_account_needs_no_payout(tmp_path):
    (tmp_path / "crops").mkdir()
    (tmp_path / "assignment.csv").write_text("annotator_id,position,batch_id,case_id,set\ndinda,1,B00,R001,pilot\n")
    db = tmp_path / "labels.sqlite"
    store = server.Store(tmp_path, db)
    server.set_pin(db, "dinda", "annotator", no_reward=True)
    store.save_person("dinda", {"profile": dict(PROFILE), "payout": dict(PAYOUT)})
    sess = store.session("dinda")
    assert sess["no_reward"] is True and sess["profile"]["name"] == "Uji Coba" and sess["payout"] is None
    assert store.progress()[0]["no_reward"] is True


def _risk_store(tmp_path, n=30):
    (tmp_path / "crops").mkdir()
    lines = ["annotator_id,position,batch_id,case_id,set"]
    for a in ("A1", "A2", "A3", "A4", "fast"):
        lines += [f"{a},{i},B01,R{i:03d},main" for i in range(1, n + 1)]
    (tmp_path / "assignment.csv").write_text("\n".join(lines) + "\n")
    (tmp_path / "case_meta.csv").write_text("case_id,brightness_group\n" + "".join(
        f"R{i:03d},{'Dark' if i % 2 else 'Dark Medium'}\n" for i in range(1, n + 1)))
    db = tmp_path / "labels.sqlite"
    store = server.Store(tmp_path, db)
    for a in ("A1", "A2", "A3", "A4", "fast"):
        server.set_pin(db, a, "annotator")
    labs = ["Happy", "Sad", "Neutral", "Angry", "Fear", "Surprise"]
    for a, step, fixed in (("A1", 12, None), ("A2", 12, None), ("A3", 12, None), ("A4", 12, None), ("fast", 1, "Neutral")):
        for i in range(1, n + 1):
            ts = f"2026-12-03T10:{(i * step) // 60:02d}:{(i * step) % 60:02d}+0700"
            store.db.execute("INSERT INTO labels VALUES (?,?,?,?,?,?,?,?,1,?)",
                             (a, f"R{i:03d}", fixed or labs[i % 6], "7", "", "", "", ts, "draft-v3"))
    store.db.commit()
    return store


def test_risk_flags_fast_same_label_low_agreement(tmp_path):
    store = _risk_store(tmp_path)
    votes = store.all_votes()
    good, bad = store.risk("A1", votes), store.risk("fast", votes)
    assert good["level"] in ("Rendah", "Sedang") and good["agreement"] == 1.0
    assert not any("cepat" in f for f in good["flags"])
    assert bad["level"] == "Tinggi"
    assert any("cepat" in f for f in bad["flags"]) and any("ekspresi hampir selalu sama" in f for f in bad["flags"])
    assert any("jarang sepakat" in f for f in bad["flags"])


def test_distribution_per_user_and_overall(tmp_path):
    store = _risk_store(tmp_path)
    d = store.distribution("fast")
    assert d["expression"] == {"Neutral": 30} and d["monk"] == {"7": 30} and d["group"] == {"Dark": 15, "Dark Medium": 15}
    o = store.overall_distribution()
    assert o["groups"] == ["Dark", "Dark Medium"] and sum(c["n"] for c in o["cells"]) == 150


def test_risk_needs_twenty_faces(api):
    call, store = api
    assert store.risk("A1", store.all_votes())["level"] == "Belum cukup data"


def test_closed_mode_blocks_annotators_but_not_admin(api, monkeypatch):
    call, _ = api
    call("/api/session", "A1")  # log A1 in while open
    monkeypatch.setattr(server, "CLOSED", True)
    code, page = call("/", "A1")
    assert code == 200 and b"sudah ditutup" in page
    assert call("/api/label", "A1", {"case_id": "R001", "label": "Happy"})[0] == 403
    assert call("/img/R001.jpg", "A1")[0] == 403
    assert call.raw("/api/login", {"user": "A2", "pin": call.pins["A2"]})[0] == 403
    assert call("/api/admin/progress", "admin")[0] == 200
    assert b"PIN" in call("/admin")[1]
