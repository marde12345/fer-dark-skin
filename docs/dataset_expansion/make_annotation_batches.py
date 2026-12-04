"""Annotation batches for 3 annotators (expression + Monk skin tone), 2026-11-30.

Candidates: the final 2,320 crops (exclusions applied). The 50 pilot crops become batch B00, which
all three annotators label first as calibration and agreement check. The other 2,270 crops are
shuffled (seed 20261130): 25% go to all three annotators (overlap, for kappa / ICC), the rest are
split evenly. Each annotator's crops are cut into batches of 100, one local page per batch.

Annotators see only neutral copies crops/C0001.jpg ... ; mapping.csv links them to the originals.
Writes only into a NEW folder under data/; refuses if it exists.
Usage: .venv/bin/python -B docs/dataset_expansion/make_annotation_batches.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXT = REPO / "data/expansion_3groups_2026-11-26"
EXCL = Path(__file__).with_name("exclusions_3groups_2026-11-26") / "exclusion_manifest.csv"
PILOT = REPO / "data/expansion_pilot50_2026-11-26/pilot_manifest.csv"
TEMPLATE = Path(__file__).with_name("annotation_page_template.html")
OUT = REPO / "data/expansion_annotation_2026-11-30"
SOURCES = ("pesta_babi", "kuali-merah-putih")
ANNOTATORS = ("A1", "A2", "A3")
SEED, OVERLAP, BATCH = 20261130, 0.25, 100


def main():
    if OUT.exists():
        sys.exit(f"refusing: {OUT} already exists")
    excluded = {r["crop_id"] for r in csv.DictReader(open(EXCL)) if r["status"] == "exclude"}
    rows = {r["crop_id"]: r for s in SOURCES for r in csv.DictReader(open(EXT / s / "manifest.csv"))
            if r["in_analysis"] == "True" and r["crop_id"] not in excluded}
    if len(rows) != 2320:
        sys.exit(f"stop: {len(rows)} final candidates, expected 2320")
    pilot = [r["crop_id"] for r in csv.DictReader(open(PILOT))]
    rest = sorted(set(rows) - set(pilot))
    rng = random.Random(SEED)
    rng.shuffle(rest)
    n_over = round(len(rest) * OVERLAP)
    overlap, single = rest[:n_over], rest[n_over:]

    order = pilot + rest  # case IDs: pilot first, then shuffled
    case = {cid: f"C{i:04d}" for i, cid in enumerate(order, 1)}
    OUT.mkdir()
    (OUT / "crops").mkdir()
    (OUT / "pages").mkdir()
    with open(OUT / "mapping.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "crop_id", "original_path", "source_video", "brightness_group", "set", "sha256"])
        for cid in order:
            r = rows[cid]
            data = (REPO / r["original_path"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != r["sha256"]:
                sys.exit(f"stop: hash mismatch {cid}")
            (OUT / "crops" / f"{case[cid]}.jpg").open("xb").write(data)
            kind = "pilot" if cid in pilot else "overlap" if cid in overlap else "single"
            w.writerow([case[cid], cid, r["original_path"], r["source_video"], r["brightness_group"], kind, r["sha256"]])

    per = {a: list(overlap) for a in ANNOTATORS}
    for i, cid in enumerate(single):
        per[ANNOTATORS[i % 3]].append(cid)
    template = TEMPLATE.read_text(encoding="utf-8")
    with open(OUT / "assignment.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["annotator_id", "batch_id", "case_id", "set"])
        for a in ANNOTATORS:
            items = list(per[a])
            random.Random(f"{SEED}-{a}").shuffle(items)  # each annotator sees a different order
            batches = [("B00", random.Random(f"{SEED}-{a}-pilot").sample(pilot, len(pilot)))]
            batches += [(f"B{k // BATCH + 1:02d}", items[k:k + BATCH]) for k in range(0, len(items), BATCH)]
            for bid, ids in batches:
                cases = [{"id": case[c], "img": f"../crops/{case[c]}.jpg"} for c in ids]
                for c in ids:
                    w.writerow([a, bid, case[c], "pilot" if c in pilot else "overlap" if c in overlap else "single"])
                page = (template.replace("__CASES__", json.dumps(cases)).replace("__ANNOTATOR__", a)
                        .replace("__BATCH__", bid))
                (OUT / "pages" / f"{a}_{bid}.html").open("x", encoding="utf-8").write(page)
    print(json.dumps({"final": len(rows), "pilot_B00": len(pilot), "overlap": len(overlap), "single": len(single),
                      "per_annotator": {a: len(per[a]) for a in ANNOTATORS}}, indent=1))


if __name__ == "__main__":
    main()
