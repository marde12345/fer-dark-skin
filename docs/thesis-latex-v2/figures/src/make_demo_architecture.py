"""Architecture of the live demonstration (Expression Monitor) in the pipeline style of the iteration figures (2026-12-04).

The examples are real: the demo engine itself (tools/expression_monitor/engine.Session, the same models as the
deployed demo) is run on 40 frames (20 s at 2 frames per second) of one research recording, and the figure shows one
processed frame with tracked boxes and labels, a face crop, the score history and the per-second summary of the face
that was tracked longest. Every real face is eye-censored with sensor_util.py. Components developed in this thesis are
drawn in the accent colour. Writes figures/platform/arsitektur_demo.pdf.
Usage: .venv/bin/python -B figures/src/make_demo_architecture.py
"""

import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Polygon  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_iteration_architecture as mia  # noqa: E402
from sensor_util import censor  # noqa: E402

REPO = mia.mmi.REPO
sys.path.insert(0, str(REPO / "tools/expression_monitor"))
import engine  # noqa: E402

OUT = HERE.parents[0] / "platform" / "arsitektur_demo.pdf"
VIDEO, START, N, STEP = REPO / "data/raw/videos/pesta_babi.mp4", 70310, 40, 12  # around the source frame of crop R518
NAMES = {"Neutral": "Netral", "Happy": "Senang", "Sad": "Sedih", "Surprise": "Terkejut", "Fear": "Takut",
         "Angry": "Marah", "Disgust": "Jijik", "Contempt": "Contempt"}
ACC, ACC_D, ACC_L, INK, GREY, MID = mia.ACC, mia.ACC_D, mia.ACC_L, mia.INK, mia.GREY, mia.MID


def run_demo():
    detector, hse, clf, errors = engine.load_models()
    model, err = engine.load_expression_model()
    if err:
        raise RuntimeError(err)
    s = engine.Session(detector, hse, clf, errors, expression_model=model, reid_enabled=True)
    cap = cv2.VideoCapture(str(VIDEO))
    best = None
    for i in range(N):
        cap.set(cv2.CAP_PROP_POS_FRAMES, START + i * STEP)
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError("cannot read the recording")
        out = s.process(frame, now=i * STEP / 25.0)
        shown = [t for t in out["tracks"] if t["visible"] and t["results"] and "inc_expression" in t["results"]]
        if best is None or len(shown) >= len(best[1]):
            best = (frame.copy(), shown)
    tid = max(list(s.history._points), key=lambda t: len(s.history.get(t)))  # the face tracked longest
    return best, s, tid


def main():
    (frame, tracks), s, tid = run_demo()
    h, w = frame.shape[:2]
    censored = censor(frame.copy(), "bar")[0]  # crops are cut from the censored frame, so every face stays censored
    shown = censored.copy()
    crop = None
    for t in tracks:
        x1, y1, x2, y2 = (np.array(t["box"]) * [w, h, w, h]).astype(int)
        sc = t["results"]["inc_expression"]["scores"]
        lab = NAMES[max(sc, key=sc.get)]
        cv2.rectangle(shown, (x1, y1), (x2, y2), (36, 123, 224), 16)
        cv2.putText(shown, f"{t['number']:02d} {lab}", (x1, max(110, y1 - 24)), cv2.FONT_HERSHEY_SIMPLEX, 4.2, (36, 123, 224), 12)
        if t["id"] == tid or crop is None:
            pad = 0.2
            px, py = int((x2 - x1) * pad), int((y2 - y1) * pad)
            c = censored[max(0, y1 - py):y2 + py, max(0, x1 - px):x2 + px]
            crop = c.copy() if c.size else None
    raw = cv2.cvtColor(mia.mmi.small(censored, 420), cv2.COLOR_BGR2RGB)
    shown = cv2.cvtColor(mia.mmi.small(shown, 420), cv2.COLOR_BGR2RGB)
    crop = cv2.cvtColor(cv2.resize(crop, (200, int(200 * crop.shape[0] / crop.shape[1]))), cv2.COLOR_BGR2RGB)
    hist = s.history.get(tid)
    times = [e["t"] for e in hist if "inc_expression" in e["scores"]]
    scores = [e["scores"]["inc_expression"] for e in hist if "inc_expression" in e["scores"]]
    top = sorted(scores[0], key=lambda k: -np.mean([x[k] for x in scores]))[:3]
    summ = s.summary_payload(tid)["face"]["configs"].get("inc_expression", {})
    counts = summ.get("counts", {}) if isinstance(summ, dict) else {}

    fig, ax = plt.subplots(figsize=(6.9, 4.6))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 66)
    ax.set_aspect("equal")
    ax.axis("off")
    top_y, tt = 49, 60.5
    # browser input
    ax.add_patch(FancyBboxPatch((2, top_y + 1.5), 8, 8, boxstyle="round,pad=0,rounding_size=1.2", fc=MID, ec="none"))
    ax.text(6, top_y + 5.5, "", fontproperties=mia.ICONS, fontsize=15, ha="center", va="center", color="white")
    mia.title(ax, 6, tt, "Kamera\natau video", False)
    mia.note(ax, 6, top_y - 1.8, "di peramban", False)
    mia.arrow(ax, (11, top_y + 5), (13.6, top_y + 5))
    mia.put(ax, raw, 14.2, top_y + 0.6, 15)
    mia.title(ax, 21.7, tt, "Frame\nJPEG", False)
    mia.note(ax, 21.7, top_y - 1.8, "diproses di memori,\ntidak disimpan", False)
    mia.arrow(ax, (29.8, top_y + 5), (32.2, top_y + 5))
    mia.put(ax, shown, 32.8, top_y + 0.6, 15)
    mia.mark(ax, 32.8, 47.8, top_y - 0.9, True)
    mia.title(ax, 40.3, tt, "Deteksi dan\npelacakan", True)
    mia.note(ax, 40.3, top_y - 1.8, "SCRFD, pelacak SORT,\nIoU minimal 0,2", True)
    mia.arrow(ax, (48.6, top_y + 5), (51.0, top_y + 5))
    ax.text(56.0, top_y + 5.2, "", fontproperties=mia.ICONS, fontsize=18, ha="center", va="center", color=ACC)
    mia.title(ax, 56.0, tt, "Wajah\nkembali", True)
    mia.note(ax, 56.0, top_y - 1.8, "ArcFace, 30 detik,\nambang 0,55", True)
    mia.arrow(ax, (61.0, top_y + 5), (63.4, top_y + 5))
    mia.put(ax, crop, 64.6, top_y + 0.4, 7.0 * min(1.0, 1.25 * crop.shape[1] / crop.shape[0]))
    mia.title(ax, 68.25, tt, "Potongan\nwajah", False)
    mia.note(ax, 68.25, top_y - 1.8, "bantalan 20%,\nmaks. 4 wajah", False)

    # model row
    mid = 23
    mia.elbow(ax, [(73.2, top_y + 5), (76.5, top_y + 5), (76.5, 42.8), (0.8, 42.8), (0.8, mid + 6.5), (2.8, mid + 6.5)])
    mia.title(ax, 3.0, mid + 15.6, "Model inklusif-ekspresi", True, size=7.4, ha="left")
    ax.text(3.0, mid + 15.0, "CLAHE dinamis, HSEmotion EfficientNet-B0", ha="left", va="top", fontsize=5.6, color=ACC_D)
    x = 3.0
    for txt, rh, d in mia.BACKBONES["hse"][1]:
        hh = 12 * rh
        wdt = mia.slab(ax, x, mid + (12 - hh) / 2, hh, d, True)
        x += wdt + 1.4
    ax.add_patch(FancyBboxPatch((x + 1.0, mid + 1.5), 9, 9, boxstyle="round,pad=0,rounding_size=0.8", fc=ACC, ec="none"))
    ax.text(x + 5.5, mid + 6.0, "Kepala\nHSEmotion\ndiadaptasi", ha="center", va="center", fontsize=5.6, color="white", weight="bold")
    mia.arrow(ax, (x - 1.0, mid + 6), (x + 0.8, mid + 6))
    mia.note(ax, 3.0, mid - 0.8, "pembanding pada demo: HSEmotion, CLAHE + HSEmotion, ArcFace + LR", False, size=5.2, ha="left")
    ox = x + 13.5
    mia.arrow(ax, (x + 10.2, mid + 6), (ox - 0.4, mid + 6))
    mia.put(ax, shown, ox, mid + 0.4, 17)
    mia.title(ax, ox + 8.5, mid + 10.4, "Tampilan: nomor wajah\ndan ekspresi", True, size=6.2)

    # bottom row: history and summary of the longest-tracked face
    bot = 2
    mia.elbow(ax, [(ox + 8.5, mid - 2.4), (ox + 8.5, 19.5), (27, 19.5), (27, 17.6)])
    gx, gy, gw, gh = 6.0, bot + 3.0, 42.0, 10.0
    ax.plot([gx, gx + gw], [gy, gy], color=GREY, lw=0.6)
    t0, t1 = min(times), max(times)
    styles = [(ACC, "-"), (INK, "--"), (GREY, ":")]
    for (col, ls), k in zip(styles, top):
        xs = [gx + (t - t0) / max(t1 - t0, 1e-6) * gw for t in times]
        ys = [gy + x[k] * gh for x in scores]
        ax.plot(xs, ys, color=col, ls=ls, lw=1.0)
        ax.text(gx + gw + 0.8, ys[-1], NAMES[k], ha="left", va="center", fontsize=5.4, color=col)
    ax.text(gx, gy - 0.6, "0 s", ha="center", va="top", fontsize=5.0, color=GREY)
    ax.text(gx + gw, gy - 0.6, f"{t1 - t0:.0f} s", ha="center", va="top", fontsize=5.0, color=GREY)
    mia.title(ax, gx + gw / 2, gy + gh + 1.4, f"Riwayat skor wajah {s.tracker.get(tid).number if s.tracker.get(tid) else ''}".strip(), True, size=6.6)
    sx = 66.0
    if counts:
        tot = sum(counts.values())
        for i, (k, v) in enumerate(sorted(counts.items(), key=lambda kv: -kv[1])[:4]):
            ax.add_patch(FancyBboxPatch((sx + 7.0, bot + 11.0 - i * 2.6), 20 * v / tot, 1.8, boxstyle="square,pad=0",
                                        fc=ACC if i == 0 else MID, ec="none"))
            ax.text(sx + 6.4, bot + 11.9 - i * 2.6, NAMES[k], ha="right", va="center", fontsize=5.4, color=INK)
            ax.text(sx + 7.6 + 20 * v / tot, bot + 11.9 - i * 2.6, f"{v} detik", ha="left", va="center", fontsize=5.0, color=GREY)
    mia.title(ax, sx + 15, bot + 14.6, "Ringkasan: satu prediksi per detik", True, size=6.6)
    mia.arrow(ax, (gx + gw + 7.0, gy + gh / 2), (sx - 0.4, gy + gh / 2))
    ax.add_patch(FancyBboxPatch((78.0, 0.6), 2.2, 1.6, boxstyle="square,pad=0", fc=ACC, ec="none"))
    ax.text(80.8, 1.4, "dikembangkan dalam tesis ini", ha="left", va="center", fontsize=5.8, color=ACC_D, weight="bold")
    fig.savefig(OUT, bbox_inches="tight")
    plt.close(fig)
    print(OUT, "track", tid, "points", len(times), "summary", dict(counts))


if __name__ == "__main__":
    main()
