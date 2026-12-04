"""Censor the eyes of every real face in the manuscript's example images and screenshots (2026-12-04).

Faces without drawn landmarks get a black bar over the eyes. Faces with drawn landmarks (CVAT, Label Studio overlay,
landmark figures) get a strong blur over the eye band instead, with the landmark dots, lines and CVAT label text kept
sharp, so the landmarks remain readable (author decision). Eye positions come from InsightFace keypoints, from the
author's reviewed CVAT eye points, or from hand-placed boxes for faces the detector misses. Sources are never
modified. Every output is checked by eye.

Usage: .venv/bin/python -B figures/src/censor_eyes.py
"""

import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sensor_util import censor  # noqa: E402

HERE = Path(__file__).resolve().parents[2]
RAW = HERE.parent / "thesis-latex/screenshots-raw"
FIG = HERE / "figures"
OUT = FIG / "sensor"
# name -> (source, mode, eyes or None to detect, extra rects, keep near-white text)
CVAT_EYES = [((1270, 1210), (1500, 1065))]  # reviewed CVAT eye points of frame_000010_face05 mapped onto the canvas
LS_ROWS = (268, 351, 440, 530, 616, 701)  # eye heights of the six rows in the Label Studio task list
CROPS = HERE.parents[1] / "data/expansion_annotation_720_2026-12-03/crops"
POOL = ["R518", "R575", "R598", "R602", "R625", "R640", "R647"]
JOBS = {
    "frame_sumber": (FIG / "contoh-frame-sumber.png", "bar", None, [(653, 327, 673, 337), (675, 324, 695, 334)], False),
    "potongan_wajah": (FIG / "contoh-potongan-wajah.png", "bar", None, [], False),
    "fitur_geometris": (FIG / "contoh-fitur-geometris.png", "blur", None, [], False),
    "titik_fitur_diperiksa": (FIG / "contoh-titik-fitur-diperiksa-manusia.png", "blur", None, [], False),
    "cvat_contoh_68_titik": (FIG / "contoh-anotasi-cvat-68-titik.png", "blur", [((300, 800), (560, 725))], [], False),
    "cvat_anotasi_68_titik": (RAW / "Screenshot 2026-10-18 at 22.33.40.png", "blur", CVAT_EYES, [], True),
    "cvat_label_anatomis": (RAW / "Screenshot 2026-10-18 at 22.33.51.png", "blur", CVAT_EYES, [], True),
    "labelstudio_tugas_tanpa_titik": (RAW / "Screenshot 2026-10-25 at 21.25.49.png", "bar", None, [], False),
    "labelstudio_tugas_dengan_titik": (RAW / "Screenshot 2026-10-25 at 21.26.12.png", "blur", None, [], False),
}


def main():
    OUT.mkdir(exist_ok=True)
    for name, (src, mode, eyes, rects, keep_text) in JOBS.items():
        img = cv2.imread(str(src))
        img, n = censor(img, mode, eyes, rects, keep_text)
        cv2.imwrite(str(OUT / f"{name}.png"), img)
        print(f"{name}: {mode}, {n} faces, {len(rects)} manual")
    # Label Studio task list: plain crops (left column) get bars, landmark overlays (right column) get blur
    img = cv2.imread(str(RAW / "Screenshot 2026-10-25 at 21.03.14.png"))
    censor(img, "bar", [], [(495, y - 11, 568, y + 11) for y in LS_ROWS])
    censor(img, "blur", [], [(710, y - 11, 776, y + 11) for y in LS_ROWS])
    cv2.imwrite(str(OUT / "labelstudio_daftar_tugas.png"), img)
    print("labelstudio_daftar_tugas: bar left, blur right, 12 manual")
    # Real iteration-2 crops for the annotation-tool screenshots, each checked by eye after censoring.
    # R597 was dropped: its bar landed on a small background face instead of the main face.
    pool = OUT / "pool"
    pool.mkdir(exist_ok=True)
    for case in POOL:
        img = cv2.imread(str(CROPS / f"{case}.jpg"))
        img, n = censor(img, "bar")
        cv2.imwrite(str(pool / f"{case}.jpg"), img)
    print(f"pool: {len(POOL)} crops")


if __name__ == "__main__":
    main()
