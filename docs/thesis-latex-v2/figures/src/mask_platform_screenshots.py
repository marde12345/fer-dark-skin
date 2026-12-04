"""Hide every face pixel in the CVAT and Label Studio screenshots before they go into the manuscript (2026-12-04).

The recordings may not be published, so no face crop may appear in the thesis. Each photo region is a box read off
the original screenshot by hand (coordinates in original pixels) and filled with solid grey, not blurred, so nothing
of the face survives. Inside a box, only overlay pixels are put back: strongly saturated landmark dots and, for CVAT,
near-white label text. Every output is checked by eye before use.

Reads docs/thesis-latex/screenshots-raw/ (never modified); writes figures/platform/*.png.
Usage: .venv/bin/python -B figures/src/mask_platform_screenshots.py
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parents[2]
RAW = HERE.parent / "thesis-latex/screenshots-raw"
OUT = HERE / "figures/platform"
CVAT_BOX = [(690, 310, 2040, 2170)]
SHOTS = {
    "cvat_anotasi_68_titik": ("Screenshot 2026-10-18 at 22.33.40.png", CVAT_BOX, True),
    "cvat_label_anatomis": ("Screenshot 2026-10-18 at 22.33.51.png", CVAT_BOX, True),
    "labelstudio_daftar_tugas": ("Screenshot 2026-10-25 at 21.03.14.png", [(485, 235, 580, 757), (700, 235, 780, 757)], False),
    "labelstudio_tugas_tanpa_titik": ("Screenshot 2026-10-25 at 21.25.49.png", [(384, 365, 492, 492), (550, 396, 842, 745)], False),
    "labelstudio_tugas_dengan_titik": ("Screenshot 2026-10-25 at 21.26.12.png", [(384, 368, 492, 500), (550, 396, 842, 770)], False),
}
GREY = (150, 155, 160)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (src, boxes, keep_text) in SHOTS.items():
        im = Image.open(RAW / src).convert("RGB")
        a = np.asarray(im).astype(int)
        out = a.copy()
        sat, lo, hi = a.max(2) - a.min(2), a.min(2), a.max(2)
        overlay = (sat > 120) & (hi > 110)
        if keep_text:
            overlay |= lo > 228
        for x0, y0, x1, y1 in boxes:
            region = out[y0:y1, x0:x1]
            keep = overlay[y0:y1, x0:x1]
            region[~keep] = GREY
        img = Image.fromarray(out.astype(np.uint8))
        d = ImageDraw.Draw(img)
        for x0, y0, x1, y1 in boxes:
            size = max(11, min((x1 - x0) // 9, 40))
            font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", size)
            for line_i, t in enumerate(["wajah", "disembunyikan"]):
                tw = d.textlength(t, font=font)
                d.text(((x0 + x1) / 2 - tw / 2, y1 - 2.6 * size + line_i * 1.2 * size), t, fill=(255, 255, 255), font=font)
        img.save(OUT / f"{name}.png")
        print(name)


if __name__ == "__main__":
    main()
