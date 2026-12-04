"""Technical architecture of DSRM iterations 1 to 3, one figure each, in a pipeline style (2026-12-04).

Top row: video, frame sampling, face detection, face crop, dynamic CLAHE (real, eye-censored images).
Middle row: the inclusive model's backbone drawn as 3D layer blocks with their sizes, the feature vector, the
classifier head and the seven expression outputs. Bottom row: annotation, brightness groups and evaluation (accuracy
per group with the iteration's real numbers). Components developed or changed in that iteration are drawn in one
accent colour, everything else in greys; blocks are shaded, not outlined. Every real face is eye-censored with
sensor_util.py. Icons: Font Awesome Free 6.5.1 solid (fonts/). Facts from Bab III and Bab IV.
Writes figures/ilustrasi/arsitektur_iterasi_{1,2,3}.pdf.
Usage: .venv/bin/python -B figures/src/make_iteration_architecture.py
"""

import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_method_illustrations as mmi  # noqa: E402
from sensor_util import censor, detect_eyes, detector  # noqa: E402

sys.path.insert(0, str(mmi.REPO / "src"))
from fer_dataset.shared.clahe import apply_strategy_b_clahe  # noqa: E402

OUT = mmi.OUT
ICONS = FontProperties(fname=str(HERE / "fonts/fa-solid-900.ttf"))
INK, GREY, MID, LIGHT = "#222222", "#7a7a7a", "#bdbdbd", "#e4e4e4"
ACC, ACC_D, ACC_L = "#E07B24", "#A9540E", "#F6C79B"  # accent: developed or changed in this iteration
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6.5, "text.color": INK})

EMOTIONS = [("", "Netral"), ("", "Senang"), ("", "Sedih"), ("", "Terkejut"),
            ("", "Takut"), ("", "Marah"), ("", "Jijik")]
BACKBONES = {  # (label, blocks as (text, relative height, relative depth), feature size)
    "arcface": ("ArcFace ResNet-50 (dibekukan)",
                [("112×112×3", 1.0, 0.10), ("56×56×64", 0.82, 0.22), ("28×28×128", 0.64, 0.34),
                 ("14×14×256", 0.48, 0.50), ("7×7×512", 0.34, 0.70)], "512"),
    "hse": ("HSEmotion EfficientNet-B0 (dibekukan)",
            [("224×224×3", 1.0, 0.10), ("112×112×32", 0.84, 0.18), ("56×56×24", 0.70, 0.16), ("28×28×40", 0.56, 0.22),
             ("14×14×112", 0.44, 0.40), ("7×7×1280", 0.32, 0.80)], "1.280"),
}
ITER = {
    1: dict(classes=5, videos=1, video_note="1 rekaman", sample_note="setiap frame ke-12\n(2 fps), 100 frame",
            det_note="SCRFD 640\n227 potongan", crop_note="bantalan 20%", backbone="arcface",
            head="Regresi\nLogistik", head_note="dilatih dari nol,\nbobot kelas seimbang",
            annot="1 anotator", annot_note="melihat prediksi\nHSEmotion", label_note="135 potongan,\n5 kelas",
            groups_note="Gelap, Gelap-Sedang", eval_note="bootstrap 16 blok, McNemar",
            bars=(["Gelap", "Gelap-\nSedang"], [0.494, 0.109], [0.528, 0.391]), model_name="Model inklusif-ArcFace",
            changed={"clahe", "backbone", "head", "groups", "eval"}),
    2: dict(classes=7, videos=2, video_note="2 rekaman", sample_note="setiap 2 detik\n9.075 wajah",
            det_note="saring kualitas\n670 potongan", crop_note="masukan RGB", backbone="arcface",
            head="Regresi\nLogistik", head_note="dilatih dari nol,\nbobot kelas seimbang",
            annot="6 anotator daring", annot_note="tanpa prediksi\nmodel", label_note="358 label\nmayoritas",
            groups_note="3 kelompok, diperiksa\nskala Monk", eval_note="CV kelompok identitas,\nbootstrap 73 jendela",
            bars=(["Gelap", "Gelap-\nSedang", "Gelap-\nTerang"], [0.384, 0.456, 0.500], [0.265, 0.430, 0.292]),
            model_name="Model inklusif-ArcFace",
            changed={"video", "sample", "det", "crop", "annot", "groups", "eval"}),
    3: dict(classes=7, videos=2, video_note="2 rekaman", sample_note="setiap 2 detik\n9.075 wajah",
            det_note="saring kualitas\n670 potongan", crop_note="masukan RGB", backbone="hse",
            head="Kepala\nHSEmotion\ndiadaptasi", head_note="mulai dari bobot asli,\nregularisasi L2-SP",
            annot="6 anotator daring", annot_note="tanpa prediksi\nmodel", label_note="358 label\nmayoritas",
            groups_note="3 kelompok, diperiksa\nskala Monk", eval_note="pembanding HSEmotion 7 kelas,\nuji lintas rekaman",
            bars=(["Gelap", "Gelap-\nSedang", "Gelap-\nTerang"], [0.389, 0.490, 0.500], [0.508, 0.631, 0.625]),
            model_name="Model inklusif-ekspresi",
            changed={"backbone", "head", "eval"}),
}


def images():
    """Real images, eye-censored once and reused by all three figures."""
    def bgr2rgb(im):
        return cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
    fr1 = cv2.imread(str(mmi.IT1 / "frames/frame_000034.jpg"))
    det = censor(fr1.copy(), "bar")[0]
    for f in detector().get(fr1):
        x1, y1, x2, y2 = f.bbox
        pw, ph = 0.2 * (x2 - x1), 0.2 * (y2 - y1)
        cv2.rectangle(det, (int(x1 - pw), int(y1 - ph)), (int(x2 + pw), int(y2 + ph)), (255, 255, 255), 6)
    frames1 = [bgr2rgb(mmi.small(censor(cv2.imread(str(mmi.IT1 / f"frames/frame_{i:06d}.jpg")), "bar")[0], 320)) for i in (20, 48)]
    frames2 = [bgr2rgb(mmi.small(censor(mmi.read_frame(mmi.VID / v, i), "bar")[0], 320))
               for v, i in (("pesta_babi.mp4", 60000), ("kuali-merah-putih.mp4", 12000))]
    crop = cv2.imread(str(mmi.POOL / "R518.jpg"))
    eyes = detect_eyes(crop)
    if not eyes:
        raise RuntimeError("no eyes found in the example crop")
    cl = apply_strategy_b_clahe(crop)[0]
    sq = lambda im: cv2.resize(im[(im.shape[0] - min(im.shape[:2])) // 2:][:min(im.shape[:2]), :min(im.shape[:2])], (200, 200))
    out = {"det": bgr2rgb(mmi.small(det, 420)), "frames1": frames1, "frames2": frames2,
           "crop": bgr2rgb(sq(censor(crop.copy(), "bar", eyes=eyes)[0])),
           "clahe": bgr2rgb(sq(censor(cl.copy(), "bar", eyes=eyes)[0]))}
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB)[..., 0]
    out["lstar"] = sq(censor(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), "bar", eyes=eyes)[0])
    return out


def put(ax, img, x, y, w):
    """Image with its own aspect ratio, lower-left corner at (x, y), width w (data units; axes have equal aspect)."""
    h = w * img.shape[0] / img.shape[1]
    ax.imshow(img, extent=(x, x + w, y, y + h), zorder=3)
    return h


def title(ax, x, y, text, hi, size=6.8, ha="center"):
    ax.text(x, y, text, ha=ha, va="bottom", fontsize=size, weight="bold", color=ACC_D if hi else INK, zorder=5,
            linespacing=1.05)


def note(ax, x, y, text, hi, size=5.6, ha="center"):
    ax.text(x, y, text, ha=ha, va="top", fontsize=size, color=ACC_D if hi else GREY, zorder=5, linespacing=1.15)


def mark(ax, x0, x1, y, hi):
    """Accent bar under a changed component."""
    if hi:
        ax.add_patch(FancyBboxPatch((x0, y), x1 - x0, 0.5, boxstyle="round,pad=0,rounding_size=0.2", fc=ACC, ec="none", zorder=2))


def arrow(ax, a, b):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=7, lw=0.8, color=GREY, zorder=4))


def elbow(ax, pts):
    """Right-angled connector through the given points, arrow head at the end."""
    xs, ys = zip(*pts)
    ax.plot(xs[:-1], ys[:-1], color=GREY, lw=0.8, zorder=4, solid_capstyle="butt")
    arrow(ax, pts[-2], pts[-1])


def slab(ax, x, y, h, d, hi):
    """A 3D layer block: front face of height h, depth d, shaded faces without outlines."""
    front, top, side = (ACC_L, ACC, ACC_D) if hi else (LIGHT, MID, GREY)
    w = 1.2 + d * 3.0
    dx = dy = 1.2
    ax.add_patch(Polygon([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], fc=front, ec="none", zorder=3))
    ax.add_patch(Polygon([(x, y + h), (x + w, y + h), (x + w + dx, y + h + dy), (x + dx, y + h + dy)], fc=top, ec="none", zorder=3))
    ax.add_patch(Polygon([(x + w, y), (x + w + dx, y + dy), (x + w + dx, y + h + dy), (x + w, y + h)], fc=side, ec="none", zorder=3))
    return w + dx


def draw(k, img):
    c = ITER[k]
    ch = c["changed"]
    fig, ax = plt.subplots(figsize=(6.9, 5.0))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 72)
    ax.set_aspect("equal")
    ax.axis("off")

    # top row: data pipeline ------------------------------------------------
    top, tt = 54, 65.5  # image base line, title base line
    hi = "video" in ch
    for i in range(c["videos"]):
        ax.add_patch(FancyBboxPatch((2 + i * 1.6, top + 1.5 - i * 1.6), 8, 8, boxstyle="round,pad=0,rounding_size=1.2",
                                    fc=ACC if hi else MID, ec="none", zorder=3 + i))
        ax.add_patch(Polygon([(4.9 + i * 1.6, top + 3.6 - i * 1.6), (4.9 + i * 1.6, top + 7.4 - i * 1.6),
                              (8.1 + i * 1.6, top + 5.5 - i * 1.6)], fc="white", ec="none", zorder=4 + i))
    title(ax, 6.8, tt, "Video", hi)
    note(ax, 6.8, top - 2.0, c["video_note"], hi)
    arrow(ax, (13.0, top + 5), (15.4, top + 5))
    hi = "sample" in ch
    frames = img["frames1"] if c["videos"] == 1 else img["frames2"]
    for i, f in enumerate(frames):
        put(ax, f, 16.0 + i * 2.2, top + 2.6 - i * 2.4, 12)
    mark(ax, 16.0, 30.2, top - 0.9, hi)
    title(ax, 23.1, tt, "Pengambilan\nframe", hi)
    note(ax, 23.1, top - 1.8, c["sample_note"], hi)
    arrow(ax, (31.0, top + 5), (33.4, top + 5))
    hi = "det" in ch
    put(ax, img["det"], 34.0, top + 0.4, 16)
    mark(ax, 34.0, 50.0, top - 0.9, hi)
    title(ax, 42.0, tt, "Deteksi\nwajah", hi)
    note(ax, 42.0, top - 1.8, c["det_note"], hi)
    arrow(ax, (50.8, top + 5), (53.6, top + 5))
    hi = "crop" in ch
    put(ax, img["crop"], 54.2, top + 0.4, 9.5)
    mark(ax, 54.2, 63.7, top - 0.9, hi)
    title(ax, 58.95, tt, "Potongan\nwajah", hi)
    note(ax, 58.95, top - 1.8, c["crop_note"], hi)
    arrow(ax, (64.5, top + 5), (68.3, top + 5))
    hi = "clahe" in ch
    put(ax, img["clahe"], 68.9, top + 0.4, 9.5)
    mark(ax, 68.9, 78.4, top - 0.9, hi)
    title(ax, 73.65, tt, "CLAHE\ndinamis", hi)
    note(ax, 73.65, top - 1.8, "batas klip\n1,5 sampai 3,5", hi)

    # middle row: model -------------------------------------------------------
    mid = 27
    hi = "backbone" in ch
    hi_h = "head" in ch
    lane = 47.2
    elbow(ax, [(79.4, top + 5), (82.5, top + 5), (82.5, lane), (0.8, lane), (0.8, mid + 6.5), (2.8, mid + 6.5)])
    name, blocks, fdim = BACKBONES[c["backbone"]]
    title(ax, 3.0, mid + 17.2, c["model_name"], hi or hi_h, size=7.4, ha="left")
    ax.text(3.0, mid + 16.6, name, ha="left", va="top", fontsize=5.9, color=ACC_D if hi else GREY)
    x = 3.0
    for txt, rh, d in blocks:
        h = 13 * rh
        w = slab(ax, x, mid + (13 - h) / 2, h, d, hi)
        ax.text(x + (w - 1.2) / 2, mid + (13 - h) / 2 - 0.6, txt, ha="center", va="top", fontsize=4.7,
                color=ACC_D if hi else GREY, rotation=90)
        x += w + 1.8
    fx = x + 0.4
    arrow(ax, (x - 1.4, mid + 6.5), (fx + 0.2, mid + 6.5))
    for i in range(11):  # pooled feature vector
        ax.add_patch(FancyBboxPatch((fx + 0.4, mid + 0.6 + i * 1.08), 1.7, 0.86, boxstyle="square,pad=0",
                                    fc=ACC if hi else MID, ec="none", zorder=3))
    ax.text(fx + 1.25, mid + 13.0, f"fitur\n{fdim}", ha="center", va="bottom", fontsize=5.4, color=ACC_D if hi else GREY)
    hx = fx + 5.4
    arrow(ax, (fx + 2.5, mid + 6.5), (hx - 0.2, mid + 6.5))
    ax.add_patch(FancyBboxPatch((hx, mid + 1.5), 10.5, 10, boxstyle="round,pad=0,rounding_size=0.8",
                                fc=ACC if hi_h else MID, ec="none", zorder=3))
    ax.text(hx + 5.25, mid + 6.5, c["head"], ha="center", va="center", fontsize=6.0, color="white", weight="bold", zorder=4,
            linespacing=1.1)
    note(ax, hx + 5.25, mid - 0.6, c["head_note"], hi_h, size=5.4)
    ox = hx + 15.0
    for i, (icon, nm) in enumerate(EMOTIONS[:c["classes"]]):
        y = mid + 13.4 - i * 2.25 - (7 - c["classes"]) * 1.1
        arrow(ax, (hx + 10.7, mid + 6.5), (ox - 0.4, y))
        ax.text(ox + 0.8, y, icon, fontproperties=ICONS, fontsize=7.5, ha="center", va="center", color=INK, zorder=4)
        ax.text(ox + 2.5, y, nm, ha="left", va="center", fontsize=5.8, color=INK)
    title(ax, ox + 3.4, mid + 15.2, f"Keluaran\n{c['classes']} kelas", False, size=6.4)

    # bottom row: labels, groups, evaluation ---------------------------------
    bot = 3
    hi = "annot" in ch
    ax.text(6.0, bot + 8.0, "", fontproperties=ICONS, fontsize=17, ha="center", va="center", color=ACC if hi else GREY)
    title(ax, 6.0, bot + 12.4, "Anotasi", hi)
    note(ax, 6.0, bot + 4.6, c["annot"] + "\n" + c["annot_note"], hi)
    arrow(ax, (11.6, bot + 8.0), (14.6, bot + 8.0))
    ax.text(18.5, bot + 8.0, "", fontproperties=ICONS, fontsize=17, ha="center", va="center", color=ACC if hi else GREY)
    title(ax, 18.5, bot + 12.4, "Label", hi)
    note(ax, 18.5, bot + 4.6, c["label_note"], hi)
    hi = "groups" in ch
    put(ax, img["lstar"], 27.0, bot + 3.6, 8.0)
    mark(ax, 27.0, 35.0, bot + 2.4, hi)
    title(ax, 31.0, bot + 12.4, "Kelompok\nkecerahan", hi)
    note(ax, 31.0, bot + 1.8, "kanal L*\n" + c["groups_note"], hi, size=5.2)
    hi = "eval" in ch
    elbow(ax, [(ox + 3.4, mid - 0.4), (ox + 3.4, bot + 18.6), (62.0, bot + 18.6), (62.0, bot + 16.8)])
    arrow(ax, (23.0, bot + 8.0), (26.4, bot + 8.0))
    arrow(ax, (36.4, bot + 8.0), (41.8, bot + 8.0))
    groups, base, model = c["bars"]
    ex = 43.0
    for gi, g in enumerate(groups):
        for j, (v, col) in enumerate(((base[gi], MID), (model[gi], ACC if hi else GREY))):
            ax.add_patch(FancyBboxPatch((ex + gi * 8.0 + j * 3.0, bot + 3.6), 2.6, v * 12, boxstyle="square,pad=0", fc=col,
                                        ec="none", zorder=3))
            ax.text(ex + gi * 8.0 + j * 3.0 + 1.3, bot + 3.9 + v * 12, f"{v:.2f}".replace(".", ","), ha="center", va="bottom",
                    fontsize=4.6, color=INK)
        ax.text(ex + gi * 8.0 + 2.8, bot + 3.1, g, ha="center", va="top", fontsize=5.0, color=INK, linespacing=1.0)
    ax.plot([ex - 0.6, ex + len(groups) * 8.0 - 1.6], [bot + 3.6, bot + 3.6], color=GREY, lw=0.6)
    title(ax, 62.0, bot + 13.0, "Evaluasi: akurasi per kelompok", hi)
    lx = ex + len(groups) * 8.0 + 1.5
    for j, (col, nm) in enumerate(((MID, "HSEmotion" + (" 7 kelas" if k == 3 else "")), (ACC if hi else GREY, c["model_name"]))):
        ax.add_patch(FancyBboxPatch((lx, bot + 10.4 - j * 2.4), 1.6, 1.4, boxstyle="square,pad=0", fc=col, ec="none"))
        ax.text(lx + 2.2, bot + 11.1 - j * 2.4, nm, ha="left", va="center", fontsize=5.4, color=INK)
    note(ax, lx, bot + 6.4, c["eval_note"], hi, size=5.4, ha="left")

    # legend
    ax.add_patch(FancyBboxPatch((3.0, 70.6), 2.2, 1.6, boxstyle="square,pad=0", fc=ACC, ec="none"))
    word = "dikembangkan dalam tesis ini" if k == 1 else f"diubah dari iterasi {k - 1}"
    ax.text(5.8, 71.4, word, ha="left", va="center", fontsize=5.8, color=ACC_D, weight="bold")
    fig.savefig(OUT / f"arsitektur_iterasi_{k}.pdf", bbox_inches="tight")
    plt.close(fig)


def main():
    img = images()
    for k in ITER:
        draw(k, img)
    print(sorted(p.name for p in OUT.glob("arsitektur_iterasi_*.pdf")))


if __name__ == "__main__":
    main()
