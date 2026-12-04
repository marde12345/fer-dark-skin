"""Online FER annotation server with auto-save (expression, Monk skin tone, technical flag), 2026-12-03.

Standard library only. Login is username plus a 6-digit PIN (PBKDF2 hashes in users.json next to the database);
5 wrong PINs lock that username for 15 minutes. A session cookie (HttpOnly, Secure, SameSite=Strict) follows.
Each annotator sees only the crops assigned to them in the assignment file; the admin role sees progress only.
Before labelling, an annotator fills a short profile with consent; payout details for the reward can be filled any
time. Both are stored server-side and readable only by the admin (progress page and CSV export). Every change is saved at once into SQLite;
the history table keeps every save for audit. Nothing about crop identity, group or source is sent to the browser.

Environment:
  ANNOT_DATA  folder with crops/Rxxx.jpg and the assignment file (read-only is fine)
  ANNOT_ASSIGN  assignment file name inside ANNOT_DATA (default assignment.csv)
  ANNOT_CLOSED  "1" closes annotation: non-admin accounts cannot log in or save and see a closed notice
  ANNOT_DB    SQLite file (its folder must be writable; users.json lives in the same folder)
Set a PIN: python tools/annotation_server/server.py --set-pin A01 [--role admin|tester] [--no-reward]
Optional case_meta.csv in ANNOT_DATA (case_id, brightness_group) feeds the admin distribution view only.  (prints a new random PIN once)
Usage: python tools/annotation_server/server.py --port 8795
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import secrets
import json
import os
import re
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
LABELS = {"Angry", "Disgust", "Fear", "Happy", "Sad", "Surprise", "Neutral", "Ambiguous"}
MONK = {str(i) for i in range(1, 11)} | {"?"}
TECH = {"not_a_face", "face_cut_off", "too_blurred_or_small", "too_dark_or_bright", "other_technical"}
CONF = {"High", "Medium", "Low"}
CASE_RE = re.compile(r"^R\d{3}$")
PROTOCOL = "draft-v3"
CLOSED = os.environ.get("ANNOT_CLOSED") == "1"
MAX_FAILS, LOCK_SECONDS, SESSION_SECONDS = 5, 900, 14 * 24 * 3600
AGES = {"18-24", "25-34", "35-44", "45-54", "55+"}
GENDERS = {"Perempuan", "Laki-laki", "Tidak menjawab"}
FAMILIAR = {"Sering", "Kadang", "Jarang atau tidak pernah"}
METHODS = {"Bank", "GoPay", "OVO", "DANA", "ShopeePay"}


def clean_profile(d: dict) -> dict:
    p = {k: str(d.get(k, "")).strip()[:200] for k in
         ("name", "whatsapp", "email", "age", "gender", "origin", "occupation", "familiar")}
    p["whatsapp"] = re.sub(r"[\s().-]", "", p["whatsapp"])
    if len(p["name"]) < 2 or not re.fullmatch(r"\+?\d{9,15}", p["whatsapp"]):
        raise ValueError("nama dan nomor WhatsApp wajib diisi dengan benar")
    if p["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", p["email"]):
        raise ValueError("format email salah")
    if p["age"] not in AGES or p["familiar"] not in FAMILIAR or (p["gender"] and p["gender"] not in GENDERS):
        raise ValueError("pilihan tidak valid")
    if d.get("consent") is not True:
        raise ValueError("persetujuan wajib dicentang")
    return p


def clean_payout(d: dict) -> dict:
    p = {k: str(d.get(k, "")).strip()[:100] for k in ("method", "bank", "account", "holder")}
    if p["method"] not in METHODS or len(p["holder"]) < 2 or not re.fullmatch(r"[\d -]{6,30}", p["account"]):
        raise ValueError("data transfer belum lengkap atau nomor tidak valid")
    if p["method"] == "Bank" and len(p["bank"]) < 2:
        raise ValueError("nama bank wajib diisi")
    if p["method"] != "Bank":
        p["bank"] = ""
    return p


def pin_hash(pin: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 200_000).hex()


def set_pin(db_path: Path, user: str, role: str, no_reward: bool = False) -> str:
    path = db_path.parent / "users.json"
    users = json.loads(path.read_text()) if path.exists() else {}
    pin, salt = f"{secrets.randbelow(10**6):06d}", secrets.token_hex(16)
    users[user] = {"salt": salt, "hash": pin_hash(pin, salt), "role": role, "no_reward": no_reward}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(users, indent=1))
    os.replace(tmp, path)
    return pin


class Store:
    def __init__(self, data_dir: Path, db_path: Path):
        self.data_dir = data_dir
        self.assign: dict[str, list[dict]] = {}
        for r in csv.DictReader(open(data_dir / os.environ.get("ANNOT_ASSIGN", "assignment.csv"))):
            self.assign.setdefault(r["annotator_id"], []).append({"id": r["case_id"], "batch": r["batch_id"],
                                                                   "pos": int(r["position"])})
        for a in self.assign:
            self.assign[a].sort(key=lambda c: c["pos"])
        self.allowed = {a: {c["id"] for c in cs} for a, cs in self.assign.items()}
        meta = data_dir / "case_meta.csv"
        self.group = {r["case_id"]: r["brightness_group"] for r in csv.DictReader(open(meta))} if meta.exists() else {}
        self.lock = threading.Lock()
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS labels (annotator TEXT, case_id TEXT, expression_label TEXT,
            monk_tone TEXT, technical_flag TEXT, confidence TEXT, note TEXT, updated_at TEXT, n_saves INTEGER,
            protocol_version TEXT, PRIMARY KEY (annotator, case_id))""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS history (annotator TEXT, case_id TEXT, payload TEXT, saved_at TEXT)""")
        self.db.execute("CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user TEXT, expires REAL)")
        self.db.execute("""CREATE TABLE IF NOT EXISTS people (annotator TEXT PRIMARY KEY, profile TEXT, consent_at TEXT,
            payout TEXT, payout_at TEXT)""")
        self.users_path = db_path.parent / "users.json"
        self.fails: dict[str, tuple[int, float]] = {}
        self.db.commit()

    def users(self) -> dict:
        return json.loads(self.users_path.read_text()) if self.users_path.exists() else {}

    def login(self, user: str, pin: str) -> tuple[str, str]:
        """Usernames are case-insensitive. Returns (session token, role)."""
        now = time.time()
        users = self.users()
        user = next((k for k in users if k.lower() == user.lower()), user.lower())
        with self.lock:
            n, until = self.fails.get(user, (0, 0.0))
            if until > now:
                raise PermissionError("locked")
            u = users.get(user)
            ok = bool(u) and re.fullmatch(r"\d{6}", pin or "") is not None and \
                hmac.compare_digest(pin_hash(pin, u["salt"]), u["hash"])
            if not ok:
                n += 1
                self.fails[user] = (0, now + LOCK_SECONDS) if n >= MAX_FAILS else (n, 0.0)
                raise PermissionError("wrong")
            self.fails.pop(user, None)
            token = secrets.token_urlsafe(32)
            self.db.execute("DELETE FROM sessions WHERE expires < ?", (now,))
            self.db.execute("INSERT INTO sessions VALUES (?,?,?)", (token, user, now + SESSION_SECONDS))
            self.db.commit()
        return token, u["role"]

    def whoami(self, token: str) -> tuple[str, str] | None:
        with self.lock:
            r = self.db.execute("SELECT user FROM sessions WHERE token=? AND expires>?", (token, time.time())).fetchone()
        if not r:
            return None
        u = self.users().get(r[0])
        return (r[0], u["role"]) if u else None

    def logout(self, token: str):
        with self.lock:
            self.db.execute("DELETE FROM sessions WHERE token=?", (token,))
            self.db.commit()

    def person(self, user: str) -> dict:
        with self.lock:
            r = self.db.execute("SELECT profile, consent_at, payout, payout_at FROM people WHERE annotator=?", (user,)).fetchone()
        if not r:
            return {"profile": None, "payout": None}
        return {"profile": json.loads(r[0]) if r[0] else None, "consent_at": r[1],
                "payout": json.loads(r[2]) if r[2] else None, "payout_at": r[3]}

    def save_person(self, user: str, body: dict) -> dict:
        now = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        profile = clean_profile(body["profile"]) if "profile" in body else None
        payout = clean_payout(body["payout"]) if "payout" in body and not self.no_reward(user) else None
        with self.lock:
            self.db.execute("INSERT OR IGNORE INTO people (annotator) VALUES (?)", (user,))
            if profile is not None:
                self.db.execute("UPDATE people SET profile=?, consent_at=COALESCE(consent_at, ?) WHERE annotator=?",
                                (json.dumps(profile), now, user))
            if payout is not None:
                self.db.execute("UPDATE people SET payout=?, payout_at=? WHERE annotator=?",
                                (json.dumps(payout), now, user))
            self.db.commit()
        return {"ok": True, "saved_at": now}

    def export_people(self) -> bytes:
        import io
        users, buf = self.users(), io.StringIO()
        w = csv.writer(buf)
        cols = ["name", "whatsapp", "email", "age", "gender", "origin", "occupation", "familiar"]
        w.writerow(["annotator_id", "role", *cols, "consent_at", "done", "total", "payout_method", "bank",
                    "account", "holder", "payout_at"])
        prog = {p["annotator"]: p for p in self.progress()}
        for a in sorted(self.assign):
            d = self.person(a)
            pr, po = d["profile"] or {}, d["payout"] or {}
            w.writerow([a, users.get(a, {}).get("role", ""), *[pr.get(c, "") for c in cols], d.get("consent_at") or "",
                        prog[a]["done"], prog[a]["total"], po.get("method", ""), po.get("bank", ""),
                        po.get("account", ""), po.get("holder", ""), d.get("payout_at") or ""])
        return buf.getvalue().encode("utf-8-sig")

    def user_labels(self, user: str) -> dict:
        """All saved labels of one account (also cases no longer in its assignment), for the admin."""
        with self.lock:
            rows = self.db.execute("SELECT case_id, expression_label, monk_tone, technical_flag, note, updated_at, n_saves "
                                   "FROM labels WHERE annotator=? ORDER BY updated_at", (user,)).fetchall()
        mine = self.allowed.get(user, set())
        labels = [{"case_id": r[0], "label": r[1], "monk": r[2], "tech": r[3], "note": r[4], "updated_at": r[5],
                   "n_saves": r[6], "assigned": r[0] in mine} for r in rows]
        return {"annotator": user, "labels": labels, "distribution": self.distribution(user),
                "risk": self.risk(user, self.all_votes()), "no_reward": self.no_reward(user), **self.person(user)}

    def export_labels(self) -> bytes:
        import io
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["annotator_id", "role", "case_id", "expression_label", "monk_tone", "technical_flag", "note",
                    "updated_at", "n_saves", "in_current_assignment"])
        users = self.users()
        with self.lock:
            rows = self.db.execute("SELECT annotator, case_id, expression_label, monk_tone, technical_flag, note, "
                                   "updated_at, n_saves FROM labels ORDER BY annotator, updated_at").fetchall()
        for r in rows:
            w.writerow([r[0], users.get(r[0], {}).get("role", ""), *r[1:], r[1] in self.allowed.get(r[0], set())])
        return buf.getvalue().encode("utf-8-sig")

    def no_reward(self, user: str) -> bool:
        return bool(self.users().get(user, {}).get("no_reward"))

    def _done_rows(self, user: str) -> list[tuple]:
        with self.lock:
            rows = self.db.execute("SELECT case_id, expression_label, monk_tone, technical_flag, updated_at FROM labels "
                                   "WHERE annotator=?", (user,)).fetchall()
        mine = self.allowed.get(user, set())
        return [r for r in rows if r[0] in mine and (r[3] or (r[1] and r[2]))]

    def distribution(self, user: str) -> dict:
        from collections import Counter
        rows = self._done_rows(user)
        return {"expression": dict(Counter("Technical" if r[3] else r[1] for r in rows)),
                "monk": dict(Counter(r[2] for r in rows if not r[3])),
                "group": dict(Counter(self.group.get(r[0], "?") for r in rows))}

    def risk(self, user: str, others: dict[str, dict[str, str]]) -> dict:
        """Heuristic flags for careless labelling. others maps case_id to {annotator: label} for real annotators."""
        from collections import Counter
        from datetime import datetime
        from statistics import median
        rows = self._done_rows(user)
        n = len(rows)
        if n < 20:
            return {"level": "Belum cukup data", "flags": [], "n": n}
        times = sorted(datetime.strptime(r[4], "%Y-%m-%dT%H:%M:%S%z").timestamp() for r in rows)
        gaps = [b - a for a, b in zip(times, times[1:]) if b - a < 600]
        med = median(gaps) if gaps else 0.0
        exp = Counter(r[1] for r in rows if not r[3])
        monk = Counter(r[2] for r in rows if not r[3])
        n_lab = sum(exp.values())
        tech = sum(1 for r in rows if r[3])
        agree = comp = 0
        for r in rows:
            votes = Counter(v for a, v in others.get(r[0], {}).items() if a != user and v)
            if sum(votes.values()) >= 3 and not r[3]:
                comp += 1
                agree += r[1] == votes.most_common(1)[0][0]
        flags = []
        if gaps and med < 3:
            flags.append(f"terlalu cepat: median {med:.1f} detik per wajah")
        if n_lab >= 20 and exp.most_common(1)[0][1] / n_lab > 0.8:
            flags.append(f"ekspresi hampir selalu sama ({exp.most_common(1)[0][0]} {exp.most_common(1)[0][1] / n_lab:.0%})")
        if n_lab >= 20 and monk.most_common(1)[0][1] / n_lab > 0.8:
            flags.append(f"warna kulit hampir selalu sama ({monk.most_common(1)[0][0]} {monk.most_common(1)[0][1] / n_lab:.0%})")
        if tech / n > 0.3:
            flags.append(f"terlalu banyak kegagalan teknis ({tech / n:.0%})")
        if comp >= 20 and agree / comp < 0.3:
            flags.append(f"jarang sepakat dengan mayoritas anotator lain ({agree / comp:.0%})")
        level = "Tinggi" if len(flags) >= 2 else "Sedang" if flags else "Rendah"
        return {"level": level, "flags": flags, "n": n, "median_seconds": round(med, 1),
                "agreement": round(agree / comp, 2) if comp else None, "compared": comp}

    def all_votes(self) -> dict[str, dict[str, str]]:
        users = self.users()
        real = {u for u, d in users.items() if d.get("role") == "annotator"}
        with self.lock:
            rows = self.db.execute("SELECT annotator, case_id, expression_label FROM labels WHERE technical_flag=''").fetchall()
        out: dict[str, dict[str, str]] = {}
        for a, c, lab in rows:
            if a in real and c in self.allowed.get(a, set()):
                out.setdefault(c, {})[a] = lab
        return out

    def overall_distribution(self) -> dict:
        from collections import Counter
        users = self.users()
        cnt = Counter()
        for a in self.assign:
            if users.get(a, {}).get("role") != "annotator":
                continue
            for r in self._done_rows(a):
                cnt[(self.group.get(r[0], "?"), "Technical" if r[3] else r[1])] += 1
        groups = sorted({g for g, _ in cnt})
        return {"groups": groups, "cells": [{"group": g, "label": l, "n": n} for (g, l), n in cnt.items()]}

    def progress(self) -> list[dict]:
        out = []
        users = self.users()
        votes = self.all_votes()
        risks = {a: self.risk(a, votes) for a in self.assign}
        with self.lock:
            people = {r[0]: r for r in self.db.execute("SELECT annotator, profile, payout FROM people").fetchall()}
            for a, cs in sorted(self.assign.items()):
                rows = self.db.execute("SELECT case_id, expression_label, monk_tone, technical_flag, updated_at FROM labels "
                                       "WHERE annotator=?", (a,)).fetchall()
                done = {r[0] for r in rows if r[3] or (r[1] and r[2])}
                pilot = {c["id"] for c in cs if c["batch"] == "B00"}
                pr = json.loads(people[a][1]) if a in people and people[a][1] else {}
                out.append({"annotator": a, "role": users.get(a, {}).get("role", "no PIN"), "name": pr.get("name", ""),
                            "whatsapp": pr.get("whatsapp", ""), "payout_done": bool(a in people and people[a][2]),
                            "total": len(cs), "done": len(done), "started": len(rows),
                            "calibration_done": len(done & pilot), "calibration_total": len(pilot),
                            "last_saved": max((r[4] for r in rows), default=""),
                            "no_reward": bool(users.get(a, {}).get("no_reward")), "risk": risks[a]})
        return out

    def session(self, user: str) -> dict:
        with self.lock:
            rows = self.db.execute("SELECT case_id, expression_label, monk_tone, technical_flag, confidence, note "
                                   "FROM labels WHERE annotator=?", (user,)).fetchall()
        labels = {r[0]: {"label": r[1], "monk": r[2], "tech": r[3], "conf": r[4], "note": r[5]} for r in rows}
        return {"annotator": user, "cases": [{"id": c["id"], "batch": c["batch"]} for c in self.assign[user]],
                "labels": labels, "protocol": PROTOCOL, "no_reward": self.no_reward(user), **self.person(user)}

    def save(self, user: str, body: dict) -> dict:
        cid = body.get("case_id", "")
        if cid not in self.allowed.get(user, set()):
            raise PermissionError("case not assigned")
        label, monk, tech = body.get("label", ""), body.get("monk", ""), body.get("tech", "")
        conf, note = body.get("conf", ""), str(body.get("note", ""))[:1000]
        if (label and label not in LABELS) or (monk and monk not in MONK) or (tech and tech not in TECH) or (conf and conf not in CONF):
            raise ValueError("invalid value")
        if tech:
            label, monk = "", ""
        now = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        with self.lock:
            self.db.execute("""INSERT INTO labels VALUES (?,?,?,?,?,?,?,?,1,?)
                ON CONFLICT(annotator, case_id) DO UPDATE SET expression_label=excluded.expression_label,
                monk_tone=excluded.monk_tone, technical_flag=excluded.technical_flag, confidence=excluded.confidence,
                note=excluded.note, updated_at=excluded.updated_at, n_saves=labels.n_saves+1""",
                            (user, cid, label, monk, tech, conf, note, now, PROTOCOL))
            self.db.execute("INSERT INTO history VALUES (?,?,?,?)",
                            (user, cid, json.dumps({"label": label, "monk": monk, "tech": tech, "conf": conf, "note": note}), now))
            self.db.commit()
        return {"ok": True, "saved_at": now}


def make_handler(store: Store, dev_user: str | None = None):
    class Handler(BaseHTTPRequestHandler):
        def _token(self):
            for part in self.headers.get("Cookie", "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == "annot_session":
                    return v
            return ""

        def _who(self):
            if dev_user:
                return dev_user, "admin" if dev_user not in store.assign else "annotator"
            return store.whoami(self._token()) or (None, None)

        def _user(self):
            u, role = self._who()
            return u if role in ("annotator", "tester") and u in store.assign else None

        def _send(self, code, body: bytes, ctype="application/json", cookie=None):
            self.send_response(code)
            if cookie is not None:
                self.send_header("Set-Cookie", f"annot_session={cookie}; Path=/; HttpOnly; Secure; SameSite=Strict"
                                 + ("; Max-Age=0" if not cookie else f"; Max-Age={SESSION_SECONDS}"))
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code, obj):
            self._send(code, json.dumps(obj).encode())

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/login.js":
                return self._send(200, (STATIC / "login.js").read_bytes(), "text/javascript")
            who, role = self._who()
            if CLOSED and role != "admin":
                if path == "/admin":
                    return self._send(200, (STATIC / "login.html").read_bytes(), "text/html; charset=utf-8")
                if path.startswith("/api/") or path.startswith("/img/"):
                    return self._json(403, {"error": "Anotasi sudah ditutup"})
                return self._send(200, (STATIC / "closed.html").read_bytes(), "text/html; charset=utf-8")
            if role == "admin":
                if path in ("/api/admin/people.csv", "/api/admin/labels.csv"):
                    self.send_response(200)
                    people = path.endswith("people.csv")
                    body = store.export_people() if people else store.export_labels()
                    name = "anotator_dan_reward.csv" if people else "semua_label.csv"
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Content-Disposition", f'attachment; filename="{name}"')
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    return self.wfile.write(body)
                if path == "/api/admin/labels":
                    u = parse_qs(urlparse(self.path).query).get("user", [""])[0]
                    if u not in store.assign:
                        return self._json(404, {"error": "unknown account"})
                    return self._json(200, store.user_labels(u))
                m = re.fullmatch(r"/api/admin/img/(R\d{3})\.jpg", path)
                if m:
                    f = store.data_dir / "crops" / f"{m.group(1)}.jpg"
                    if not f.exists():
                        return self._json(404, {"error": "image removed"})
                    return self._send(200, f.read_bytes(), "image/jpeg")
                if path == "/api/admin/distribution":
                    return self._json(200, store.overall_distribution())
                if path == "/api/admin/progress":
                    return self._json(200, {"admin": who, "progress": store.progress()})
                if path == "/admin.js":
                    return self._send(200, (STATIC / "admin.js").read_bytes(), "text/javascript")
                if path in ("/", "/admin"):
                    return self._send(200, (STATIC / "admin.html").read_bytes(), "text/html; charset=utf-8")
            user = self._user()
            if user is None:
                if path in ("/", "/index.html", "/login"):
                    return self._send(200, (STATIC / "login.html").read_bytes(), "text/html; charset=utf-8")
                return self._json(401, {"error": "login required"})
            if path in ("/", "/index.html"):
                return self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/app.js":
                return self._send(200, (STATIC / "app.js").read_bytes(), "text/javascript")
            if path == "/api/session":
                return self._json(200, store.session(user))
            m = re.fullmatch(r"/img/(R\d{3})\.jpg", path)
            if m:
                if m.group(1) not in store.allowed[user]:
                    return self._json(403, {"error": "not assigned"})
                return self._send(200, (store.data_dir / "crops" / f"{m.group(1)}.jpg").read_bytes(), "image/jpeg")
            return self._json(404, {"error": "not found"})

        def do_POST(self):
            path = urlparse(self.path).path
            if self.headers.get("Content-Type", "") != "application/json":
                return self._json(415, {"error": "json only"})
            n = int(self.headers.get("Content-Length", "0") or 0)
            if n <= 0 or n > 20000:
                return self._json(400, {"error": "bad body"})
            try:
                body = json.loads(self.rfile.read(n))
            except json.JSONDecodeError:
                return self._json(400, {"error": "bad json"})
            if path == "/api/login":
                if CLOSED and str(body.get("user", "")).strip().lower() != "admin":
                    return self._json(403, {"error": "Anotasi sudah ditutup. Terima kasih atas partisipasi Anda."})
                try:
                    token, role = store.login(str(body.get("user", "")).strip(), str(body.get("pin", "")))
                except PermissionError as e:
                    msg = "Terlalu banyak percobaan, coba lagi 15 menit lagi" if str(e) == "locked" else "Username atau PIN salah"
                    return self._json(401, {"error": msg})
                return self._send(200, json.dumps({"ok": True, "role": role}).encode(), cookie=token)
            if path == "/api/logout":
                store.logout(self._token())
                return self._send(200, b'{"ok": true}', cookie="")
            user = self._user()
            if CLOSED:
                return self._json(403, {"error": "Anotasi sudah ditutup"})
            if user is None:
                return self._json(401, {"error": "login required"})
            if path == "/api/person":
                try:
                    return self._json(200, store.save_person(user, body))
                except ValueError as e:
                    return self._json(400, {"error": str(e)})
            if path != "/api/label":
                return self._json(404, {"error": "not found"})
            person = store.person(user)
            if not (person["profile"] and (person["payout"] or store.no_reward(user))):
                return self._json(403, {"error": "isi data diri, data transfer, dan persetujuan dulu"})
            try:
                return self._json(200, store.save(user, body))
            except PermissionError as e:
                return self._json(403, {"error": str(e)})
            except ValueError as e:
                return self._json(400, {"error": str(e)})

        def log_message(self, *a):
            pass

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8795)
    ap.add_argument("--dev-user", default=None, help="local testing only: act as this user without logging in")
    ap.add_argument("--set-pin", default=None, help="create or reset this user's PIN, print it, and exit")
    ap.add_argument("--role", default="annotator", choices=["annotator", "admin", "tester"])
    ap.add_argument("--no-reward", action="store_true", help="account without reward: no payout form or reward text")
    a = ap.parse_args()
    if a.set_pin:
        print(f"{a.set_pin} ({a.role}) PIN: {set_pin(Path(os.environ['ANNOT_DB']), a.set_pin, a.role, a.no_reward)}")
        return
    if a.dev_user and a.host != "127.0.0.1":
        raise SystemExit("--dev-user is only allowed on 127.0.0.1")
    store = Store(Path(os.environ["ANNOT_DATA"]), Path(os.environ["ANNOT_DB"]))
    print(f"Annotation server on http://{a.host}:{a.port} for {sorted(store.assign)}")
    ThreadingHTTPServer((a.host, a.port), make_handler(store, a.dev_user)).serve_forever()


if __name__ == "__main__":
    main()
