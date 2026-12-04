"""Screenshots of the iteration-2 online annotation tool for the manuscript (2026-12-04).

The crops shown are real iteration-2 crops with the eyes covered by a black bar (figures/sensor/pool/, made by
censor_eyes.py and checked by eye). All accounts, profiles and labels are example data created here (account A02 behaves like a careful annotator, A03 like a careless one, so the
admin risk column shows both cases). The server code is the deployed tools/annotation_server/ unchanged, run locally
on a temporary database. Writes figures/platform/annot_*.png.

Needs Playwright with the installed Google Chrome:
  <venv with playwright>/bin/python figures/src/make_annotation_tool_screens.py
"""

import json
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parents[2]
REPO = HERE.parents[1]
SERVER = REPO / "tools/annotation_server/server.py"
OUT = HERE / "figures/platform"
PORT = 8811
N, PILOT = 360, 47


def schematic_face(path: Path):
    im = Image.new("RGB", (240, 300), (205, 210, 214))
    d = ImageDraw.Draw(im)
    d.ellipse([40, 30, 200, 260], fill=(150, 112, 88), outline=(90, 70, 55), width=3)
    for x in (85, 155):
        d.ellipse([x - 16, 115, x + 16, 135], fill=(245, 245, 240))
        d.ellipse([x - 6, 119, x + 6, 131], fill=(40, 30, 25))
        d.line([x - 22, 100, x + 22, 98], fill=(60, 45, 35), width=5)
    d.line([120, 135, 110, 180, 128, 182], fill=(95, 70, 55), width=3)
    d.arc([88, 190, 152, 225], 20, 160, fill=(90, 40, 40), width=5)
    d.text((8, 280), "ilustrasi, bukan wajah asli", fill=(60, 60, 60))
    im.save(path, quality=92)


def build(tmp: Path):
    data, db = tmp / "data", tmp / "var" / "labels.sqlite"
    (data / "crops").mkdir(parents=True)
    db.parent.mkdir()
    pool = sorted((HERE / "figures/sensor/pool").glob("R*.jpg"))
    for i in range(1, N + 1):
        shutil.copy(pool[(i - 1) % len(pool)], data / "crops" / f"R{i:03d}.jpg")
    with open(data / "assignment.csv", "w") as f:
        f.write("annotator_id,position,batch_id,case_id,set\n")
        for a in ("A01", "A02", "A03"):
            for i in range(1, N + 1):
                f.write(f"{a},{i},{'B00' if i <= PILOT else 'B01'},R{i:03d},{'pilot' if i <= PILOT else 'main'}\n")
    groups = ["Dark"] * 190 + ["Dark Medium"] * 145 + ["Light Medium"] * 25
    with open(data / "case_meta.csv", "w") as f:
        f.write("case_id,brightness_group\n" + "".join(f"R{i:03d},{groups[i - 1]}\n" for i in range(1, N + 1)))
    env = {"ANNOT_DATA": str(data), "ANNOT_DB": str(db), "PATH": "/usr/bin:/bin"}
    pins = {}
    for u, role in (("A01", "annotator"), ("A02", "annotator"), ("A03", "annotator"), ("admin", "admin")):
        extra = ["--no-reward"] if role == "annotator" else []  # the manuscript does not report rewards
        out = subprocess.run([sys.executable, str(SERVER), "--set-pin", u, "--role", role, *extra], env=env, capture_output=True, text=True).stdout
        pins[u] = out.strip().split()[-1]
    return data, db, env, pins


def seed_labels(db: Path):
    """Example labels: A02 careful (about 9 s per face, varied), A03 careless (2 s per face, almost always Sad)."""
    con = sqlite3.connect(db)
    rnd = random.Random(7)
    labs = ["Happy", "Neutral", "Sad", "Surprise", "Angry", "Ambiguous", "Fear", "Disgust"]
    prof = {"name": "Anotator contoh", "whatsapp": "081200000000", "age": "25-34", "familiar": "Kadang"}
    for a, step, pick in (("A02", 9, lambda i: labs[rnd.randrange(8)]), ("A03", 2, lambda i: "Sad" if i % 8 else "Happy")):
        t = 1796306000  # 3 December 2026, afternoon
        for i in range(1, N + 1):
            t += step + rnd.randint(-1, 2)
            ts = time.strftime("%Y-%m-%dT%H:%M:%S+0000", time.gmtime(t))
            con.execute("INSERT INTO labels VALUES (?,?,?,?,?,?,?,?,1,?)",
                        (a, f"R{i:03d}", pick(i), str(rnd.randint(5, 9)), "", "", "", ts, "draft-v3"))
        con.execute("INSERT INTO people VALUES (?,?,?,?,?)", (a, json.dumps({**prof, "name": f"Anotator contoh {a}"}),
                    "2026-12-03T10:00:00+0000", json.dumps({"method": "DANA", "bank": "", "account": "081200000000", "holder": "Contoh"}),
                    "2026-12-03T10:00:00+0000"))
    con.commit()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    data, db, env, pins = build(tmp)
    srv = subprocess.Popen([sys.executable, str(SERVER), "--port", str(PORT)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    seed_labels(db)
    base = f"http://127.0.0.1:{PORT}"
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome")
            pg = b.new_page(viewport={"width": 960, "height": 1250})
            pg.goto(base + "/")
            pg.wait_for_timeout(500)
            pg.screenshot(path=str(OUT / "annot_1_login.png"))
            pg.fill("#u", "A01")
            pg.fill("#p", pins["A01"])
            # Secure cookies are not stored over plain http; add the session cookie by hand from the login response.
            resp = pg.request.post(base + "/api/login", data=json.dumps({"user": "A01", "pin": pins["A01"]}),
                                   headers={"Content-Type": "application/json"})
            tok = resp.headers["set-cookie"].split(";")[0].split("=", 1)[1]
            pg.context.add_cookies([{"name": "annot_session", "value": tok, "url": base}])
            pg.goto(base + "/")
            pg.wait_for_selector("#intro:not(.hidden)")
            pg.screenshot(path=str(OUT / "annot_2_kenalan.png"), full_page=True)
            pg.click("#toPerson")
            pg.fill("#p_name", "Anotator Contoh")
            pg.fill("#p_whatsapp", "081200000000")
            pg.select_option("#p_age", "25-34")
            pg.select_option("#p_familiar", "Kadang")
            pg.check("#p_consent")
            pg.screenshot(path=str(OUT / "annot_3_data_diri.png"), full_page=True)
            pg.click("#pform button.btn")
            pg.wait_for_selector("#brief:not(.hidden)")
            pg.screenshot(path=str(OUT / "annot_4_petunjuk.png"), full_page=True)
            pg.click("#start")
            pg.uncheck("#auto")
            pg.click("#labels button:has-text('Senang')")
            pg.click("#monk button:has-text('6')")
            pg.wait_for_timeout(600)
            pg.screenshot(path=str(OUT / "annot_5_anotasi.png"), full_page=True)
            resp = pg.request.post(base + "/api/login", data=json.dumps({"user": "admin", "pin": pins["admin"]}),
                                   headers={"Content-Type": "application/json"})
            tok = resp.headers["set-cookie"].split(";")[0].split("=", 1)[1]
            pg.context.clear_cookies()
            pg.context.add_cookies([{"name": "annot_session", "value": tok, "url": base}])
            pg.goto(base + "/admin")
            pg.wait_for_selector("#rows tr")
            pg.wait_for_timeout(800)
            # Screenshot only: the manuscript does not report rewards, so the reward column and texts are hidden.
            hide = """() => {
              document.querySelectorAll('#rows tr td:nth-child(6), thead th:nth-child(6)').forEach(e => e.style.display = 'none');
              document.querySelectorAll('a').forEach(a => { if (a.textContent.includes('reward')) a.textContent = 'Unduh data anotator (CSV)'; });
              document.querySelectorAll('span.muted').forEach(e => { e.textContent = e.textContent.replace('Data pribadi dan rekening bersifat rahasia', 'Data pribadi bersifat rahasia'); });
              const p = document.getElementById('d_person'); if (p) p.textContent = p.textContent.replace(/ · reward:.*$/, '');
            }"""
            pg.evaluate(hide)
            pg.screenshot(path=str(OUT / "annot_6_admin.png"), full_page=True)
            pg.click("#rows tr:has-text('A03')")
            pg.wait_for_timeout(800)
            pg.evaluate(hide)
            pg.locator("#detail").screenshot(path=str(OUT / "annot_7_admin_detail.png"))
            det = Image.open(OUT / "annot_7_admin_detail.png")  # keep the summary and the first rows only
            det.crop((0, 0, det.width, min(det.height, 1150))).save(OUT / "annot_7_admin_detail.png")
            b.close()
    finally:
        srv.terminate()
        shutil.rmtree(tmp, ignore_errors=True)
    print(sorted(p.name for p in OUT.glob("annot_*.png")))


if __name__ == "__main__":
    main()
