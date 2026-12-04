"""Reproducible 50-crop pilot selection from the final three-group candidate set, 2026-11-26.

Final candidate set = rows of data/expansion_3groups_2026-11-26/<source>/manifest.csv with
in_analysis == True, minus crops whose status is "exclude" in
docs/dataset_expansion/exclusions_3groups_2026-11-26/exclusion_manifest.csv (2,320 crops).

Selection uses no labels, model predictions or identity: within each source x group cell, crop IDs
are sorted and sampled with random.Random(SEED). Case IDs P01..P50 follow a seeded shuffle so the
display order does not reveal source or group.

Writes, only into a NEW restricted folder under data/ (refuses if it exists):
  pilot_manifest.csv   case_id, crop path and metadata (keep away from the annotator)
  pilot_preview.html   non-annotation preview: case ID and original crop only
Usage: .venv/bin/python -B docs/dataset_expansion/select_pilot_50.py
"""

from __future__ import annotations

import csv
import html
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXT = REPO / "data/expansion_3groups_2026-11-26"
EXCL = Path(__file__).with_name("exclusions_3groups_2026-11-26") / "exclusion_manifest.csv"
OUT = REPO / "data/expansion_pilot50_2026-11-26"
SEED = 20261126
SOURCES = ("pesta_babi", "kuali-merah-putih")
EXPECTED_FINAL = 2320
# per source; groups weighted toward Light Medium relative to its share, equal across sources
ALLOCATION = {"Dark": 10, "Dark Medium": 8, "Light Medium": 7}


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} already exists")
    excluded = {r["crop_id"] for r in csv.DictReader(open(EXCL, newline="")) if r["status"] == "exclude"}
    cells, final = {}, 0
    for s in SOURCES:
        for r in csv.DictReader(open(EXT / s / "manifest.csv", newline="")):
            if r["in_analysis"] == "True" and r["crop_id"] not in excluded:
                final += 1
                cells.setdefault((s, r["brightness_group"]), []).append(r)
    if final != EXPECTED_FINAL:
        sys.exit(f"stop: final candidate set has {final} crops, expected {EXPECTED_FINAL}")
    rng = random.Random(SEED)
    picked = []
    for s in SOURCES:
        for g, k in ALLOCATION.items():
            pool = sorted(cells[(s, g)], key=lambda r: r["crop_id"])
            picked += rng.sample(pool, k)
    rng.shuffle(picked)
    for r in picked:
        if r["crop_id"] in excluded or not (REPO / r["original_path"]).is_file():
            sys.exit(f"stop: invalid pick {r['crop_id']}")

    OUT.mkdir()
    fields = ["case_id", "crop_id", "original_path", "source_video", "frame_index", "timestamp_s",
              "brightness_score", "brightness_group", "sha256"]
    with open(OUT / "pilot_manifest.csv", "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for i, r in enumerate(picked, 1):
            w.writerow({**r, "case_id": f"P{i:02d}"})
    cards = "".join(
        f'<figure><img src="{html.escape(os.path.relpath(REPO / r["original_path"], OUT))}" alt="Pilot case P{i:02d}">'
        f"<figcaption>P{i:02d}</figcaption></figure>" for i, r in enumerate(picked, 1))
    page = f"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Pilot preview</title><style>body{{font:15px system-ui,sans-serif;margin:16px;background:#fff;color:#111}}
.banner{{background:#fde8e8;border:2px solid #a33;padding:10px;border-radius:6px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:14px;margin-top:14px}}
figure{{margin:0}}img{{width:100%;height:200px;object-fit:contain;background:#eee;border:1px solid #999}}figcaption{{text-align:center;font-weight:bold}}</style></head><body>
<h1>FER pilot: 50 original crops (preview only)</h1>
<p class=banner><b>Labeling is blocked pending approval of the protocol and label set.</b> This page has no form and records nothing.
Restricted: do not share or publish. Source video and brightness group are deliberately not shown.</p>
<div class=grid>{cards}</div></body></html>"""
    (OUT / "pilot_preview.html").open("x", encoding="utf-8").write(page)
    print(json.dumps({"seed": SEED, "final_candidates": final,
                      "allocation": {f"{s}|{g}": n for (s, g), n in sorted(Counter((r["source_video"], r["brightness_group"]) for r in picked).items())},
                      "picked": len(picked), "unique": len({r["crop_id"] for r in picked})}, indent=1))


if __name__ == "__main__":
    main()
