"""Method illustrations for Bab III (2026-12-04, second style).

Style rules of this manuscript: plain colours only (black text, white or light-grey fills), no borders or frames, images
always at their own aspect ratio (scaled or centre-cropped, never stretched), film strips for video and frames, no
"Masukan"/"Keluaran" labels; flow is shown by arrows and short step names.
Every real face is censored with sensor_util.py (black eye bar); brightness values are computed on uncensored crops.

Figures (figures/ilustrasi/):
  it1_frame.pdf        frame sampling from the source recording (every 12th frame, stop at 100)
  it1_deteksi.pdf      one sampled frame, detected boxes padded 20%, labelled crops
  it1_kelompok.pdf     one crop down to its pixels: L channel values, three statistics, weighted score, group
  it1_populasi.pdf     mosaic of the 227 labelled crops, filters, mosaic of the 135 kept crops split by group
  it2_rantai_data.pdf  iteration-2 data chain on film strips from both recordings
  arsitektur_empat_kondisi.pdf  the four model conditions side by side
Usage: .venv/bin/python -B figures/src/make_method_illustrations.py
"""

import csv
import random
import sys
from pathlib import Path

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sensor_util import censor, detect_eyes, detector, eye_band  # noqa: E402

HERE = Path(__file__).resolve().parents[2]
REPO = HERE.parents[1]
OUT = HERE / "figures/ilustrasi"
IT1 = REPO / "data/1408-1010-intermediate"
VID = REPO / "data/raw/videos"
POOL = HERE / "figures/sensor/pool"
INK, LINE, FILL, STRIP = "#111111", "#444444", "#F0F0F0", "#3A3A3A"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "text.color": INK})


def rgb(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def censored(img, crop=False):
    return censor(img.copy(), "bar", require=crop)[0]


def panel(fig, rect, title, img=None):
    """Borderless panel: a bold title above, the image shown at its own aspect ratio (never stretched)."""
    x, y, w, h = rect
    fig.text(x + w / 2, y + h + 0.02, title, ha="center", va="bottom", fontsize=8.5, weight="bold")
    ax = fig.add_axes([x, y, w, h])
    ax.axis("off")
    if img is not None:
        ax.imshow(img, aspect="equal")
    return ax


def arrow(fig, a, b):
    fig.add_artist(FancyArrowPatch(a, b, transform=fig.transFigure, arrowstyle="-|>", mutation_scale=11, color=LINE, lw=1.1))


def fit_h(img, h):
    return cv2.resize(img, (max(1, round(img.shape[1] * h / img.shape[0])), h), interpolation=cv2.INTER_AREA)


def cover(img, w, h):
    """Scale to cover w x h, then centre-crop: keeps the aspect ratio."""
    s = max(w / img.shape[1], h / img.shape[0])
    r = cv2.resize(img, (max(w, round(img.shape[1] * s)), max(h, round(img.shape[0] * s))), interpolation=cv2.INTER_AREA)
    y0, x0 = (r.shape[0] - h) // 2, (r.shape[1] - w) // 2
    return r[y0:y0 + h, x0:x0 + w]


def film_img(frames, fh=150, pad=10):
    """Film strip as one RGB image: dark band, sprocket holes, frames at their own aspect ratio."""
    fr = [fit_h(f, fh) for f in frames]
    band = fh + 2 * 34
    width = sum(f.shape[1] for f in fr) + pad * (len(fr) + 1)
    out = np.full((band, width, 3), 58, np.uint8)
    for x in range(8, width - 14, 26):
        out[8:22, x:x + 14] = 255
        out[band - 22:band - 8, x:x + 14] = 255
    x = pad
    for f in fr:
        out[34:34 + fh, x:x + f.shape[1]] = f
        x += f.shape[1] + pad
    return out


def stacked_img(frames, labels, fh=150, off=(118, 40)):
    """Frames on short film strips, stacked with an offset; labels drawn in a white box on each strip."""
    strips = [film_img([f], fh) for f in frames]
    sh, sw = strips[0].shape[:2]
    n = len(strips)
    out = np.full((sh + off[1] * (n - 1), sw + off[0] * (n - 1), 3), 255, np.uint8)
    for k, st in enumerate(strips):
        y, x = off[1] * (n - 1 - k), off[0] * k
        out[y:y + sh, x:x + sw] = st
    for k, lab in enumerate(labels):  # last, inside the part of each strip that stays visible
        y, x = off[1] * (n - 1 - k), off[0] * k
        cv2.rectangle(out, (x + 8, y + 38), (x + 8 + 11 * len(lab) + 10, y + 64), (255, 255, 255), -1)
        cv2.putText(out, lab, (x + 13, y + 58), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1, cv2.LINE_AA)
    return out


def grid_img(imgs, cols, cw, ch, gap=6, crosses=()):
    rows = (len(imgs) + cols - 1) // cols
    out = np.full((rows * ch + (rows - 1) * gap, cols * cw + (cols - 1) * gap, 3), 255, np.uint8)
    for k, im in enumerate(imgs):
        r, c = divmod(k, cols)
        y, x = r * (ch + gap), c * (cw + gap)
        out[y:y + ch, x:x + cw] = cover(im, cw, ch)
        if k in crosses:
            cv2.line(out, (x + 6, y + 6), (x + cw - 6, y + ch - 6), (0, 0, 0), 4)
            cv2.line(out, (x + cw - 6, y + 6), (x + 6, y + ch - 6), (0, 0, 0), 4)
    return out


def read_frame(video, index):
    cap = cv2.VideoCapture(str(video))
    cap.set(cv2.CAP_PROP_POS_FRAMES, index)
    ok, img = cap.read()
    if not ok:
        raise RuntimeError(f"cannot read frame {index} of {video}")
    return img


def small(img, w=480):
    return cv2.resize(img, (w, int(img.shape[0] * w / img.shape[1])))


def text_panel(fig, rect, title, body, fontsize=7.2):
    x, y, w, h = rect
    fig.add_artist(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.012", transform=fig.transFigure,
                                  fc=FILL, ec="none"))
    fig.text(x + w / 2, y + h + 0.02, title, ha="center", va="bottom", fontsize=8.5, weight="bold")
    fig.text(x + w / 2, y + h / 2, body, ha="center", va="center", fontsize=fontsize, linespacing=1.3)


# ---------------------------------------------------------------- iteration 1
def fig_frame():
    v = VID / "pesta_babi.mp4"
    start = 408  # 12 x 34: the recording opens on a black screen, so show the sampled stretch instead
    src = [rgb(small(censored(read_frame(v, start + 12 * k)))) for k in range(3)]
    grid = [rgb(small(censored(cv2.imread(str(IT1 / "frames" / f"frame_{i:06d}.jpg"))))) for i in (20, 34, 48, 66)]
    fig = plt.figure(figsize=(6.6, 1.9))
    panel(fig, (0.0, 0.05, 0.31, 0.72), "Rekaman 25 fps", film_img(src))
    arrow(fig, (0.315, 0.41), (0.355, 0.41))
    panel(fig, (0.36, 0.05, 0.3, 0.72), "Setiap frame ke-12",
          stacked_img(src, [f"{(start + 12 * k) / 25:.2f} s".replace(".", ",") for k in range(3)]))
    arrow(fig, (0.665, 0.41), (0.705, 0.41))
    panel(fig, (0.71, 0.05, 0.29, 0.72), "100 frame sampel", grid_img(grid, 2, 240, 135))
    fig.savefig(OUT / "it1_frame.pdf", bbox_inches="tight")
    plt.close(fig)


def fig_deteksi():
    fr = cv2.imread(str(IT1 / "frames/frame_000034.jpg"))
    drawn = censored(fr)
    for f in detector().get(fr):
        x1, y1, x2, y2 = f.bbox
        pw, ph = 0.2 * (x2 - x1), 0.2 * (y2 - y1)
        cv2.rectangle(drawn, (int(x1 - pw), int(y1 - ph)), (int(x2 + pw), int(y2 + ph)), (255, 255, 255), 4)
    labels = {r["filename"]: r["gt_label"] for r in csv.DictReader(open(IT1 / "manual_labels_export.csv"))}
    names = {"Neutral": "Netral", "Sad": "Sedih", "Happy": "Senang", "Surprise": "Terkejut", "Fear": "Takut",
             "Angry": "Marah", "Disgust": "Jijik", "Ambiguous": "Ambigu"}
    crops = [rgb(censored(cv2.imread(str(IT1 / "faces" / f"frame_000034_face0{k}.jpg")), crop=True)) for k in (1, 2, 3, 4)]
    labs = [names[labels[f"frame_000034_face0{k}.jpg"]] for k in (1, 2, 3, 4)]
    fig = plt.figure(figsize=(6.6, 2.0))
    panel(fig, (0.0, 0.05, 0.46, 0.75), "Deteksi, kotak diperluas 20%", rgb(small(drawn, 640)))
    arrow(fig, (0.47, 0.43), (0.52, 0.43))
    ax = panel(fig, (0.53, 0.14, 0.47, 0.66), "Potongan berlabel", grid_img(crops, 4, 110, 130, gap=10))
    for k, lab in enumerate(labs):
        fig.text(0.53 + (k + 0.5) * 0.47 / 4, 0.05, lab, ha="center", fontsize=7.6)
    fig.savefig(OUT / "it1_deteksi.pdf", bbox_inches="tight")
    plt.close(fig)


def score_parts(img):
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    Lc = lab[:, :, 0].astype(np.float32)
    h, w = Lc.shape
    cy, cx = h // 2, w // 2
    half = max(int(min(h, w) * 0.4 / 2), 1)
    mean, med = float(Lc.mean()), float(np.median(Lc))
    center = float(Lc[cy - half:cy + half, cx - half:cx + half].mean())
    return 0.2 * mean + 0.3 * med + 0.5 * center, mean, med, center, (cx - half, cy - half, 2 * half), Lc


def group(s):
    if s < 100:
        return "Gelap (s < 100)"
    if s < 150:
        return "Gelap-Sedang (100 <= s < 150)"
    if s < 190:
        return "Gelap-Terang (150 <= s < 190)"
    return "Terang"


def fig_kelompok():
    src = cv2.imread(str(IT1 / "faces/frame_000034_face02.jpg"))
    s, mean, med, center, (x0, y0, side), Lc = score_parts(src)
    eyes = detect_eyes(src)
    face = rgb(censor(src.copy(), "bar", eyes, require=True)[0])
    Lshow = Lc.copy()
    for e1, e2 in eyes:
        poly, _ = eye_band(e1, e2)
        m = np.zeros(Lshow.shape, np.uint8)
        cv2.fillPoly(m, [poly], 1)
        Lshow[m.astype(bool)] = 0
    # a 6 x 6 patch from the lower edge of the centre region, away from the eyes, to show pixel values
    py, px = y0 + side - 6, x0 + side // 2 - 3
    patch = Lc[py:py + 6, px:px + 6]
    c = lambda v: f"{v:.1f}".replace(".", ",")
    Lrgb = np.repeat(np.clip(Lshow, 0, 255).astype(np.uint8)[:, :, None], 3, 2)
    cv2.rectangle(Lrgb, (x0, y0), (x0 + side, y0 + side), (255, 255, 255), 2)
    cv2.rectangle(Lrgb, (px, py), (px + 6, py + 6), (255, 255, 255), 1)
    fig = plt.figure(figsize=(6.6, 2.2))
    panel(fig, (0.0, 0.08, 0.17, 0.72), "Potongan", face)
    arrow(fig, (0.175, 0.44), (0.205, 0.44))
    panel(fig, (0.21, 0.08, 0.17, 0.72), "Kanal L", Lrgb)
    arrow(fig, (0.385, 0.44), (0.415, 0.44))
    a = panel(fig, (0.42, 0.12, 0.2, 0.64), "Nilai piksel 6 x 6")
    a.set_xlim(0, 6)
    a.set_ylim(0, 6)
    a.set_aspect("equal")
    for i in range(6):
        for j in range(6):
            v = float(patch[i, j])
            a.add_patch(Rectangle((j, 5 - i), 1, 1, fc=str(v / 255), ec="white", lw=0.6))
            a.text(j + 0.5, 5.5 - i, f"{int(v)}", ha="center", va="center", fontsize=5.8, color="white" if v < 140 else "black")
    arrow(fig, (0.625, 0.44), (0.655, 0.44))
    text_panel(fig, (0.66, 0.08, 0.34, 0.72), "Skor kecerahan",
               f"rata-rata L = {c(mean)}\nmedian L = {c(med)}\nrata-rata tengah = {c(center)}\n\n"
               f"s = 0,2 x {c(mean)} + 0,3 x {c(med)}\n+ 0,5 x {c(center)} = {c(s)}\n\n{group(s)}")
    fig.savefig(OUT / "it1_kelompok.pdf", bbox_inches="tight")
    plt.close(fig)
    return s


def safe_crop(path):
    try:
        return rgb(censored(cv2.imread(str(path)), crop=True))
    except RuntimeError:
        return None  # a crop the detector cannot find is never shown


def fig_populasi():
    import pandas as pd
    labels = {r["filename"]: r["gt_label"] for r in csv.DictReader(open(IT1 / "manual_labels_export.csv"))}
    kept = pd.read_csv(REPO / "reports/rgb_rerun_135/predictions_rgb_135.csv")
    kept_set = set(kept.face_filename)
    rnd = random.Random(7)
    allf = sorted(labels)
    rnd.shuffle(allf)
    left = []
    for f in allf:
        im = safe_crop(IT1 / "faces" / f)
        if im is not None:
            left.append((im, f not in kept_set))
        if len(left) == 24:
            break
    groups = {}
    for g, name in (("Dark", "Gelap (89)"), ("Medium-Dark", "Gelap-Sedang (46)")):
        fs = list(kept[kept.skin_tone_all == g].face_filename)
        rnd.shuffle(fs)
        ims = []
        for f in fs:
            im = safe_crop(IT1 / "faces" / f)
            if im is not None:
                ims.append(im)
            if len(ims) == 8:
                break
        groups[name] = ims
    fig = plt.figure(figsize=(6.6, 2.5))
    panel(fig, (0.0, 0.05, 0.33, 0.75), "227 potongan berlabel",
          grid_img([im for im, _ in left], 6, 96, 112, crosses={k for k, (_, out) in enumerate(left) if out}))
    arrow(fig, (0.335, 0.42), (0.37, 0.42))
    text_panel(fig, (0.375, 0.08, 0.22, 0.7), "Penyaringan",
               "keluarkan Ambigu (83)\n\nkeluarkan Marah, Jijik (3)\n\nkeluarkan gagal\ndeteksi ulang (6)\n\nbagi menurut\nkelompok", fontsize=7)
    arrow(fig, (0.6, 0.42), (0.635, 0.42))
    parts = []
    for name, ims in groups.items():
        g = grid_img(ims, 4, 96, 112)
        head = np.full((44, g.shape[1], 3), 255, np.uint8)
        (tw, _), _ = cv2.getTextSize(name, cv2.FONT_HERSHEY_SIMPLEX, 0.75, 2)
        cv2.putText(head, name, ((g.shape[1] - tw) // 2, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 0, 0), 2, cv2.LINE_AA)
        parts += [head, g, np.full((14, g.shape[1], 3), 255, np.uint8)]
    panel(fig, (0.64, 0.02, 0.36, 0.8), "135 potongan", np.vstack(parts[:-1]))
    fig.savefig(OUT / "it1_populasi.pdf", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- iteration 2
def fig_it2():
    v1, v2 = VID / "pesta_babi.mp4", VID / "kuali-merah-putih.mp4"
    f1 = [rgb(small(censored(read_frame(v1, i)))) for i in (60000, 60050, 60100)]
    f2 = [rgb(small(censored(read_frame(v2, i)))) for i in (12000, 12060)]
    pool = [rgb(cv2.imread(str(p))) for p in sorted(POOL.glob("R*.jpg"))]
    fig = plt.figure(figsize=(6.6, 2.4))
    two = np.vstack([film_img(f1[:2]), np.full((30, film_img(f1[:2]).shape[1], 3), 255, np.uint8),
                     cover(film_img(f2), film_img(f1[:2]).shape[1], film_img(f2).shape[0])])
    panel(fig, (0.0, 0.05, 0.25, 0.75), "Dua rekaman", two)
    arrow(fig, (0.255, 0.42), (0.29, 0.42))
    panel(fig, (0.295, 0.05, 0.25, 0.75), "Setiap 2 detik", stacked_img(f1, ["40:00", "40:02", "40:04"]))
    arrow(fig, (0.55, 0.42), (0.585, 0.42))
    text_panel(fig, (0.59, 0.08, 0.18, 0.7), "Penyaringan",
               "9.075 wajah\n2.410 lolos kualitas\n2.320 tanpa duplikat\n720 sampel seimbang\n670 tanpa tokoh\npublik dan foto", fontsize=6.9)
    arrow(fig, (0.775, 0.42), (0.81, 0.42))
    panel(fig, (0.815, 0.05, 0.185, 0.75), "670 potongan", grid_img(pool + pool[:1], 2, 96, 112))
    fig.savefig(OUT / "it2_rantai_data.pdf", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- architectures
def step(ax, x, y, title, body, bold_title=True, grey=False):
    """Box-free step: bold title and small text, centred at x (manuscript rule: no borders, no pale boxes)."""
    col = "#888888" if grey else INK
    if title:
        ax.text(x, y, title, ha="center", va="top", fontsize=8, weight="bold" if bold_title else "normal", color=col)
    ax.text(x, y - (0.2 if title else 0), body, ha="center", va="top", fontsize=7, linespacing=1.35, color=col)


def fig_arsitektur():
    """Design grid: preprocessing (rows) x classifier (columns); each cell is one model condition.
    Box-free, booktabs-like rules; the two inclusive models in bold (manuscript figure rules)."""
    fig, ax = plt.subplots(figsize=(6.6, 2.6))
    ax.axis("off")
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 5)
    cols = [("HSEmotion", "dipakai apa adanya"), ("ArcFace + LR", "fitur identitas"), ("Kepala HSEmotion\ndiadaptasi", "fitur ekspresi")]
    rows = [("Tanpa CLAHE", ["HSEmotion\n(garis dasar)", "ArcFace + LR", "Kepala HSEmotion\ndiadaptasi"]),
            ("CLAHE dinamis", ["CLAHE dinamis\n+ HSEmotion", "Model inklusif-\nArcFace", "Model inklusif-\nekspresi"])]
    xs = [4.8, 7.6, 10.4]
    ax.text(0.2, 4.0, "Praproses", ha="left", va="center", fontsize=8.4, weight="bold")
    for x, (t, sub) in zip(xs, cols):
        ax.text(x, 4.15, t, ha="center", va="center", fontsize=8.4, weight="bold", linespacing=1.2)
        ax.text(x, 3.38, sub, ha="center", va="center", fontsize=7.2, color="#555555")
    ax.plot([0.1, 11.9], [4.85, 4.85], color=INK, lw=1.2)
    ax.plot([0.1, 11.9], [3.05, 3.05], color=INK, lw=0.6)
    ax.plot([0.1, 11.9], [1.6, 1.6], color="#BBBBBB", lw=0.5)
    ax.plot([0.1, 11.9], [0.2, 0.2], color=INK, lw=1.2)
    for r, (name, cells) in enumerate(rows):
        y = 2.33 - r * 1.43
        ax.text(0.2, y, name, ha="left", va="center", fontsize=8.4, weight="bold")
        for x, cell in zip(xs, cells):
            inclusive = cell.startswith("Model inklusif")
            ax.text(x, y, cell, ha="center", va="center", fontsize=8.4 if inclusive else 8, weight="bold" if inclusive else "normal",
                    linespacing=1.3)
    fig.savefig(OUT / "arsitektur_empat_kondisi.pdf", bbox_inches="tight")
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    for old in ("it1_rekaman.pdf", "skor_kecerahan.pdf"):
        (OUT / old).unlink(missing_ok=True)
    fig_frame()
    fig_deteksi()
    s = fig_kelompok()
    fig_populasi()
    fig_it2()
    fig_arsitektur()
    print("score face02:", round(s, 2), sorted(p.name for p in OUT.glob("*.pdf")))


if __name__ == "__main__":
    main()
