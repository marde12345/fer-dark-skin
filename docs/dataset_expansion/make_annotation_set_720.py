"""Balanced 720-crop annotation set for three annotators, about one hour each (2026-12-03).

From the final 2,320 candidates: all 57 Kecerahan Tinggi (Light Medium), 300 Kecerahan Sedang (Dark Medium) and
363 Kecerahan Rendah (Dark), sampled per group with seed 20261203 (crop IDs sorted first). The 50 pilot crops are
always included and form calibration batch B00. Overlap: 180 crops (the 50 pilot crops plus 130 more) are labelled
by all three annotators. The other 540 are split evenly, so each annotator gets 360 crops.

Writes only into a NEW folder under data/ (refuses if it exists): crops/Rxxx.jpg (neutral copies, verified by hash),
mapping.csv (case to original crop, group, source) and assignment.csv (annotator, order, case, set).
Usage: .venv/bin/python -B docs/dataset_expansion/make_annotation_set_720.py
"""

from __future__ import annotations

import csv
import hashlib
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXT = REPO / "data/expansion_3groups_2026-11-26"
EXCL = Path(__file__).with_name("exclusions_3groups_2026-11-26") / "exclusion_manifest.csv"
PILOT = REPO / "data/expansion_pilot50_2026-11-26/pilot_manifest.csv"
OUT = REPO / "data/expansion_annotation_720_2026-12-03"
SEED = 20261203
TARGET = {"Light Medium": 57, "Dark Medium": 300, "Dark": 363}
OVERLAP_TOTAL = 180
ANNOTATORS = ("A1", "A2", "A3")


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} exists")
    excluded = {r["crop_id"] for r in csv.DictReader(open(EXCL)) if r["status"] == "exclude"}
    rows = {r["crop_id"]: r for s in ("pesta_babi", "kuali-merah-putih")
            for r in csv.DictReader(open(EXT / s / "manifest.csv"))
            if r["in_analysis"] == "True" and r["crop_id"] not in excluded}
    if len(rows) != 2320:
        sys.exit(f"stop: {len(rows)} candidates, expected 2320")
    pilot = [r["crop_id"] for r in csv.DictReader(open(PILOT))]
    rng = random.Random(SEED)
    chosen = list(pilot)
    for g, n in TARGET.items():
        pool = sorted(c for c, r in rows.items() if r["brightness_group"] == g and c not in pilot)
        need = n - sum(1 for c in pilot if rows[c]["brightness_group"] == g)
        chosen += rng.sample(pool, min(need, len(pool)))
    if len(chosen) != 720:
        sys.exit(f"stop: {len(chosen)} chosen")
    rest = sorted(set(chosen) - set(pilot))
    rng.shuffle(rest)
    overlap = pilot + rest[:OVERLAP_TOTAL - len(pilot)]
    single = rest[OVERLAP_TOTAL - len(pilot):]
    order = pilot + rest
    case = {c: f"R{i:03d}" for i, c in enumerate(order, 1)}
    OUT.mkdir()
    (OUT / "crops").mkdir()
    with open(OUT / "mapping.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "crop_id", "original_path", "source_video", "brightness_group", "set", "sha256"])
        for c in order:
            r = rows[c]
            data = (REPO / r["original_path"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != r["sha256"]:
                sys.exit(f"stop: hash mismatch {c}")
            (OUT / "crops" / f"{case[c]}.jpg").open("xb").write(data)
            kind = "pilot" if c in pilot else "overlap" if c in overlap else "single"
            w.writerow([case[c], c, r["original_path"], r["source_video"], r["brightness_group"], kind, r["sha256"]])
    per = {a: [] for a in ANNOTATORS}
    for i, c in enumerate(single):
        per[ANNOTATORS[i % 3]].append(c)
    with open(OUT / "assignment.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["annotator_id", "position", "batch_id", "case_id", "set"])
        for a in ANNOTATORS:
            body = [c for c in overlap if c not in pilot] + per[a]
            random.Random(f"{SEED}-{a}").shuffle(body)
            seq = random.Random(f"{SEED}-{a}-pilot").sample(pilot, len(pilot)) + body
            for pos, c in enumerate(seq, 1):
                kind = "pilot" if c in pilot else "overlap" if c in overlap else "single"
                w.writerow([a, pos, "B00" if c in pilot else "B01", case[c], kind])
    counts = {g: sum(1 for c in order if rows[c]["brightness_group"] == g) for g in TARGET}
    print({"total": len(order), "by_group": counts, "overlap": len(overlap), "single": len(single),
           "per_annotator": {a: len(per[a]) + len(overlap) for a in ANNOTATORS}})


if __name__ == "__main__":
    main()
