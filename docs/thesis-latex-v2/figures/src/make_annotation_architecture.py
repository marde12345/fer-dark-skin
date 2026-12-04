"""Architecture diagram of the iteration-2 online annotation tool (2026-12-04). Writes figures/platform/arsitektur_anotasi.pdf.
Usage: .venv/bin/python -B figures/src/make_annotation_architecture.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parents[1] / "platform" / "arsitektur_anotasi.pdf"
G, L, D = "#111111", "#F0F0F0", "#FFFFFF"  # plain colours only (manuscript rule)


def box(ax, x, y, w, h, title, lines, fill):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fill if fill != "#FFFFFF" else "#F7F7F7", ec="none"))  # no borders
    ax.text(x + w / 2, y + h - 0.22, title, ha="center", va="top", fontsize=9.5, weight="bold", color=G)
    ax.text(x + w / 2, y + h - 0.55, "\n".join(lines), ha="center", va="top", fontsize=7.8, linespacing=1.35)


def arrow(ax, a, b, text="", dy=0.12):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, lw=1.1, color="#444"))
    if text:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + dy, text, ha="center", fontsize=7.2, color="#333")


def main():
    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.4)
    ax.axis("off")
    box(ax, 0.1, 3.0, 2.1, 2.2, "Anotator", ["Peramban di HP atau laptop", "login nama pengguna + PIN", "kenalan, data diri, petunjuk", "pilih ekspresi dan Monk"], L)
    box(ax, 0.1, 0.2, 2.1, 2.2, "Peneliti", ["halaman pemantauan", "progres dan penanda risiko", "distribusi label", "unduh CSV"], L)
    box(ax, 3.0, 1.5, 1.9, 2.4, "Caddy", ["HTTPS (TLS)", "satu-satunya pintu", "masuk dari internet", "batas ukuran kiriman"], D)
    box(ax, 5.6, 1.2, 2.2, 3.0, "Server anotasi", ["kontainer Python", "sesi login + penguncian PIN", "penugasan 360 potongan", "simpan otomatis setiap pilihan", "penanda risiko", "mode ditutup"], L)
    box(ax, 8.35, 3.15, 1.55, 2.05, "Basis data", ["SQLite", "label terkini", "riwayat simpan", "data diri"], D)
    box(ax, 8.35, 0.25, 1.55, 2.05, "Data potongan", ["hanya baca", "kode kasus", "R001 sampai R720", "penugasan akun"], D)
    arrow(ax, (2.2, 4.1), (3.0, 3.4), "HTTPS")
    arrow(ax, (2.2, 1.3), (3.0, 2.0), "HTTPS", dy=-0.28)
    arrow(ax, (4.9, 2.7), (5.6, 2.7))
    arrow(ax, (7.8, 3.5), (8.35, 4.0), "tulis")
    arrow(ax, (8.35, 1.3), (7.8, 1.9), "baca", dy=-0.3)
    ax.text(5.0, 0.05, "Setelah anotasi ditutup: salinan basis data diambil, lalu label mayoritas, kesepakatan, dan evaluasi model dihitung di luar server.",
            ha="center", fontsize=7.6, style="italic", color="#333")
    fig.savefig(OUT, bbox_inches="tight")
    print(OUT)


if __name__ == "__main__":
    main()
