"""Result figures for iteration 2 in Bab IV (2026-12-04): plain colours, no borders.

  it2_akurasi_kelompok.pdf   accuracy per brightness group with 95% CI for the four conditions
  it2_matriks.pdf            row-normalised confusion matrices of HSEmotion and the inclusive model
  it2_salah_marah.pdf        share of non-Angry crops predicted Angry, per group, for each model
  it3_akurasi_kelompok.pdf   iteration 3: HSEmotion, HSEmotion 7-class, adapted head without CLAHE, inclusive expression model (adapted head)
  it3_salah_marah.pdf        iteration 3: share of non-Angry crops predicted Angry for the same four models
Reads the saved predictions of collected_2026-12-03_2350 only (no inference).
Usage: .venv/bin/python -B figures/src/make_results_it2.py
"""

import csv
import importlib.util
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parents[2]
REPO = HERE.parents[1]
spec = importlib.util.spec_from_file_location("ev", REPO / "docs/dataset_expansion/evaluate_models_670_2026-12-03.py")
ev = importlib.util.module_from_spec(spec)
sys.argv = [sys.argv[0], "collected_2026-12-03_2350"]
spec.loader.exec_module(ev)
OUT = HERE / "figures/hasil"
GROUPS = ["Dark", "Dark Medium", "Light Medium"]
GNAME = ["Gelap", "Gelap-Sedang", "Gelap-Terang"]
CONDS = [("HSEmotion RGB", "HSEmotion", "o", "#000000"), ("CLAHE + HSEmotion RGB", "CLAHE dinamis + HSEmotion", "s", "#666666"),
         ("ArcFace + LR", "ArcFace + LR", "^", "#999999"), ("CLAHE + ArcFace + LR", "Model inklusif-ArcFace", "D", "#333333")]
CLS = ["Angry", "Disgust", "Fear", "Happy", "Sad", "Surprise", "Neutral"]
CID = ["Marah", "Jijik", "Takut", "Senang", "Sedih", "Terkejut", "Netral"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": "#444444",
                     "axes.spines.top": False, "axes.spines.right": False})


def load():
    rows = list(csv.DictReader(open(ev.COL / "model_eval_clahe_arcface/predictions.csv")))
    alt = {r["case"]: r for r in csv.DictReader(open(ev.COL / "model_eval_alt_baselines/predictions_iteration2.csv"))}
    for r in rows:
        r["FER+"] = alt[r["case"]]["FER+"]
    return rows


def acc_group(rows, c, g):
    x = [r for r in rows if r["group"] == g]
    return float(np.mean([r[c] == r["gt"] for r in x]))


def false_angry(rows, c, g):
    x = [r for r in rows if r["group"] == g and r["gt"] != "Angry"]
    return float(np.mean([r[c] == "Angry" for r in x]))


def fig_accuracy(rows):
    fig, ax = plt.subplots(figsize=(6.2, 2.8))
    for k, (c, name, mk, col) in enumerate(CONDS):
        xs = np.arange(3) + (k - 1.5) * 0.15
        for gi, g in enumerate(GROUPS):
            a = acc_group(rows, c, g)
            lo, hi = ev.boot_ci(rows, lambda s, c=c, g=g: acc_group(s, c, g))
            ax.plot([xs[gi]] * 2, [lo, hi], color=col, lw=1)
            ax.plot(xs[gi], a, mk, color=col, ms=5, label=name if gi == 0 else None, mfc=col if k != 3 else "white", mew=1.2)
    ax.set_xticks(range(3), [f"{n}\n(n = {sum(1 for r in rows if r['group'] == g)})" for n, g in zip(GNAME, GROUPS)])
    ax.set_ylabel("Akurasi")
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, fontsize=7, ncol=2, loc="upper left")
    fig.savefig(OUT / "it2_akurasi_kelompok.pdf", bbox_inches="tight")
    plt.close(fig)


def fig_matrix(rows):
    fig, axs = plt.subplots(1, 2, figsize=(6.4, 3.0))
    for ax, (c, name) in zip(axs, (("HSEmotion RGB", "HSEmotion"), ("CLAHE + ArcFace + LR", "Model inklusif-ArcFace"))):
        m = np.zeros((7, 8))
        for r in rows:
            i = CLS.index(r["gt"])
            j = CLS.index(r[c]) if r[c] in CLS else 7
            m[i, j] += 1
        m = m / m.sum(1, keepdims=True)
        ax.imshow(m, cmap="Greys", vmin=0, vmax=1)
        for i in range(7):
            for j in range(8):
                if m[i, j] >= 0.005:
                    ax.text(j, i, f"{m[i, j]:.2f}".replace(".", ","), ha="center", va="center", fontsize=5.6,
                            color="white" if m[i, j] > 0.55 else "black")
        ax.set_xticks(range(8), CID + ["Lain"], rotation=60, fontsize=6.5)
        ax.set_yticks(range(7), CID, fontsize=6.5)
        ax.set_title(name, fontsize=8.5)
        ax.set_xlabel("Prediksi", fontsize=7)
        for sp in ax.spines.values():
            sp.set_visible(False)
    axs[0].set_ylabel("Label mayoritas", fontsize=7)
    fig.tight_layout()
    fig.savefig(OUT / "it2_matriks.pdf", bbox_inches="tight")
    plt.close(fig)


def fig_false_angry(rows):
    models = [("HSEmotion RGB", "HSEmotion", "#000000", ""), ("CLAHE + HSEmotion RGB", "CLAHE dinamis + HSEmotion", "#777777", ""),
              ("ArcFace + LR", "ArcFace + LR", "#BBBBBB", ""), ("CLAHE + ArcFace + LR", "Model inklusif-ArcFace", "white", "////"),
              ("FER+", "FER+", "#DDDDDD", "..")]
    fig, ax = plt.subplots(figsize=(6.2, 2.6))
    w = 0.16
    for k, (c, name, col, hatch) in enumerate(models):
        vals = [false_angry(rows, c, g) for g in GROUPS]
        ax.bar(np.arange(3) + (k - 2) * w, vals, w, color=col, edgecolor="#333333", lw=0.6, hatch=hatch, label=name)
    ax.set_xticks(range(3), GNAME)
    ax.set_ylabel("Bukan Marah diprediksi Marah")
    ax.set_ylim(0, 0.4)
    ax.legend(frameon=False, fontsize=7, ncol=3, loc="upper right")
    fig.savefig(OUT / "it2_salah_marah.pdf", bbox_inches="tight")
    plt.close(fig)


IT3 = [("HSEmotion RGB", "HSEmotion", "o", "#000000"), ("HSEmotion 7 kelas", "HSEmotion 7 kelas", "D", "#999999"),
       ("HSE-kepala adaptasi", "Kepala diadaptasi, tanpa CLAHE", "s", "#666666"),
       ("CLAHE + HSE-kepala adaptasi", "Model inklusif-ekspresi", "D", "#000000")]


def fig_it3(rows):
    fig, ax = plt.subplots(figsize=(6.2, 2.8))
    for k, (c, name, mk, col) in enumerate(IT3):
        xs = np.arange(3) + (k - 1.5) * 0.15
        for gi, g in enumerate(GROUPS):
            a = acc_group(rows, c, g)
            lo, hi = ev.boot_ci(rows, lambda s, c=c, g=g: acc_group(s, c, g))
            ax.plot([xs[gi]] * 2, [lo, hi], color=col, lw=1)
            ax.plot(xs[gi], a, mk, color=col, ms=5, label=name if gi == 0 else None, mfc="white" if k == 1 else col, mew=1.2)
    ax.set_xticks(range(3), [f"{n}\n(n = {sum(1 for r in rows if r['group'] == g)})" for n, g in zip(GNAME, GROUPS)])
    ax.set_ylabel("Akurasi")
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, fontsize=7, ncol=2, loc="upper left")
    fig.savefig(OUT / "it3_akurasi_kelompok.pdf", bbox_inches="tight")
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(6.2, 2.6))
    styles = [("#000000", ""), ("white", "////"), ("#999999", ""), ("#444444", "..")]
    for k, ((c, name, _, _), (col, hatch)) in enumerate(zip(IT3, styles)):
        ax.bar(np.arange(3) + (k - 1.5) * 0.18, [false_angry(rows, c, g) for g in GROUPS], 0.18, color=col,
               edgecolor="#333333", lw=0.6, hatch=hatch, label=name)
    ax.set_xticks(range(3), GNAME)
    ax.set_ylabel("Bukan Marah diprediksi Marah")
    ax.set_ylim(0, 0.4)
    ax.legend(frameon=False, fontsize=7, ncol=2, loc="upper right")
    fig.savefig(OUT / "it3_salah_marah.pdf", bbox_inches="tight")
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    rows = load()
    fig_accuracy(rows)
    fig_matrix(rows)
    fig_false_angry(rows)
    fig_it3(list(csv.DictReader(open(ev.COL / "model_eval_head_adaptation/predictions.csv"))))
    print(sorted(p.name for p in OUT.glob("*.pdf")))


if __name__ == "__main__":
    main()
