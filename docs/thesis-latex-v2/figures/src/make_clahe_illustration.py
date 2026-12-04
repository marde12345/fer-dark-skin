"""Before and after dynamic CLAHE on three dark crops (2026-12-04): plain colours, no borders.

The same eye positions, found on the original crop, censor both versions with a black bar (sensor_util.py).
Brightness score s and clip limit come from fer_dataset.shared.clahe.apply_strategy_b_clahe on the uncensored crop.
Writes figures/ilustrasi/clahe_sebelum_sesudah.pdf. Usage: .venv/bin/python -B figures/src/make_clahe_illustration.py
"""

import sys
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parents[2]
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fer_dataset.shared.clahe import apply_strategy_b_clahe  # noqa: E402
from sensor_util import censor, detect_eyes  # noqa: E402

CROPS = ["R647", "R518", "R598"]  # brightness scores about 44, 58 and 77, all in the Gelap group
OUT = HERE / "figures/ilustrasi/clahe_sebelum_sesudah.pdf"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "text.color": "#111111"})


def square(img, size=300):
    """Centre crop to a square, then resize, so no face is stretched."""
    h, w = img.shape[:2]
    m = min(h, w)
    y, x = (h - m) // 2, (w - m) // 2
    return cv2.resize(img[y:y + m, x:x + m], (size, size), interpolation=cv2.INTER_AREA)


def main():
    fig, axs = plt.subplots(2, len(CROPS), figsize=(5.6, 4.1))
    for c, name in enumerate(CROPS):
        img = cv2.imread(str(HERE / f"figures/sensor/pool/{name}.jpg"))
        enhanced, s, clip = apply_strategy_b_clahe(img)
        eyes = detect_eyes(img)
        if not eyes:
            raise RuntimeError(f"no eyes found in {name}")
        for r, im in enumerate((img, enhanced)):
            shown = censor(im.copy(), "bar", eyes=eyes)[0]
            ax = axs[r, c]
            ax.imshow(cv2.cvtColor(square(shown), cv2.COLOR_BGR2RGB), aspect="equal")
            ax.set_xticks([])
            ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_visible(False)
        axs[1, c].set_xlabel(f"s = {s:.0f}, batas klip {clip:.2f}".replace(".", ","), fontsize=7.6)
    axs[0, 0].set_ylabel("Potongan asli", fontsize=8.4, weight="bold")
    axs[1, 0].set_ylabel("Setelah CLAHE dinamis", fontsize=8.4, weight="bold")
    fig.tight_layout(h_pad=0.6, w_pad=0.4)
    fig.savefig(OUT, bbox_inches="tight")
    print(OUT)


if __name__ == "__main__":
    main()
